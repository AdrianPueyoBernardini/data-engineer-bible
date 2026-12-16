"""Fixtures comunes. Cada prueba parte de datos conocidos (lote de ensayo) y no depende de las demás."""
from dataclasses import replace

import psycopg
import pytest
from psycopg import sql

from common.datos import cargar_ensayo, cargar_esperados
from nativo.almacen import Almacen
from nativo.repositorio import cargar_ensayo as cargar_nativo
from objrel.db import abrir_conexion, cargar_config
from objrel.preparar import preparar


@pytest.fixture
def ensayo():
    return cargar_ensayo()


@pytest.fixture
def esperados():
    return cargar_esperados()


# ------------------------------------------------------------------ apartado 1 (PostgreSQL)
def _borrar_base(cfg, nombre):
    with abrir_conexion(cfg, schema=False, dbname="postgres", autocommit=True) as c:
        c.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(nombre)))


@pytest.fixture(scope="session")
def cfg_pg():
    """Config de PostgreSQL con una base SOLO para pruebas (se borra al terminar)."""
    cfg = replace(cargar_config(), dbname="p4_lab_test")
    try:
        abrir_conexion(cfg, schema=False, dbname="postgres").close()
    except psycopg.OperationalError as e:
        pytest.skip(f"PostgreSQL no disponible con la configuración actual: {e}")
    yield cfg
    _borrar_base(cfg, cfg.dbname)


@pytest.fixture
def pg(cfg_pg):
    """Esquema de laboratorio recién preparado con el lote de ensayo."""
    preparar(cfg_pg)
    return cfg_pg


# ------------------------------------------------------------------ apartado 2 (ZODB)
@pytest.fixture
def ruta_almacen(tmp_path):
    return tmp_path / "lab_nativo" / "almacen.fs"      # almacén temporal por prueba


@pytest.fixture
def almacen(ruta_almacen, ensayo):
    """Almacén ZODB temporal con el lote de ensayo ya confirmado."""
    with Almacen(ruta_almacen) as alm:
        with alm.contexto() as ctx:
            cargar_nativo(ctx.raiz, ensayo)
            ctx.confirmar()
        yield alm
