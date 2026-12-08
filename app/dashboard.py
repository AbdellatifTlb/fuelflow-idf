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
    st.error("Base DuckDB introuvable : data/fuelflow.duckdb. Lance d'abord `py scripts/run_pipeline.py`.")
    st.stop()

con = duckdb.connect(str(DB_PATH), read_only=True)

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
filtre_marque_sql = ""
params_filtre = []
if marque_choisie != "Toutes":
    filtre_marque_sql = " AND marque = ?"
    params_filtre.append(marque_choisie)

stats = con.execute(
    f"""
    SELECT
        COUNT(*) AS nb_stations,
        ROUND(AVG({col_prix}), 4) AS prix_moyen,
        ROUND(MIN({col_prix}), 4) AS prix_min,
        ROUND(MAX({col_prix}), 4) AS prix_max
    FROM analytics.stations_prix_idf
    WHERE {col_prix} IS NOT NULL {filtre_marque_sql};
    """,
    params_filtre,
).fetchone()

brent = con.execute("""
    SELECT obs_date, brent_usd, eur_rate, brent_eur
    FROM analytics.brent_eur
    ORDER BY obs_date DESC
    LIMIT 1;
""").fetchone()

col1, col2, col3, col4 = st.columns(4)
if stats and stats[0] > 0:
    ecart_litre = round(stats[1] - stats[2], 4)
    economie_50_pleins_70l = round(ecart_litre * 70 * 50, 2)
    col1.metric(f"Prix moyen {carburant_choisi}", f"{stats[1]:.4f} €", f"{stats[0]} stations")
    col2.metric(f"Meilleur prix {carburant_choisi}", f"{stats[2]:.4f} €", f"-{ecart_litre:.4f} €/L vs moy.")
    col3.metric("Gain potentiel (50 x 70 L)", f"{economie_50_pleins_70l:.2f} €", "Sur 1 tour de pleins")
else:
    col1.metric(f"Prix moyen {carburant_choisi}", "N/A", "0 station")
    col2.metric(f"Meilleur prix {carburant_choisi}", "N/A", "")
    col3.metric("Gain potentiel (50 x 70 L)", "N/A", "")

col4.metric(
    "Dernier Brent (EUR)",
    f"{brent[3]:.2f} €" if brent else "N/A",
    f"{brent[1]:.2f} $ | 1$ = {brent[2]} €" if brent else "",
)

st.divider()

col_left, col_right = st.columns(2)

with col_left:
    st.subheader(f"Top 10 stations {carburant_choisi} les moins chères")
    top_df = con.execute(
        f"""
        SELECT
            station_id,
            marque,
            departement,
            ville,
            adresse,
            {col_prix} AS prix_eur,
            gazole_maj
        FROM analytics.stations_prix_idf
        WHERE {col_prix} IS NOT NULL {filtre_marque_sql}
        ORDER BY {col_prix} ASC
        LIMIT 10;
        """,
        params_filtre,
    ).df()
    st.dataframe(top_df, use_container_width=True)

with col_right:
    st.subheader(f"Moyenne {carburant_choisi} par département")
    dept_df = con.execute(
        f"""
        SELECT
            departement,
            COUNT(*) AS nb_stations,
            ROUND(AVG({col_prix}), 4) AS prix_moyen_eur,
            ROUND(MIN({col_prix}), 4) AS prix_min_eur
        FROM analytics.stations_prix_idf
        WHERE {col_prix} IS NOT NULL AND departement IS NOT NULL {filtre_marque_sql}
        GROUP BY departement
        ORDER BY prix_moyen_eur ASC;
        """,
        params_filtre,
    ).df()
    st.dataframe(dept_df, use_container_width=True)

st.subheader("Catalogue complet des stations (avec ID, marque et essences)")
catalogue_df = con.execute(
    f"""
    SELECT
        station_id,
        marque,
        departement,
        cp,
        ville,
        adresse,
        gazole_prix_eur,
        e10_prix_eur,
        sp95_prix_eur,
        sp98_prix_eur,
        e85_prix_eur,
        gplc_prix_eur
    FROM analytics.stations_prix_idf
    WHERE 1=1 {filtre_marque_sql}
    ORDER BY gazole_prix_eur ASC NULLS LAST, station_id ASC;
    """,
    params_filtre,
).df()
st.dataframe(catalogue_df, use_container_width=True)

st.subheader("Historique récent du Brent (USD & EUR)")
brent_df = con.execute("""
    SELECT obs_date, brent_usd, eur_rate, brent_eur
    FROM analytics.brent_eur
    ORDER BY obs_date DESC
    LIMIT 30;
""").df()
st.dataframe(brent_df, use_container_width=True)

con.close()
