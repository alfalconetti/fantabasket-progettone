"""
I file JSON della configurazione (globals.json, teams.json, settings.json) scritti senza rischi (v9.4.17).

Prima ogni modulo li scriveva a modo suo, spesso con open(…, "w") + json.dump: se il processo moriva a metà il
file restava troncato e al riavvio nessun bot partiva; e due scritture quasi insieme (un job e un comando, in
thread diversi) potevano perdere una modifica.

  * scrivi(path, dati): scrittura atomica. Il testo va in un file temporaneo nella stessa cartella, che prende
    permessi e proprietario dell'originale e poi lo sostituisce con os.replace: chi legge vede il file vecchio o
    quello nuovo, mai uno a metà. Se la cartella non è scrivibile (solo il file montato) si scrive sul file,
    come faceva il codice di prima.
  * aggiorna(path, funzione): leggi, cambia e riscrivi sotto un lock (tra thread dello stesso processo e, con un
    file .lock accanto, tra processi): funzione(dati) cambia il dict sul posto e può restituire un valore.

Solo il bot principale monta /config in scrittura; gli altri lo leggono e basta.
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Callable

try:
    import fcntl
except ImportError:                       # Windows: solo il lock tra thread
    fcntl = None

_lock_thread: dict[str, threading.RLock] = {}
_lock_mappa = threading.Lock()


def _rlock(path: str) -> threading.RLock:
    with _lock_mappa:
        return _lock_thread.setdefault(os.path.abspath(path), threading.RLock())


def leggi(path: str) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def scrivi(path: str, dati: Any) -> None:
    testo = json.dumps(dati, ensure_ascii=False, indent=2)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        try:
            st = os.stat(path)
        except FileNotFoundError:
            st = None
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(testo)
            f.flush()
            os.fsync(f.fileno())
        if st is not None:
            os.chmod(tmp, st.st_mode & 0o7777)
            try:
                os.chown(tmp, st.st_uid, st.st_gid)      # resta di chi era (modificabile da fuori come prima)
            except (PermissionError, AttributeError):
                pass
        os.replace(tmp, path)
    except OSError:
        # cartella non scrivibile (solo il file montato): sul file stesso, come prima
        try:
            os.remove(tmp)
        except OSError:
            pass
        with open(path, "w", encoding="utf-8") as f:
            f.write(testo)


class _LockFile:
    """Lock tra processi su <path>.lock; se la cartella non è scrivibile, niente (resta quello tra thread)."""

    def __init__(self, path: str):
        self.path, self.f = path + ".lock", None

    def __enter__(self):
        if fcntl is not None:
            try:
                self.f = open(self.path, "a")
                fcntl.flock(self.f, fcntl.LOCK_EX)
            except OSError:
                self.f = None
        return self

    def __exit__(self, *_):
        if self.f is not None:
            try:
                fcntl.flock(self.f, fcntl.LOCK_UN)
            finally:
                self.f.close()


def aggiorna(path: str, funzione: Callable[[Any], Any]) -> Any:
    """Legge il file, chiama funzione(dati) (che lo cambia sul posto) e lo riscrive; tutto sotto lock."""
    with _rlock(path), _LockFile(path):
        dati = leggi(path)
        esito = funzione(dati)
        scrivi(path, dati)
        return esito
