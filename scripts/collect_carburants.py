import json
from datetime import datetime, timezone
from pathlib import Path
import requests

BASE_URL = (
    "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/"
    "prix-des-carburants-en-france-flux-instantane-v2/records"
)


def main():
    toutes_les_stations = []
    limit = 100
    offset = 0
    total_attendu = None

    while True:
        params = {
            "where": 'code_region="11"',
            "limit": limit,
            "offset": offset,
        }
        reponse = requests.get(BASE_URL, params=params, timeout=30)
        reponse.raise_for_status()
        donnees = reponse.json()

        if total_attendu is None:
            total_attendu = donnees.get("total_count", 0)
            print("Code HTTP :", reponse.status_code)
            print("Stations IDF totales :", total_attendu)

        resultats = donnees.get("results", [])
        if not resultats:
            break

        toutes_les_stations.extend(resultats)
        offset += len(resultats)

        if len(toutes_les_stations) >= total_attendu:
            break

    dossier_data = Path("data")
    dossier_data.mkdir(exist_ok=True)

    horodatage = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    fichier_sortie = dossier_data / f"carburants_idf_complet_{horodatage}.json"

    charge_utile = {
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_count": total_attendu,
        "count_collected": len(toutes_les_stations),
        "results": toutes_les_stations,
    }

    with fichier_sortie.open("w", encoding="utf-8") as f:
        json.dump(charge_utile, f, ensure_ascii=False, indent=2)

    print(f"Stations collectées : {len(toutes_les_stations)}/{total_attendu}")
    print("Fichier enregistré :", fichier_sortie)


if __name__ == "__main__":
    main()
