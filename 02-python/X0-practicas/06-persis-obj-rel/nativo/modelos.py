"""Objetos persistentes del apartado 2 (ZODB). Son clases Python normales que heredan de Persistent:
NO hay tablas, ni columnas, ni conversión a filas. Las referencias entre objetos son referencias
reales (Plan.ruta apunta a una Ruta; Ruta.valle apunta a un Valle).

ZODB detecta un cambio cuando se ASIGNA un atributo de un objeto Persistent o se modifica un
contenedor persistente (PersistentMapping / PersistentList / BTrees). Un dict o list "normal"
anidado NO avisa a ZODB: por eso la ficha se guarda con contenedores persistentes.
"""
from persistent import Persistent
from persistent.list import PersistentList
from persistent.mapping import PersistentMapping


def a_persistente(valor):
    """dict -> PersistentMapping, list -> PersistentList (recursivo). El resto, tal cual."""
    if isinstance(valor, dict):
        return PersistentMapping({k: a_persistente(v) for k, v in valor.items()})
    if isinstance(valor, list):
        return PersistentList(a_persistente(v) for v in valor)
    return valor


def a_python(valor):
    """Inverso de a_persistente: devuelve dict/list puros (útil para comparar y mostrar)."""
    if isinstance(valor, (dict, PersistentMapping)):
        return {k: a_python(v) for k, v in valor.items()}
    if isinstance(valor, (list, PersistentList)):
        return [a_python(v) for v in valor]
    return valor


class Valle(Persistent):
    """C: entidad compartida con identidad propia. Muchas rutas apuntan al mismo objeto."""

    def __init__(self, id_valle, nombre, normativa):
        self.id_valle = id_valle
        self.nombre = nombre
        self.normativa = normativa
        self.rutas = PersistentList()      # navegación inversa: los A de este C


class Ruta(Persistent):
    """A: ficha como objeto anidado dentro del propietario (no es una tabla aparte)."""

    def __init__(self, id_ruta, nombre, distancia_km, desnivel_m, dificultad, valle, ficha=None):
        self.id_ruta = id_ruta
        self.nombre = nombre
        self.distancia_km = distancia_km
        self.desnivel_m = desnivel_m
        self.dificultad = dificultad
        self.valle = valle                              # REFERENCIA, no copia
        self.ficha = None if ficha is None else a_persistente(ficha)


class Plan(Persistent):
    """B: referencia a la Ruta + copia (instantánea) del nombre que tenía al planificar."""

    def __init__(self, id_plan, ruta, fecha_inicio, fecha_fin, estado, nombre_ruta_al_planificar):
        self.id_plan = id_plan
        self.ruta = ruta
        self.fecha_inicio = fecha_inicio
        self.fecha_fin = fecha_fin
        self.estado = estado
        self.nombre_ruta_al_planificar = nombre_ruta_al_planificar


class RutaIngenua(Persistent):
    """SOLO PARA LA PRUEBA de detección de cambios: guarda la ficha en un dict normal."""

    def __init__(self, id_ruta, ficha):
        self.id_ruta = id_ruta
        self.ficha = ficha          # dict plano: mutarlo por dentro NO se detecta
