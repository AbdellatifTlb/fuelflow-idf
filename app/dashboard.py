from pathlib import Path
import duckdb
import streamlit as st

st.set_page_config(page_title="FuelFlow IDF — TransIDF Logistics", layout="wide")

DB_PATH = Path("data/fuelflow.duckdb")

CARBURANTS = {
    "Gazole": "gazole_prix_eur",
    "E10": "e10_prix_eur",
    "SP95": "sp95_prix_eur",
    "SP98": "sp98_prix_eur",
    "E85": "e85_prix_eur",
    "GPLc": "gplc_prix_eur",
}

st.title("FuelFlow IDF — Observatoire Carburants & Brent")
st.caption("Suivi Île-de-France (code_region = 11) pour la flotte de 50 utilitaires de TransIDF Logistics")

if not DB_PATH.exists():
    st.error("Base DuckDB introuvable : data/fuelflow.duckdb.")
    st.stop()

con = duckdb.connect(str(DB_PATH), read_only=True)

try:
    marques_dispo = [
        r[0]
        for r in con.execute("""
            SELECT DISTINCT marque
            FROM analytics.stations_prix_idf
            WHERE marque IS NOT NULL
            ORDER BY marque ASC;
        """).fetchall()
    ]

    col_f1, col_f2 = st.columns(2)
    carburant_choisi = col_f1.selectbox("Carburant à analyser", list(CARBURANTS.keys()), index=0)
    marque_choisie = col_f2.selectbox("Filtrer par marque", ["Toutes"] + marques_dispo, index=0)

    col_prix = CARBURANTS[carburant_choisi]
    filtre_marque_sql = " AND marque = ?" if marque_choisie != "Toutes" else ""
    params_filtre = [marque_choisie] if marque_choisie != "Toutes" else []

    stats = con.execute(
        f"""
        SELECT
            COUNT(*),
            ROUND(AVG({col_prix}), 4),
            ROUND(MIN({col_prix}), 4),
            ROUND(MAX({col_prix}), 4)
        FROM analytics.stations_prix_idf
        WHERE {col_prix} IS NOT NULL {filtre_marque_sql};
        """,
        params_filtre,
    ).fetchone()

    total_perimetre = con.execute(
        f"""
        SELECT COUNT(*)
        FROM analytics.stations_prix_idf
        WHERE 1=1 {filtre_marque_sql};
        """,
        params_filtre,
    ).fetchone()[0]

    total_idf = con.execute("SELECT COUNT(*) FROM analytics.stations_prix_idf;").fetchone()[0]

    brent = con.execute("""
        SELECT obs_date, brent_usd, eur_rate, brent_eur
        FROM analytics.brent_eur
        ORDER BY obs_date DESC
        LIMIT 1;
    """).fetchone()

    nb_avec_prix = stats[0] if stats else 0
    pct_dispo = (nb_avec_prix / total_perimetre * 100) if total_perimetre > 0 else 0.0
    pct_idf = (total_perimetre / total_idf * 100) if total_idf > 0 else 0.0

    c1, c2, c3, c4, c5 = st.columns(5)
    if nb_avec_prix > 0:
        ecart = round(stats[1] - stats[2], 4)
        gain_50 = round(ecart * 70 * 50, 2)
        c1.metric(f"Prix moyen {carburant_choisi}", f"{stats[1]:.4f} €", f"{nb_avec_prix}/{total_perimetre} stations")
        c2.metric(f"Meilleur prix {carburant_choisi}", f"{stats[2]:.4f} €", f"-{ecart:.4f} €/L")
        c3.metric("Gain potentiel (50x70L)", f"{gain_50:.2f} €", "1 tour de pleins")
    else:
        c1.metric(f"Prix moyen {carburant_choisi}", "N/A", f"0/{total_perimetre} station")
        c2.metric(f"Meilleur prix {carburant_choisi}", "N/A", "Vide")
        c3.metric("Gain potentiel (50x70L)", "N/A", "Vide")

    c4.metric(f"% {carburant_choisi} dispo", f"{pct_dispo:.1f} %", f"{pct_idf:.1f} % des stations IDF")
    c5.metric(
        "Dernier Brent (EUR)",
        f"{brent[3]:.2f} €" if brent else "N/A",
        f"{brent[1]:.2f} $ | 1$ = {brent[2]} €" if brent else "",
    )

    if nb_avec_prix == 0:
        st.warning(f"Aucun prix {carburant_choisi} disponible pour le filtre sélectionné ({pct_dispo:.1f} %).")

    st.divider()

    st.subheader(f"Top 10 stations {carburant_choisi}")
    top_df = con.execute(
        f"""
        SELECT station_id, marque, departement, ville, adresse, {col_prix} AS prix_eur, gazole_maj
        FROM analytics.stations_prix_idf
        WHERE {col_prix} IS NOT NULL {filtre_marque_sql}
        ORDER BY {col_prix} ASC
        LIMIT 10;
        """,
        params_filtre,
    ).df()
    st.dataframe(top_df, use_container_width=True)

    st.subheader(f"Répartition & % par marque ({carburant_choisi})")
    marque_df = con.execute(
        f"""
        SELECT
            marque,
            COUNT(*) AS nb_stations,
            COUNT({col_prix}) AS nb_avec_prix,
            ROUND(100.0 * COUNT({col_prix}) / NULLIF(COUNT(*), 0), 1) AS pct_dispo_carburant,
            ROUND(100.0 * COUNT(*) / NULLIF({total_idf}, 0), 1) AS pct_stations_idf,
            ROUND(AVG({col_prix}), 4) AS prix_moyen_eur
        FROM analytics.stations_prix_idf
        GROUP BY marque
        ORDER BY nb_stations DESC, marque ASC;
        """
    ).df()
    st.dataframe(marque_df, use_container_width=True)

    st.subheader("Catalogue complet (station_id, marque et carburants)")
    cat_df = con.execute(
        f"""
        SELECT
            station_id, marque, departement, cp, ville, adresse,
            gazole_prix_eur, e10_prix_eur, sp95_prix_eur, sp98_prix_eur, e85_prix_eur, gplc_prix_eur
        FROM analytics.stations_prix_idf
        WHERE 1=1 {filtre_marque_sql}
        ORDER BY gazole_prix_eur ASC NULLS LAST, station_id ASC;
        """,
        params_filtre,
    ).df()
    st.dataframe(cat_df, use_container_width=True)

except Exception as e:
    st.exception(e)
finally:
    con.close()
