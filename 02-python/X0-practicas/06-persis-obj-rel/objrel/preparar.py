"""Prepara el laboratorio del apartado 1. Se puede ejecutar sobre una base vacía (o inexistente)
y repetir cuantas veces haga falta: reconstruye el esquema de laboratorio y recarga el lote.

    python -m objrel.preparar              # esquema + datos de ensayo
    python -m objrel.preparar --sin-datos  # solo esquema
"""
import argparse
from pathlib import Path

from psycopg import sql

from common.datos import cargar_ensayo
from objrel.db import abrir_conexion, cargar_config
from objrel.repositorio import cargar_ensayo as insertar_lote

SCHEMA_SQL = Path(__file__).with_name("schema.sql")


def crear_base_si_falta(cfg):
    """Crea la base de laboratorio si no existe (necesita permiso CREATEDB)."""
    with abrir_conexion(cfg, schema=False, dbname="postgres", autocommit=True) as conn:
        existe = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (cfg.dbname,)).fetchone()
        if not existe:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cfg.dbname)))


def preparar(cfg, con_datos=True):
    """Devuelve la versión del servidor. Todo ocurre en una transacción: o queda todo o nada."""
    crear_base_si_falta(cfg)
    conn = abrir_conexion(cfg, schema=False)
    try:
        esquema = sql.Identifier(cfg.schema)
        conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(esquema))
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(esquema))
        conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(esquema))
        conn.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
        if con_datos:
            insertar_lote(conn, cargar_ensayo())
        version = conn.execute("SHOW server_version").fetchone()[0]
        conn.commit()
        return version
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--sin-datos", action="store_true", help="no cargar el lote de ensayo")
    args = parser.parse_args()
    cfg = cargar_config()
    version = preparar(cfg, con_datos=not args.sin_datos)
    print(f"PostgreSQL {version} | base={cfg.dbname} esquema={cfg.schema} | laboratorio listo")


if __name__ == "__main__":
    main()
