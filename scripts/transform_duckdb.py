import json
from pathlib import Path
import duckdb


def extraire_prix_carburants(prix_raw) -> dict[str, float]:
    resultat: dict[str, float] = {}
    if not prix_raw:
        return resultat

    if isinstance(prix_raw, str):
        try:
            liste_prix = json.loads(prix_raw)
        except json.JSONDecodeError:
            return resultat
    elif isinstance(prix_raw, list):
        liste_prix = prix_raw
    else:
        return resultat

    if isinstance(liste_prix, dict):
        liste_prix = [liste_prix]

    for item in liste_prix:
        if isinstance(item, dict):
            nom = item.get("@nom") or item.get("nom")
            valeur_str = item.get("@valeur") or item.get("valeur")
            if nom and valeur_str is not None:
                try:
                    resultat[str(nom).strip()] = float(valeur_str)
                except ValueError:
                    pass

    return resultat


def extraire_marque(station: dict) -> str:
    for cle in ("enseigne", "marque", "nom"):
        val = station.get(cle)
        if val and str(val).strip():
            return str(val).strip()

    texte_secours = f"{station.get('adresse') or ''} {station.get('ville') or ''}".lower()
    reperes = [
        ("TotalEnergies", "total"),
        ("E.Leclerc", "leclerc"),
        ("Intermarché", "intermarche"),
        ("Carrefour", "carrefour"),
        ("Esso", "esso"),
        ("Shell", "shell"),
        ("BP", " bp "),
        ("Avia", "avia"),
        ("Auchan", "auchan"),
        ("Cora", "cora"),
        ("Système U", "super u"),
    ]
    for label, motif in reperes:
        if motif in texte_secours:
            return label

    return "Non renseignée"


def extraire_maj_gazole(prix_raw) -> str | None:
    if not prix_raw:
        return None
    if isinstance(prix_raw, str):
        try:
            liste_prix = json.loads(prix_raw)
        except json.JSONDecodeError:
            return None
    elif isinstance(prix_raw, list):
        liste_prix = prix_raw
    else:
        return None

    if isinstance(liste_prix, dict):
        liste_prix = [liste_prix]

    for item in liste_prix:
        if isinstance(item, dict) and (item.get("@nom") == "Gazole" or item.get("nom") == "Gazole"):
            return item.get("@maj") or item.get("maj")
    return None


def main():
    db_path = Path("data/fuelflow.duckdb")
    con = duckdb.connect(str(db_path))

    con.execute("CREATE SCHEMA IF NOT EXISTS analytics;")
    con.execute("""
        CREATE OR REPLACE TABLE analytics.stations_prix_idf (
            station_id VARCHAR,
            marque VARCHAR,
            cp VARCHAR,
            departement VARCHAR,
            ville VARCHAR,
            adresse VARCHAR,
            gazole_prix_eur DOUBLE,
            sp95_prix_eur DOUBLE,
            sp98_prix_eur DOUBLE,
            e10_prix_eur DOUBLE,
            e85_prix_eur DOUBLE,
            gplc_prix_eur DOUBLE,
            gazole_maj VARCHAR
        );
    """)

    lignes_brutes = con.execute("SELECT payload FROM raw.stations_idf").fetchall()

    inserts = 0
    for (payload_str,) in lignes_brutes:
        s = json.loads(payload_str)
        cp = str(s.get("cp") or "").strip()
        dept = cp[:2] if len(cp) >= 2 else None
        prix_map = extraire_prix_carburants(s.get("prix"))
        marque = extraire_marque(s)
        maj_gazole = extraire_maj_gazole(s.get("prix"))

        gazole = prix_map.get("Gazole")
        sp95 = prix_map.get("SP95")
        sp98 = prix_map.get("SP98")
        e10 = prix_map.get("E10")
        e85 = prix_map.get("E85")
        gplc = prix_map.get("GPLc")

        if any(x is not None for x in (gazole, sp95, sp98, e10, e85, gplc)):
            station_id = str(s.get("id") or s.get("@id") or "")
            con.execute(
                """
                INSERT INTO analytics.stations_prix_idf VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    station_id,
                    marque,
                    cp,
                    dept,
                    s.get("ville"),
                    s.get("adresse"),
                    gazole,
                    sp95,
                    sp98,
                    e10,
                    e85,
                    gplc,
                    maj_gazole,
                ],
            )
            inserts += 1

    con.execute("""
        CREATE OR REPLACE TABLE analytics.gazole_idf AS
        SELECT
            station_id,
            marque,
            cp,
            departement,
            ville,
            adresse,
            gazole_prix_eur,
            gazole_maj
        FROM analytics.stations_prix_idf
        WHERE gazole_prix_eur IS NOT NULL;
    """)

    con.close()
    print(f"Tables analytics.stations_prix_idf et analytics.gazole_idf mises à jour ({inserts} stations).")


if __name__ == "__main__":
    main()
