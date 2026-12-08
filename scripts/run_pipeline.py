import subprocess
import sys


ETAPES = [
    "scripts/collect_carburants.py",
    "scripts/collect_brent.py",
    "scripts/collect_fx.py",
    "scripts/load_duckdb.py",
    "scripts/transform_duckdb.py",
    "scripts/transform_macro.py",
    "scripts/test_quality.py",
]


def main():
    for script in ETAPES:
        print(f"=== Exécution de {script} ===")
        subprocess.run([sys.executable, script], check=True)
    print("=== Pipeline FuelFlow IDF terminé avec succès ===")


if __name__ == "__main__":
    main()
