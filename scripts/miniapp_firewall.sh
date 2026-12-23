#!/bin/bash
# Firewall della mini app (v9.3.2, Luca 23/12: «abbiamo isolato quel container?»).
#
# La mini app è l'unica cosa raggiungibile da internet (Tailscale Funnel). Se qualcuno riuscisse a eseguire codice
# dentro il suo container, da lì non deve andare da nessuna parte: né su internet, né agli altri container, né alle
# porte del server (dashboard, NocoDB, SSH). Resta solo postgres, sulla stessa rete (rete_mini, interfaccia
# br-fb-miniapp), e le risposte a chi si collega a lei (Funnel → 127.0.0.1:8096).
#
#   applica   mette le due regole (se ci sono già non le raddoppia)
#   togli     le toglie
#   stato     le mostra
#
# La installa il deploy (sudo) come /usr/local/sbin/fantabasket-miniapp-firewall, con un servizio systemd che la
# rimette a ogni avvio del server e di Docker (scripts/fantabasket-miniapp-firewall.service).
set -euo pipefail
IF="br-fb-miniapp"
# 1. verso altre reti e internet (passa da FORWARD; DOCKER-USER è la catena che Docker lascia a noi)
R1=(DOCKER-USER -i "$IF" ! -o "$IF" -m conntrack --ctstate NEW,INVALID -m comment --comment fantabasket-miniapp -j DROP)
# 2. verso il server stesso (le porte aperte su 0.0.0.0, SSH)
R2=(INPUT -i "$IF" -m conntrack --ctstate NEW,INVALID -m comment --comment fantabasket-miniapp -j DROP)

case "${1:-applica}" in
    applica)
        iptables -N DOCKER-USER 2>/dev/null || true          # se Docker non l'ha ancora creata
        for r in R1 R2; do
            declare -n X="$r"
            iptables -C "${X[@]}" 2>/dev/null || iptables -I "${X[@]}"
        done
        echo "🧱 Firewall della mini app attivo ($IF: solo postgres)"
        ;;
    togli)
        for r in R1 R2; do
            declare -n X="$r"
            while iptables -C "${X[@]}" 2>/dev/null; do iptables -D "${X[@]}"; done
        done
        echo "Firewall della mini app tolto"
        ;;
    stato)
        iptables -S DOCKER-USER 2>/dev/null | grep -- "$IF" || echo "(DOCKER-USER: niente per $IF)"
        iptables -S INPUT | grep -- "$IF" || echo "(INPUT: niente per $IF)"
        ;;
    *)
        echo "uso: $0 applica|togli|stato" >&2; exit 2
        ;;
esac
