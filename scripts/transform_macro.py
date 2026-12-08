from pathlib import Path
import duckdb


def main():
    db_path = Path("data/fuelflow.duckdb")
    con = duckdb.connect(str(db_path))

    con.execute("CREATE SCHEMA IF NOT EXISTS analytics;")

    taux_row = con.execute("""
        SELECT eur_rate, fx_date
        FROM raw.fx_usd_eur
        WHERE eur_rate IS NOT NULL
        ORDER BY fx_date DESC
        LIMIT 1;
    """).fetchone()

    if not taux_row:
        con.close()
        raise RuntimeError("Aucun taux USD/EUR trouvé dans raw.fx_usd_eur.")

    eur_rate, fx_date = taux_row

    con.execute("""
        CREATE OR REPLACE TABLE analytics.brent_eur AS
        SELECT
            CAST(obs_date AS DATE) AS obs_date,
            CAST(value AS DOUBLE) AS brent_usd,
            ? AS eur_rate,
            ROUND(CAST(value AS DOUBLE) * ?, 2) AS brent_eur
        FROM raw.brent_fred
        WHERE value IS NOT NULL
          AND TRIM(value) NOT IN ('', '.')
          AND TRY_CAST(value AS DOUBLE) IS NOT NULL
        ORDER BY obs_date DESC;
    """, [eur_rate, eur_rate])

    apercu = con.execute("""
        SELECT obs_date, brent_usd, brent_eur
        FROM analytics.brent_eur
        LIMIT 5;
    """).fetchall()

    nb_lignes = con.execute("SELECT COUNT(*) FROM analytics.brent_eur").fetchone()[0]
    con.close()

    print(f"Table analytics.brent_eur créée ({nb_lignes} cotations valides, taux USD->EUR du {fx_date}: {eur_rate}).")
    for row in apercu:
        print("  ", row)


if __name__ == "__main__":
    main()
