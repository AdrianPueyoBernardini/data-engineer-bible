"""Validación de la ficha técnica de una ruta (la estructura variable de A).

Se usa ANTES de escribir, tanto en PostgreSQL (JSONB) como en el almacén nativo.
Así los dos apartados comparten el mismo contrato de datos.

Contrato de los tres "vacíos" (se prueba en tests):
  * ficha NULL (SQL) / None (Python): la ruta nunca ha tenido ficha.
  * clave ausente: ese atributo no está registrado para esa ruta.
  * clave con null (JSON) / None: se consultó el atributo y no se conoce el valor.
    Solo se admite en las claves marcadas como "admite_null".
  * {} y []: ficha o lista vacías pero con valor conocido ("no hay nada").
"""

DIFICULTADES = ("baja", "media", "alta", "muy_alta")
ESTADOS_PLAN = ("planificado", "en_curso", "completado", "cancelado")
TEMPORADAS = ("primavera", "verano", "otoño", "invierno", "todo_el_año")


class FichaInvalida(ValueError):
    """La estructura no cumple el contrato; no se escribe nada."""


def _lista_de_textos(v):
    return isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v)


def _entero(v):
    # bool es subclase de int: se descarta a propósito.
    return type(v) is int and 0 <= v <= 4000


# clave -> (comprobador, admite_null, descripción para el mensaje de error)
REGLAS = {
    "material": (_lista_de_textos, False, "lista de textos no vacíos"),
    "temporada": (lambda v: v in TEMPORADAS, False, f"uno de {TEMPORADAS}"),
    "requiere_permiso": (lambda v: type(v) is bool, False, "booleano"),
    "punto_agua": (lambda v: type(v) is bool, True, "booleano o null (desconocido)"),
    "altitud_max_m": (_entero, False, "entero entre 0 y 4000"),
    "etiquetas": (_lista_de_textos, False, "lista de textos no vacíos"),
    "notas": (lambda v: isinstance(v, str), True, "texto o null"),
}


def validar_campo(clave, valor):
    """Valida un único par clave/valor de la ficha. Devuelve el valor o lanza FichaInvalida."""
    if clave not in REGLAS:
        raise FichaInvalida(f"clave no permitida: {clave!r} (permitidas: {sorted(REGLAS)})")
    comprobador, admite_null, descripcion = REGLAS[clave]
    if valor is None:
        if admite_null:
            return valor
        raise FichaInvalida(f"{clave!r} no admite null; se espera {descripcion}")
    if not comprobador(valor):
        raise FichaInvalida(f"valor inválido para {clave!r}: {valor!r}; se espera {descripcion}")
    return valor


def validar_ficha(ficha):
    """Valida la ficha completa. None es válido (ruta sin ficha). Devuelve la ficha."""
    if ficha is None:
        return None
    if not isinstance(ficha, dict):
        raise FichaInvalida(f"la ficha debe ser un objeto (dict) o None, no {type(ficha).__name__}")
    errores = []
    for clave, valor in ficha.items():
        try:
            validar_campo(clave, valor)
        except FichaInvalida as e:
            errores.append(str(e))
    if errores:
        raise FichaInvalida("; ".join(errores))
    return ficha


def validar_dificultad(dificultad):
    if dificultad not in DIFICULTADES:
        raise ValueError(f"dificultad inválida: {dificultad!r} (admitidas: {DIFICULTADES})")
    return dificultad
