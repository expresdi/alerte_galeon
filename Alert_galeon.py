"""Alerte Telegram pour chaque achat ou vente de GALEON d'au moins 150 USD."""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

GALEON = "0x1d0ac23f03870f768ca005c84cbb6fb82aa884fd"
SEUIL_USD = 150
API = "https://api.geckoterminal.com/api/v2/networks/bsc"
ETAT = Path(__file__).with_name("galeon_vus.json")


def lire_json(url):
    req = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "alerte-galeon"}
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def envoyer(texte):
    donnees = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": texte}).encode()
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    with urllib.request.urlopen(url, data=donnees, timeout=20) as r:
        r.read()


def lister_pools():
    """Les 5 premiers pools GALEON renvoyés par GeckoTerminal."""
    data = lire_json(f"{API}/tokens/{GALEON}/pools")["data"]
    return [p["attributes"]["address"] for p in data[:5]]


def lire_trades(pool):
    url = f"{API}/pools/{pool}/trades?trade_volume_in_usd_greater_than={SEUIL_USD}"
    return lire_json(url)["data"]


def message(a):
    achat = a["to_token_address"].lower() == GALEON
    quantite = float(a["to_token_amount"] if achat else a["from_token_amount"])
    prix = float(a["price_to_in_usd"] if achat else a["price_from_in_usd"])
    heure = datetime.fromisoformat(a["block_timestamp"].replace("Z", "+00:00"))
    return (
        f"{'🟢 ACHAT' if achat else '🔴 VENTE'} GALEON\n"
        f"Montant : {float(a['volume_in_usd']):,.2f} $\n"
        f"Quantité : {quantite:,.0f} GALEON\n"
        f"Prix : {prix:.6f} $\n"
        f"Heure : {heure.astimezone(ZoneInfo('Europe/Paris')):%d/%m %H:%M} (Paris)\n"
        f"https://bscscan.com/tx/{a['tx_hash']}"
    )


def main():
    premier = not ETAT.exists()
    vus = [] if premier else json.loads(ETAT.read_text())
    trades = []
    for pool in lister_pools():
        time.sleep(3)  # respecte la limite de l'API gratuite
        trades += lire_trades(pool)
    if premier:
        envoyer("✅ Surveillance GALEON démarrée.")
    for t in sorted(trades, key=lambda t: t["attributes"]["block_timestamp"]):
        if t["id"] in vus:
            continue
        if not premier:  # pas d'alerte pour l'historique au 1er passage
            envoyer(message(t["attributes"]))
        vus.append(t["id"])
        ETAT.write_text(json.dumps(vus[-3000:]))
    ETAT.write_text(json.dumps(vus[-3000:]))


if __name__ == "__main__":
    main()
