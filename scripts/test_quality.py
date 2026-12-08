from pathlib import Path
import duckdb


def main():
    db_path = Path("data/fuelflow.duckdb")
    if not db_path.exists():
        raise AssertionError("Base DuckDB introuvable : data/fuelflow.duckdb")

    con = duckdb.connect(str(db_path), read_only=True)

    # Test 1 : au moins 500 stations Gazole en IDF
    nb_gazole = con.execute("SELECT COUNT(*) FROM analytics.gazole_idf").fetchone()[0]
    assert nb_gazole >= 500, f"Trop peu de stations Gazole : {nb_gazole}"

    # Test 2 : aucun prix Gazole nul ou aberrant
    hors_borne = con.execute("""
        SELECT COUNT(*)
        FROM analytics.gazole_idf
        WHERE gazole_prix_eur IS NULL
           OR gazole_prix_eur < 1.0
           OR gazole_prix_eur > 4.0;
    """).fetchone()[0]
    assert hors_borne == 0, f"{hors_borne} prix Gazole hors bornes (1.0 - 4.0 €)"

    # Test 3 : au moins 10 cotations Brent valides et positives
    nb_brent = con.execute("""
        SELECT COUNT(*)
        FROM analytics.brent_eur
        WHERE brent_usd > 0 AND brent_eur > 0;
    """).fetchone()[0]
    assert nb_brent >= 10, f"Trop peu de cotations Brent valides : {nb_brent}"

    con.close()
    print(f"OK - Tous les tests qualité ont réussi (stations Gazole: {nb_gazole}, cotations Brent: {nb_brent}).")


if __name__ == "__main__":
    main()
