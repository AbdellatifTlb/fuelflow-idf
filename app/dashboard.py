from pathlib import Path
import duckdb
import streamlit as st

st.set_page_config(page_title="FuelFlow IDF — TransIDF Logistics", layout="wide")

DB_PATH = Path("data/fuelflow.duckdb")

st.title("FuelFlow IDF — Observatoire Gazole & Brent")
st.caption("Suivi Île-de-France (code_region = 11) pour la flotte de 50 utilitaires de TransIDF Logistics")

if not DB_PATH.exists():
    st.error("Base DuckDB introuvable : data/fuelflow.duckdb. Lance d'abord `py scripts/run_pipeline.py`.")
    st.stop()

con = duckdb.connect(str(DB_PATH), read_only=True)

stats = con.execute("""
    SELECT
        COUNT(*) AS nb_stations,
        ROUND(AVG(gazole_prix_eur), 4) AS prix_moyen,
        ROUND(MIN(gazole_prix_eur), 4) AS prix_min,
        ROUND(MAX(gazole_prix_eur), 4) AS prix_max
    FROM analytics.gazole_idf;
""").fetchone()

brent = con.execute("""
    SELECT obs_date, brent_usd, eur_rate, brent_eur
    FROM analytics.brent_eur
    ORDER BY obs_date DESC
    LIMIT 1;
""").fetchone()

ecart_litre = round(stats[1] - stats[2], 4)
economie_50_pleins_70l = round(ecart_litre * 70 * 50, 2)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Prix moyen Gazole IDF", f"{stats[1]:.4f} €", f"{stats[0]} stations")
col2.metric("Meilleur prix Gazole IDF", f"{stats[2]:.4f} €", f"-{ecart_litre:.4f} €/L vs moy.")
col3.metric("Gain potentiel (50 x 70 L)", f"{economie_50_pleins_70l:.2f} €", "Sur 1 tour de pleins")
col4.metric(
    "Dernier Brent (EUR)",
    f"{brent[3]:.2f} €" if brent else "N/A",
    f"{brent[1]:.2f} $ | 1$ = {brent[2]} €" if brent else "",
)

st.divider()

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Top 10 stations Gazole les moins chères")
    top_df = con.execute("""
        SELECT departement, ville, adresse, gazole_prix_eur, gazole_maj
        FROM analytics.gazole_idf
        ORDER BY gazole_prix_eur ASC
        LIMIT 10;
    """).df()
    st.dataframe(top_df, use_container_width=True)

with col_right:
    st.subheader("Moyenne Gazole par département")
    dept_df = con.execute("""
        SELECT
            departement,
            COUNT(*) AS nb_stations,
            ROUND(AVG(gazole_prix_eur), 4) AS prix_moyen_eur,
            ROUND(MIN(gazole_prix_eur), 4) AS prix_min_eur
        FROM analytics.gazole_idf
        WHERE departement IS NOT NULL
        GROUP BY departement
        ORDER BY prix_moyen_eur ASC;
    """).df()
    st.dataframe(dept_df, use_container_width=True)

st.subheader("Historique récent du Brent (USD & EUR)")
brent_df = con.execute("""
    SELECT obs_date, brent_usd, eur_rate, brent_eur
    FROM analytics.brent_eur
    ORDER BY obs_date DESC
    LIMIT 30;
""").df()
st.dataframe(brent_df, use_container_width=True)

con.close()
