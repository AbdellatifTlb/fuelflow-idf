import json
from pathlib import Path
import duckdb


def dernier_fichier(dossier: Path, motif: str) -> Path:
    fichiers = sorted(dossier.glob(motif))
    if not fichiers:
        raise FileNotFoundError(f"Aucun fichier trouvé pour {motif} dans {dossier}")
    return fichiers[-1]


def main():
    dossier_data = Path("data")
    dossier_data.mkdir(exist_ok=True)

    f_idf = dernier_fichier(dossier_data, "carburants_idf_*.json")
    f_brent = dernier_fichier(dossier_data, "brent_*.json")
    f_fx = dernier_fichier(dossier_data, "fx_usd_eur_*.json")

    data_idf = json.loads(f_idf.read_text(encoding="utf-8"))
    data_brent = json.loads(f_brent.read_text(encoding="utf-8"))
    data_fx = json.loads(f_fx.read_text(encoding="utf-8"))

    db_path = dossier_data / "fuelflow.duckdb"
    con = duckdb.connect(str(db_path))

    con.execute("CREATE SCHEMA IF NOT EXISTS raw;")

    # 1. Stations IDF
    stations = data_idf.get("results", [])
    con.execute("CREATE OR REPLACE TABLE raw.stations_idf (payload VARCHAR);")
    for s in stations:
        con.execute(
            "INSERT INTO raw.stations_idf VALUES (?)",
            [json.dumps(s, ensure_ascii=False)],
        )

    # 2. Brent (FRED)
    obs_brent = data_brent.get("observations", [])
    con.execute("CREATE OR REPLACE TABLE raw.brent_fred (obs_date VARCHAR, value VARCHAR);")
    for o in obs_brent:
        con.execute(
            "INSERT INTO raw.brent_fred VALUES (?, ?)",
            [o.get("date"), o.get("value")],
        )

    # 3. Taux USD/EUR (Frankfurter)
    con.execute("CREATE OR REPLACE TABLE raw.fx_usd_eur (fx_date VARCHAR, base_ccy VARCHAR, eur_rate DOUBLE);")
    con.execute(
        "INSERT INTO raw.fx_usd_eur VALUES (?, ?, ?)",
        [
            data_fx.get("date"),
            data_fx.get("base"),
            data_fx.get("rates", {}).get("EUR"),
        ],
    )

    nb_stations = con.execute("SELECT COUNT(*) FROM raw.stations_idf").fetchone()[0]
    nb_brent = con.execute("SELECT COUNT(*) FROM raw.brent_fred").fetchone()[0]
    nb_fx = con.execute("SELECT COUNT(*) FROM raw.fx_usd_eur").fetchone()[0]
    con.close()

    print("Base DuckDB mise à jour :", db_path)
    print(f"Lignes chargées -> stations_idf: {nb_stations} | brent_fred: {nb_brent} | fx_usd_eur: {nb_fx}")


if __name__ == "__main__":
    main()
