"""Operaciones del apartado 1 (objeto-relacional) sobre PostgreSQL + JSONB.

Todas las funciones reciben una conexión ya abierta y NO hacen commit (salvo cambio_atomico,
que es dueña de su propia conexión). Así el que llama decide dónde empieza y acaba la transacción.
"""
from datetime import date

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from common.validacion import validar_campo, validar_dificultad, validar_ficha
from objrel.db import abrir_conexion


class RutaNoEncontrada(LookupError):
    pass


class FalloSimulado(RuntimeError):
    """Fallo provocado a propósito para probar el rollback."""


# ---------------------------------------------------------------- escritura inicial
def insertar_valle(conn, v):
    conn.execute(
        "INSERT INTO valle (id_valle, nombre, normativa) VALUES (%s, %s, %s)",
        (v["id_valle"], v["nombre"], v["normativa"]),
    )


def insertar_ruta(conn, r):
    """Valida ficha y dificultad EN EL PROGRAMA antes de escribir (y la BD vuelve a vigilar)."""
    validar_dificultad(r["dificultad"])
    ficha = validar_ficha(r.get("ficha"))
    conn.execute(
        """INSERT INTO ruta (id_ruta, nombre, distancia_km, desnivel_m, dificultad, id_valle, ficha)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (r["id_ruta"], r["nombre"], r["distancia_km"], r["desnivel_m"], r["dificultad"],
         r["id_valle"], None if ficha is None else Jsonb(ficha)),   # None -> NULL de SQL
    )


def insertar_plan(conn, p):
    conn.execute(
        """INSERT INTO plan (id_plan, id_ruta, fecha_inicio, fecha_fin, estado, nombre_ruta_al_planificar)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (p["id_plan"], p["id_ruta"], date.fromisoformat(p["fecha_inicio"]),
         date.fromisoformat(p["fecha_fin"]), p["estado"], p["nombre_ruta_al_planificar"]),
    )


def cargar_ensayo(conn, datos):
    """Orden por dependencias: primero C (valle), luego A (ruta), luego B (plan)."""
    for v in datos["valles"]:
        insertar_valle(conn, v)
    for r in datos["rutas"]:
        insertar_ruta(conn, r)
    for p in datos["planes"]:
        insertar_plan(conn, p)


# ---------------------------------------------------------------- lectura
def obtener_ruta(conn, id_ruta):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """SELECT id_ruta, nombre, distancia_km, desnivel_m, dificultad, id_valle, ficha
               FROM ruta WHERE id_ruta = %s""", (id_ruta,))
        fila = cur.fetchone()
    if fila is None:
        raise RutaNoEncontrada(id_ruta)
    return fila


def obtener_plan(conn, id_plan):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM plan WHERE id_plan = %s", (id_plan,))
        return cur.fetchone()


def contar(conn, tabla):
    if tabla not in ("valle", "ruta", "plan"):
        raise ValueError(tabla)
    return conn.execute(f"SELECT count(*) FROM {tabla}").fetchone()[0]


def _ids(conn, sql, params=()):
    return sorted(f[0] for f in conn.execute(sql, params).fetchall())


# ---------------------------------------------------------------- C. tres consultas
def ids_por_dificultad(conn, dificultad):
    """1) Por atributo simple (columna tipada)."""
    return _ids(conn, "SELECT id_ruta FROM ruta WHERE dificultad = %s", (dificultad,))


def ids_requieren_permiso(conn):
    """2a) Dentro de la estructura con contención: operador @> (lo acelera un índice GIN)."""
    return _ids(conn, "SELECT id_ruta FROM ruta WHERE ficha @> %s", (Jsonb({"requiere_permiso": True}),))


def ids_con_material(conn, elemento):
    """2b) Elemento dentro de un array de la ficha: operador ? sobre ficha->'material'."""
    return _ids(conn, "SELECT id_ruta FROM ruta WHERE ficha -> 'material' ? %s::text", (elemento,))


def rutas_del_valle(conn, nombre_valle):
    """3) Combina A con C (JOIN por la clave foránea)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """SELECT r.id_ruta, r.nombre, v.nombre AS valle, v.normativa
               FROM ruta r JOIN valle v ON v.id_valle = r.id_valle
               WHERE v.nombre = %s ORDER BY r.id_ruta""", (nombre_valle,))
        return cur.fetchall()


# ---------------------------------------------------------------- NULL / ausente / vacío
def ids_ficha_sql_null(conn):
    return _ids(conn, "SELECT id_ruta FROM ruta WHERE ficha IS NULL")


def ids_ficha_vacia(conn):
    return _ids(conn, "SELECT id_ruta FROM ruta WHERE ficha = '{}'::jsonb")


def ids_con_clave(conn, clave):
    """Clave PRESENTE (aunque su valor sea null JSON): operador ? sobre el objeto."""
    return _ids(conn, "SELECT id_ruta FROM ruta WHERE ficha ? %s::text", (clave,))


def ids_clave_null_json(conn, clave):
    """Clave presente con valor null JSON (distinto de ausente y de NULL de SQL)."""
    return _ids(conn, "SELECT id_ruta FROM ruta WHERE ficha -> %s::text = 'null'::jsonb", (clave,))


def ids_texto_nulo_ingenuo(conn, clave):
    """TRAMPA: ->> devuelve NULL de SQL en los TRES casos. Solo sirve para enseñar el error."""
    return _ids(conn, "SELECT id_ruta FROM ruta WHERE ficha ->> %s::text IS NULL", (clave,))


# ---------------------------------------------------------------- D. modificar sin perder datos
def actualizar_campo_ficha(conn, id_ruta, clave, valor):
    """Cambia UNA clave de la ficha en el propio servidor (jsonb_set), sin leer y reescribir todo.

    COALESCE crea la ficha si era NULL. Hacerlo en SQL evita el 'leer-modificar-escribir' en Python,
    donde dos procesos podrían pisarse y se perdería parte de la estructura.
    """
    validar_campo(clave, valor)
    cur = conn.execute(
        """UPDATE ruta
           SET ficha = jsonb_set(COALESCE(ficha, '{}'::jsonb), ARRAY[%s::text], %s, true)
           WHERE id_ruta = %s""",
        (clave, Jsonb(valor), id_ruta),   # Jsonb(None) guarda el null JSON, no un NULL SQL
    )
    if cur.rowcount == 0:
        raise RutaNoEncontrada(id_ruta)


def quitar_campo_ficha(conn, id_ruta, clave):
    """Deja la clave AUSENTE (operador - de JSONB). No es lo mismo que ponerla a null."""
    cur = conn.execute("UPDATE ruta SET ficha = ficha - %s::text WHERE id_ruta = %s", (clave, id_ruta))
    if cur.rowcount == 0:
        raise RutaNoEncontrada(id_ruta)


def renombrar_ruta(conn, id_ruta, nombre):
    cur = conn.execute("UPDATE ruta SET nombre = %s WHERE id_ruta = %s", (nombre, id_ruta))
    if cur.rowcount == 0:
        raise RutaNoEncontrada(id_ruta)


def actualizar_normativa_valle(conn, id_valle, normativa):
    """C cambia una sola vez y todas las rutas que la referencian lo ven."""
    conn.execute("UPDATE valle SET normativa = %s WHERE id_valle = %s", (normativa, id_valle))


# ---------------------------------------------------------------- E. transacción con rollback
def cambio_atomico(cfg, id_ruta, clave, valor, plan, fallar=False):
    """Modifica la ficha de A y crea un B en UNA transacción: o entran los dos o ninguno.

    ABRIR conexión -> INICIAR (implícito al primer execute) -> INTENTAR -> CONFIRMAR
    -> si falla: REVERTIR -> FINALMENTE: CERRAR. Esta función es dueña de su conexión.
    """
    conn = abrir_conexion(cfg)
    try:
        actualizar_campo_ficha(conn, id_ruta, clave, valor)   # cambio válido
        insertar_plan(conn, plan)                              # segundo cambio
        if fallar:
            raise FalloSimulado("fallo provocado antes de confirmar")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
