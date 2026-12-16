"""Configuración y conexión a PostgreSQL.

Propiedad de los recursos: quien llama a abrir_conexion() es el dueño de esa conexión
y debe cerrarla (con `with` o con try/finally). Las funciones del repositorio reciben la
conexión y NUNCA la abren ni la cierran.
"""
import configparser
import os
import re
from dataclasses import dataclass
from pathlib import Path

import psycopg

RAIZ = Path(__file__).resolve().parents[1]
_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")


@dataclass(frozen=True)
class ConfigPG:
    host: str = "localhost"
    port: int = 5434
    dbname: str = "p4_lab"
    user: str = "postgres"
    password: str = ""
    schema: str = "p4_lab"

    def __post_init__(self):
        for campo in (self.dbname, self.schema):
            if not _IDENT.match(campo):
                raise ValueError(f"nombre no permitido (usa minúsculas, números y _): {campo!r}")


def cargar_config(ruta_ini=None):
    """Lee config.ini (sección [postgres]); las variables P4_PG_* tienen prioridad."""
    valores = {}
    ruta = Path(ruta_ini or os.environ.get("P4_CONFIG", RAIZ / "config.ini"))
    if ruta.exists():
        parser = configparser.ConfigParser()
        parser.read(ruta, encoding="utf-8")
        if parser.has_section("postgres"):
            valores.update(parser["postgres"])
    for campo in ("host", "port", "dbname", "user", "password", "schema"):
        env = os.environ.get(f"P4_PG_{campo.upper()}")
        if env is not None:
            valores[campo] = env
    if "port" in valores:
        valores["port"] = int(valores["port"])
    return ConfigPG(**valores)


def abrir_conexion(cfg, *, schema=True, dbname=None, autocommit=False):
    """Abre una conexión NUEVA. Con schema=True el search_path apunta al esquema de laboratorio."""
    kwargs = dict(
        host=cfg.host, port=cfg.port, dbname=dbname or cfg.dbname,
        user=cfg.user, password=cfg.password, autocommit=autocommit,
    )
    if schema:
        kwargs["options"] = f"-c search_path={cfg.schema}"
    return psycopg.connect(**kwargs)
