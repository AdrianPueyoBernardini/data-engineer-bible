"""Operaciones del apartado 2 sobre objetos persistentes (ZODB).

Recibe siempre la `raiz` del contexto abierto. No confirma ni revierte: lo decide el que llama.

ZODB no tiene claves foráneas ni lenguaje de consulta: la integridad referencial y los índices
los mantiene este código. Mecanismos de consulta que se usan aquí (y se dicen en los resultados):
  * índice manual (BTree dificultad -> conjunto de ids): búsqueda O(log n)
  * recorrido completo en memoria: O(n), solo aceptable con pocos datos
  * navegación de referencias (valle.rutas): O(nº de rutas de ese valle)
"""
from datetime import date

from BTrees.OOBTree import OOBTree, OOTreeSet

from common.validacion import validar_campo, validar_dificultad, validar_ficha
from nativo.modelos import Plan, Ruta, Valle, a_persistente, a_python


class RutaNoEncontrada(LookupError):
    pass


class RutaConPlanes(RuntimeError):
    """No se borra una ruta que todavía tiene planes (equivale al ON DELETE RESTRICT de SQL)."""


# ---------------------------------------------------------------- raíz e índices
def inicializar_raiz(raiz):
    for nombre in ("valles", "rutas", "planes", "idx_dificultad"):
        if nombre not in raiz:
            raiz[nombre] = OOBTree()


def _indexar(raiz, ruta):
    idx = raiz["idx_dificultad"]
    if ruta.dificultad not in idx:
        idx[ruta.dificultad] = OOTreeSet()
    idx[ruta.dificultad].insert(ruta.id_ruta)


def _desindexar(raiz, ruta):
    raiz["idx_dificultad"][ruta.dificultad].remove(ruta.id_ruta)


# ---------------------------------------------------------------- escritura
def insertar_valle(raiz, v):
    raiz["valles"][v["id_valle"]] = Valle(v["id_valle"], v["nombre"], v["normativa"])


def insertar_ruta(raiz, r):
    validar_dificultad(r["dificultad"])
    validar_ficha(r.get("ficha"))
    valle = raiz["valles"].get(r["id_valle"])
    if valle is None:        # sin FK en el motor, la comprobación es nuestra
        raise KeyError(f"valle inexistente: {r['id_valle']}")
    ruta = Ruta(r["id_ruta"], r["nombre"], r["distancia_km"], r["desnivel_m"],
                r["dificultad"], valle, r.get("ficha"))
    raiz["rutas"][ruta.id_ruta] = ruta
    valle.rutas.append(ruta)
    _indexar(raiz, ruta)


def insertar_plan(raiz, p):
    ruta = obtener_ruta(raiz, p["id_ruta"])
    raiz["planes"][p["id_plan"]] = Plan(
        p["id_plan"], ruta, date.fromisoformat(p["fecha_inicio"]),
        date.fromisoformat(p["fecha_fin"]), p["estado"], p["nombre_ruta_al_planificar"])


def cargar_ensayo(raiz, datos):
    inicializar_raiz(raiz)
    for v in datos["valles"]:
        insertar_valle(raiz, v)
    for r in datos["rutas"]:
        insertar_ruta(raiz, r)
    for p in datos["planes"]:
        insertar_plan(raiz, p)


# ---------------------------------------------------------------- lectura
def obtener_ruta(raiz, id_ruta):
    ruta = raiz["rutas"].get(id_ruta)
    if ruta is None:
        raise RutaNoEncontrada(id_ruta)
    return ruta


def ficha_python(ruta):
    """La ficha como dict/list puros (o None) para comparar y mostrar."""
    return None if ruta.ficha is None else a_python(ruta.ficha)


def contar(raiz, coleccion):
    return len(raiz[coleccion])


# ---------------------------------------------------------------- consultas
def ids_por_dificultad_indice(raiz, dificultad):
    """Consulta por atributo usando el índice manual (no recorre las rutas)."""
    conjunto = raiz["idx_dificultad"].get(dificultad)
    return [] if conjunto is None else sorted(conjunto)


def ids_por_dificultad_recorrido(raiz, dificultad):
    """Misma consulta recorriendo TODOS los objetos: mismo resultado, coste O(n)."""
    return sorted(r.id_ruta for r in raiz["rutas"].values() if r.dificultad == dificultad)


def ids_de_valle(raiz, id_valle):
    """Navega la relación: los A de un C, siguiendo la referencia valle.rutas."""
    valle = raiz["valles"].get(id_valle)
    return [] if valle is None else sorted(r.id_ruta for r in valle.rutas)


def ids_con_material(raiz, elemento):
    """Consulta dentro de la estructura: recorrido en memoria (no hay índice sobre la ficha)."""
    return sorted(r.id_ruta for r in raiz["rutas"].values()
                  if r.ficha is not None and elemento in r.ficha.get("material", []))


def planes_de_ruta(raiz, id_ruta):
    return sorted(p.id_plan for p in raiz["planes"].values() if p.ruta.id_ruta == id_ruta)


# ---------------------------------------------------------------- modificación
def renombrar_ruta(raiz, id_ruta, nombre):
    obtener_ruta(raiz, id_ruta).nombre = nombre            # asignar atributo => ZODB lo detecta


def cambiar_dificultad(raiz, id_ruta, nueva):
    """Cambia el atributo Y mantiene el índice: ese coste lo paga cada escritura."""
    validar_dificultad(nueva)
    ruta = obtener_ruta(raiz, id_ruta)
    _desindexar(raiz, ruta)
    ruta.dificultad = nueva
    _indexar(raiz, ruta)


def actualizar_campo_ficha(raiz, id_ruta, clave, valor):
    """Cambia una clave de la ficha conservando las demás (PersistentMapping avisa a ZODB)."""
    validar_campo(clave, valor)
    ruta = obtener_ruta(raiz, id_ruta)
    if ruta.ficha is None:
        ruta.ficha = a_persistente({})                      # asignación: ZODB lo detecta
    ruta.ficha[clave] = a_persistente(valor)


def quitar_campo_ficha(raiz, id_ruta, clave):
    ruta = obtener_ruta(raiz, id_ruta)
    if ruta.ficha is not None and clave in ruta.ficha:
        del ruta.ficha[clave]


def actualizar_normativa_valle(raiz, id_valle, normativa):
    raiz["valles"][id_valle].normativa = normativa


# ---------------------------------------------------------------- borrado
def borrar_ruta(raiz, id_ruta):
    """Borra un A. El C compartido NO se toca. Orden: comprobar -> desenganchar de todas partes.

    ZODB no cuenta referencias ni borra al instante: el objeto Ruta queda inalcanzable y el
    fichero lo elimina cuando se ejecuta pack() (recolección bajo demanda, no automática).
    """
    ruta = obtener_ruta(raiz, id_ruta)
    if planes_de_ruta(raiz, id_ruta):
        raise RutaConPlanes(f"{id_ruta} tiene planes: bórralos o cancélalos antes")
    ruta.valle.rutas.remove(ruta)
    _desindexar(raiz, ruta)
    del raiz["rutas"][id_ruta]
