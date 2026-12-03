"""Telegram che non risponde col bot acceso, e job giornalieri saltati, per il bot principale, il bot aste e
IPanchinari (v7.49.0, Luca 03/12: «perché solo louca ha quel controllo? non dovevano averlo tutti?»).

È la stessa cosa di fantabasket-loucabot/avvio.py (v7.19.0-7.48.1), in una classe che ogni bot crea per sé:

    S = Sentinella("bot principale", controllo=lambda: attesa_telegram.risponde(token), q=database._q,
                   prefisso="main:", avvisa=manda_sul_canale_di_log)
    S.giornaliero(app, "report_posizioni", ora, job)      # al posto di app.job_queue.run_daily(job, time=ora)
    app.job_queue.run_repeating(S.job, interval=timedelta(minutes=5), first=300)
    # in post_init: nomi = S.recupera(app); se ce ne sono, S.testo_recuperati(nomi) sul canale di log

- Ogni 5 minuti `job` chiede a Telegram getMe. Prima di dire «giù» riprova RIPROVE volte ogni PAUSA secondi (un
  timeout di un attimo non conta); da giù riprova ogni PAUSA secondi, così la durata nel messaggio è quella vera.
  Quando torna scrive sul canale di log dalle–alle e se mancava la rete del server o solo Telegram; sotto BREVE e
  senza job da rifare resta nel log del container.
- I job giornalieri registrati con `giornaliero` segnano in job_eseguiti (nome col prefisso del bot) quando sono
  finiti con Telegram che risponde; se no restano da rifare: al ritorno di Telegram e all'avvio si rifanno una
  volta (l'ultima ora dovuta, al massimo MAX_RITARDO fa), uno ogni mezzo minuto. La prima volta di un job (nessuna
  riga) si segna solo l'ora di adesso: dopo un deploy non si rifà niente. Senza `q` (bot aste senza PostgreSQL)
  niente recupero, solo l'avviso.
"""
import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)
ROME = ZoneInfo("Europe/Rome")
RIPROVE, PAUSA, GIRI_GIU = 3, 20, 12
BREVE = timedelta(minutes=2)
MAX_RITARDO = timedelta(hours=20)


class Sentinella:
    def __init__(self, bot: str, controllo=None, q=None, prefisso: str = "", avvisa=None, nomi: dict | None = None):
        self.bot, self.controllo, self.q, self.prefisso, self.avvisa = bot, controllo, q, prefisso, avvisa
        self.nomi = nomi or {}                    # nome del job → come dirlo nel messaggio
        self.recuperabili: dict = {}              # nome → (orario, job)
        self.giu = {"dal": None, "senza_rete": False}
        self.pausa = PAUSA

    # ── job_eseguiti ──
    def _chiave(self, nome: str) -> str:
        return self.prefisso + nome

    def segna(self, nome: str, quando: datetime | None = None) -> None:
        if self.q:
            self.q("""INSERT INTO job_eseguiti (nome, ultimo) VALUES (%s, %s)
                      ON CONFLICT (nome) DO UPDATE SET ultimo = EXCLUDED.ultimo""",
                   (self._chiave(nome), quando or datetime.now(ROME)))

    def ultimo(self, nome: str) -> datetime | None:
        if not self.q:
            return None
        r = self.q("SELECT ultimo FROM job_eseguiti WHERE nome = %s", (self._chiave(nome),), one=True)
        return r["ultimo"] if r else None

    # ── Telegram ──
    async def telegram_ok(self) -> bool:
        if self.controllo is None:
            return True
        return bool(await asyncio.to_thread(self.controllo))

    async def risponde_davvero(self) -> bool:
        for i in range(RIPROVE):
            if await self.telegram_ok():
                return True
            if i < RIPROVE - 1:
                await asyncio.sleep(self.pausa)
        return False

    def segna_giu(self, adesso: datetime | None = None, rete=None) -> None:
        if self.giu["dal"] is None:
            from shared import attesa_telegram
            self.giu["dal"] = adesso or datetime.now(ROME)
            self.giu["senza_rete"] = not (rete or attesa_telegram.rete_ok)()
            logger.warning("%s: Telegram non risponde (rete del server %s)", self.bot, "giù" if self.giu["senza_rete"] else "ok")

    # ── job giornalieri ──
    def segnato(self, nome: str, job):
        """Il job che, finito con Telegram che risponde, segna l'ora; se no resta da rifare."""
        async def eseguito(context):
            await job(context)
            if self.giu["dal"] is not None or not await self.risponde_davvero():
                self.segna_giu()
                logger.warning("%s: job %s finito con Telegram giù, si rifà quando torna", self.bot, nome)
                return
            try:
                self.segna(nome)
            except Exception as e:
                logger.warning("job_eseguiti %s: %s", nome, e)
        eseguito.__name__ = getattr(job, "__name__", nome)
        return eseguito

    def giornaliero(self, app, nome: str, orario, job) -> None:
        self.recuperabili[nome] = (orario, job)
        app.job_queue.run_daily(self.segnato(nome, job), time=orario, name=nome)

    @staticmethod
    def ultima_ora(orario, adesso: datetime) -> datetime:
        oggi = datetime.combine(adesso.date(), orario.replace(tzinfo=None), ROME)
        return oggi if oggi <= adesso else oggi - timedelta(days=1)

    def da_recuperare(self, adesso: datetime | None = None) -> list[str]:
        if not self.q:
            return []
        adesso = adesso or datetime.now(ROME)
        out = []
        for nome, (orario, _job) in self.recuperabili.items():
            dovuto = self.ultima_ora(orario, adesso)
            u = self.ultimo(nome)
            if u is None:                                  # prima volta (deploy): da qui in avanti
                self.segna(nome, adesso)
                continue
            if u < dovuto and adesso - dovuto <= MAX_RITARDO:
                out.append((dovuto, nome))
        return [n for _d, n in sorted(out)]

    def recupera(self, app, adesso: datetime | None = None) -> list[str]:
        nomi = self.da_recuperare(adesso)
        for i, nome in enumerate(nomi):
            app.job_queue.run_once(self.segnato(nome, self.recuperabili[nome][1]), when=60 + 30 * i, name=f"recupero_{nome}")
        if nomi:
            logger.info("%s: job saltati da rifare: %s", self.bot, ", ".join(nomi))
        return nomi

    def testo_recuperati(self, nomi: list[str]) -> str:
        return ("🔁 Saltati mentre il bot era giù, li rifaccio ora: " + ", ".join(self.nomi.get(n, n) for n in nomi) + ".") if nomi else ""

    def testo_tornato(self, dal: datetime, al: datetime, senza_rete: bool, nomi: list[str]) -> str:
        from shared import attesa_telegram
        chi = "🌐 Rete del server giù" if senza_rete else f"📡 Telegram non rispondeva al {self.bot}"
        t = (f"{chi} dalle {dal.astimezone(ROME):%H:%M} alle {al.astimezone(ROME):%H:%M} "
             f"({attesa_telegram.durata((al - dal).total_seconds())}), col bot acceso.")
        if nomi:
            t += "\n🔁 Job saltati, li rifaccio ora: " + ", ".join(self.nomi.get(n, n) for n in nomi) + "."
        return t

    # ── il controllo ogni 5 minuti ──
    async def job(self, context, adesso: datetime | None = None) -> str:
        if self.giu["dal"] is None:
            if await self.risponde_davvero():
                return ""
            self.segna_giu(adesso)
        tornato = False
        for i in range(GIRI_GIU):
            if await self.telegram_ok():
                tornato = True
                break
            if i < GIRI_GIU - 1:
                await asyncio.sleep(self.pausa)
        if not tornato:
            return ""
        dal, senza_rete = self.giu["dal"], self.giu["senza_rete"]
        self.giu.update(dal=None, senza_rete=False)
        nomi = self.recupera(context.application, adesso)
        al = adesso or datetime.now(ROME)
        testo = self.testo_tornato(dal, al, senza_rete, nomi)
        if al - dal < BREVE and not nomi:
            logger.info("%s: Telegram di nuovo ok dopo un'interruzione breve (%s)", self.bot, testo)
            return ""
        if self.avvisa:
            try:
                await self.avvisa(context.bot, testo)
            except Exception as e:
                logger.warning("Avviso di Telegram tornato: %s", e)
        return testo
