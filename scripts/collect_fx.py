import json
from datetime import datetime, timezone
from pathlib import Path
import requests

URL = "https://api.frankfurter.app/latest"


def main():
    params = {
        "from": "USD",
        "to": "EUR",
    }

    reponse = requests.get(URL, params=params, timeout=30)
    print("Code HTTP :", reponse.status_code)
    reponse.raise_for_status()

    donnees = reponse.json()
    taux_eur = donnees.get("rates", {}).get("EUR")
    date_taux = donnees.get("date")
    print(f"Taux USD -> EUR ({date_taux}) : {taux_eur}")

    dossier_data = Path("data")
    dossier_data.mkdir(exist_ok=True)

    horodatage = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    fichier_sortie = dossier_data / f"fx_usd_eur_{horodatage}.json"

    charge_utile = {
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "base": donnees.get("base"),
        "date": date_taux,
        "rates": donnees.get("rates", {}),
        "raw": donnees,
    }

    with fichier_sortie.open("w", encoding="utf-8") as f:
        json.dump(charge_utile, f, ensure_ascii=False, indent=2)

    print("Fichier enregistré :", fichier_sortie)


if __name__ == "__main__":
    main()
