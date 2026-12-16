import pytest

from common.validacion import FichaInvalida, validar_campo, validar_ficha


def test_ficha_valida_y_none_se_aceptan():
    assert validar_ficha(None) is None
    assert validar_ficha({}) == {}
    validar_ficha({"material": [], "punto_agua": None, "temporada": "verano"})


@pytest.mark.parametrize("ficha", [
    {"desconocida": 1},                     # clave no permitida
    {"temporada": "mayo"},                  # valor fuera de lo admitido
    {"requiere_permiso": 1},                # int no es bool
    {"requiere_permiso": None},             # esta clave no admite null
    {"material": ["botas", ""]},            # elemento vacío
    {"altitud_max_m": True},                # bool disfrazado de entero
    {"altitud_max_m": 9000},                # fuera de rango
    ["no", "es", "objeto"],                 # no es un dict
])
def test_ficha_invalida_se_rechaza(ficha):
    with pytest.raises(FichaInvalida):
        validar_ficha(ficha)


def test_validar_campo_admite_null_solo_donde_corresponde():
    assert validar_campo("punto_agua", None) is None
    with pytest.raises(FichaInvalida):
        validar_campo("temporada", None)
