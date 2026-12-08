from contextlib import asynccontextmanager
from pathlib import Path
import duckdb
from fastapi import FastAPI, Query
from scripts.run_pipeline import main as run_pipeline

DB_PATH = Path("data/fuelflow.duckdb")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not DB_PATH.exists():
        run_pipeline()
    yield


app = FastAPI(
    title="FuelFlow IDF API",
    description="Observatoire des prix du Gazole en Île-de-France et du Brent pour TransIDF Logistics",
    version="0.1.0",
    lifespan=lifespan,
)


def get_connection():
    if not DB_PATH.exists():
        run_pipeline()
    return duckdb.connect(str(DB_PATH), read_only=True)


@app.get("/health")
def health():
    con = get_connection()
    nb_stations = con.execute("SELECT COUNT(*) FROM analytics.gazole_idf").fetchone()[0]
    con.close()
    return {"status": "ok", "stations_gazole_idf": nb_stations}


@app.get("/gazole/summary")
def gazole_summary():
    con = get_connection()
    stats = con.execute("""
        SELECT
            COUNT(*) AS stations_count,
            ROUND(AVG(gazole_prix_eur), 4) AS avg_price_eur,
            ROUND(MIN(gazole_prix_eur), 4) AS min_price_eur,
            ROUND(MAX(gazole_prix_eur), 4) AS max_price_eur
        FROM analytics.gazole_idf;
    """).fetchone()

    brent = con.execute("""
        SELECT obs_date, brent_usd, eur_rate, brent_eur
        FROM analytics.brent_eur
        ORDER BY obs_date DESC
        LIMIT 1;
    """).fetchone()
    con.close()

    return {
        "gazole_idf": {
            "stations_count": stats[0],
            "avg_price_eur": stats[1],
            "min_price_eur": stats[2],
            "max_price_eur": stats[3],
        },
        "latest_brent": {
            "date": str(brent[0]) if brent else None,
            "brent_usd": brent[1] if brent else None,
            "eur_rate": brent[2] if brent else None,
            "brent_eur": brent[3] if brent else None,
        },
    }


@app.get("/gazole/cheapest")
def gazole_cheapest(limit: int = Query(default=5, ge=1, le=50)):
    con = get_connection()
    rows = con.execute("""
        SELECT station_id, departement, ville, adresse, gazole_prix_eur, gazole_maj
        FROM analytics.gazole_idf
        ORDER BY gazole_prix_eur ASC
        LIMIT ?;
    """, [limit]).fetchall()
    con.close()

    return [
        {
            "station_id": r[0],
            "departement": r[1],
            "ville": r[2],
            "adresse": r[3],
            "gazole_prix_eur": r[4],
            "gazole_maj": r[5],
        }
        for r in rows
    ]
