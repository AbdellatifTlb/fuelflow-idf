import json
from pathlib import Path
import duckdb


def extraire_gazole(prix_raw):
    if not prix_raw:
        return None, None

    # Dans l'API, 'prix' est souvent une chaîne JSON, parfois déjà une liste
    if isinstance(prix_raw, str):
        try:
            liste_prix = json.loads(prix_raw)
        except json.JSONDecodeError:
            return None, None
    elif isinstance(prix_raw, list):
        liste_prix = prix_raw
    else:
        return None, None

    if isinstance(liste_prix, dict):
        liste_prix = [liste_prix]

    for item in liste_prix:
        if isinstance(item, dict) and item.get("@nom") == "Gazole":
            valeur_str = item.get("@valeur")
            maj = item.get("@maj")
            try:
                prix_float = float(valeur_str) if valeur_str is not None else None
            except ValueError:
                prix_float = None
            return prix_float, maj

    return None, None


def main():
    db_path = Path("data/fuelflow.duckdb")
    con = duckdb.connect(str(db_path))

    con.execute("CREATE SCHEMA IF NOT EXISTS analytics;")
    con.execute("""
        CREATE OR REPLACE TABLE analytics.gazole_idf (
            station_id VARCHAR,
            cp VARCHAR,
            departement VARCHAR,
            ville VARCHAR,
            adresse VARCHAR,
            gazole_prix_eur DOUBLE,
            gazole_maj VARCHAR
        );
    """)

    lignes_brutes = con.execute("SELECT payload FROM raw.stations_idf").fetchall()

    inserts = 0
    for (payload_str,) in lignes_brutes:
        s = json.loads(payload_str)
        cp = str(s.get("cp") or "").strip()
        dept = cp[:2] if len(cp) >= 2 else None
        prix_gazole, maj_gazole = extraire_gazole(s.get("prix"))

        if prix_gazole is not None:
            con.execute(
                "INSERT INTO analytics.gazole_idf VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    str(s.get("id") or ""),
                    cp,
                    dept,
                    s.get("ville"),
                    s.get("adresse"),
                    prix_gazole,
                    maj_gazole,
                ],
            )
            inserts += 1

    stats = con.execute("""
        SELECT
            COUNT(*) AS nb_stations_gazole,
            ROUND(AVG(gazole_prix_eur), 4) AS prix_moyen,
            ROUND(MIN(gazole_prix_eur), 4) AS prix_min,
            ROUND(MAX(gazole_prix_eur), 4) AS prix_max
        FROM analytics.gazole_idf;
    """).fetchone()

    top5_moins_chers = con.execute("""
        SELECT departement, ville, adresse, gazole_prix_eur
        FROM analytics.gazole_idf
        ORDER BY gazole_prix_eur ASC
        LIMIT 5;
    """).fetchall()

    con.close()

    print(f"Table analytics.gazole_idf créée : {inserts} stations avec prix Gazole.")
    print(f"Stats IDF Gazole -> Stations: {stats[0]} | Moyenne: {stats[1]} € | Min: {stats[2]} € | Max: {stats[3]} €")
    print("Top 5 stations Gazole les moins chères en IDF :")
    for row in top5_moins_chers:
        print("  ", row)


if __name__ == "__main__":
    main()
