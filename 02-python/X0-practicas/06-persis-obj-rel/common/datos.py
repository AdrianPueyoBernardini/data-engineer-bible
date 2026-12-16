"""Carga de los datos de ensayo y de los resultados esperados (ficheros de /datos)."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DIR_DATOS = RAIZ / "datos"


def _leer(nombre):
    with open(DIR_DATOS / nombre, encoding="utf-8") as f:
        return json.load(f)


def cargar_ensayo():
    """Valles (C), rutas (A) y planes (B) iniciales. Devuelve un dict nuevo en cada llamada."""
    return _leer("ensayo.json")


def cargar_esperados():
    """Resultados esperados por identidad externa (ids de negocio)."""
    return _leer("esperados.json")
