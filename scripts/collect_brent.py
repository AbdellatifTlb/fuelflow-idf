import json
import os
from datetime import datetime, timezone
from pathlib import Path
import requests

URL = "https://api.stlouisfed.org/fred/series/observations"


def lire_cle_fred() -> str:
    # 1. Vérifie d'abord les variables d'environnement système
    cle = os.environ.get("FRED_API_KEY")
    if cle:
        return cle.strip()

    # 2. Sinon lit le fichier .env à la racine du projet
    fichier_env = Path(".env")
    if fichier_env.exists():
        for ligne in fichier_env.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if ligne.startswith("FRED_API_KEY="):
                return ligne.split("=", 1)[1].strip().strip('"').strip("'")

    raise RuntimeError("Clé FRED_API_KEY introuvable. Ajoutez-la dans un fichier .env.")


def main():
    cle_api = lire_cle_fred()
    params = {
        "series_id": "DCOILBRENTEU",
        "api_key": cle_api,
        "file_type": "json",
        "sort_order": "desc",
        "limit": 30,
    }

    reponse = requests.get(URL, params=params, timeout=30)
    print("Code HTTP :", reponse.status_code)
    reponse.raise_for_status()

    donnees = reponse.json()
    observations = donnees.get("observations", [])
    print(f"Observations Brent récupérées : {len(observations)}")

    dossier_data = Path("data")
    dossier_data.mkdir(exist_ok=True)

    horodatage = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    fichier_sortie = dossier_data / f"brent_{horodatage}.json"

    charge_utile = {
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "series_id": "DCOILBRENTEU",
        "count": len(observations),
        "observations": observations,
    }

    with fichier_sortie.open("w", encoding="utf-8") as f:
        json.dump(charge_utile, f, ensure_ascii=False, indent=2)

    print("Fichier enregistré :", fichier_sortie)


if __name__ == "__main__":
    main()
