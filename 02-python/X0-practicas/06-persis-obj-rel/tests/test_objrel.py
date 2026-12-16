"""Pruebas de aceptación del apartado 1 (objeto-relacional, PostgreSQL + JSONB).

Regla: la evidencia es una lectura posterior desde OTRA conexión, no un mensaje "OK".
"""
import copy
from dataclasses import replace
from datetime import date

import psycopg
import pytest

from common.validacion import FichaInvalida
from objrel import repositorio as repo
from objrel.db import abrir_conexion
from objrel.preparar import preparar
from tests.conftest import _borrar_base


def leer_ruta_en_conexion_nueva(cfg, id_ruta):
    with abrir_conexion(cfg) as conn:
        return repo.obtener_ruta(conn, id_ruta)


def ruta_ensayo(ensayo, id_ruta):
    return next(r for r in ensayo["rutas"] if r["id_ruta"] == id_ruta)


# ----------------------------------------------------------------- preparar / guardar
def test_preparar_sobre_base_vacia_es_repetible(cfg_pg, esperados):
    cfg = replace(cfg_pg, dbname="p4_lab_vacia")
    _borrar_base(cfg, cfg.dbname)                      # base inexistente = punto de partida vacío
    try:
        for _ in range(2):                             # repetible
            preparar(cfg)
            with abrir_conexion(cfg) as conn:
                assert repo.contar(conn, "valle") == esperados["conteos_iniciales"]["valles"]
                assert repo.contar(conn, "ruta") == esperados["conteos_iniciales"]["rutas"]
                assert repo.contar(conn, "plan") == esperados["conteos_iniciales"]["planes"]
    finally:
        _borrar_base(cfg, cfg.dbname)


def test_guardar_a_con_estructura_se_recupera_en_otra_conexion(pg, ensayo):
    for original in ensayo["rutas"]:
        leida = leer_ruta_en_conexion_nueva(pg, original["id_ruta"])
        assert leida["ficha"] == original["ficha"]            # estructura idéntica (None incluido)
        assert leida["nombre"] == original["nombre"]
        assert float(leida["distancia_km"]) == original["distancia_km"]
        assert leida["id_valle"] == original["id_valle"]


def test_estructura_invalida_se_rechaza_antes_de_escribir(pg, ensayo):
    nueva = copy.deepcopy(ruta_ensayo(ensayo, "R001"))
    nueva.update(id_ruta="R900", ficha={"temporada": "mayo"})
    with abrir_conexion(pg) as conn:
        with pytest.raises(FichaInvalida):
            repo.insertar_ruta(conn, nueva)
        conn.rollback()
    with abrir_conexion(pg) as conn:
        assert repo.contar(conn, "ruta") == 6                 # nada se ha escrito


# ----------------------------------------------------------------- consultas
def test_consulta_por_atributo_simple(pg, esperados):
    with abrir_conexion(pg) as conn:
        assert repo.ids_por_dificultad(conn, "alta") == esperados["dificultad_alta"]


def test_consulta_dentro_de_la_estructura(pg, esperados):
    with abrir_conexion(pg) as conn:
        assert repo.ids_requieren_permiso(conn) == esperados["requiere_permiso_true"]
        assert repo.ids_con_material(conn, "crampones") == esperados["con_crampones"]


def test_consulta_que_combina_a_con_c(pg, esperados):
    with abrir_conexion(pg) as conn:
        filas = repo.rutas_del_valle(conn, "Ordesa")
        assert [f["id_ruta"] for f in filas] == esperados["rutas_del_valle_Ordesa"]
        assert all("Parque Nacional" in f["normativa"] for f in filas)


# ----------------------------------------------------------------- modificación parcial
def test_modificacion_parcial_conserva_el_resto(pg, ensayo):
    original = ruta_ensayo(ensayo, "R001")["ficha"]
    with abrir_conexion(pg) as conn:
        repo.actualizar_campo_ficha(conn, "R001", "temporada", "invierno")
        conn.commit()
    ficha = leer_ruta_en_conexion_nueva(pg, "R001")["ficha"]
    assert ficha["temporada"] == "invierno"                   # el campo nuevo
    esperado = {**original, "temporada": "invierno"}          # y TODO lo demás intacto
    assert ficha == esperado


def test_modificacion_parcial_sobre_ficha_vacia_y_sin_ficha(pg):
    with abrir_conexion(pg) as conn:
        repo.actualizar_campo_ficha(conn, "R004", "temporada", "verano")       # era {}
        repo.actualizar_campo_ficha(conn, "R005", "requiere_permiso", True)    # era NULL
        conn.commit()
    assert leer_ruta_en_conexion_nueva(pg, "R004")["ficha"] == {"temporada": "verano"}
    assert leer_ruta_en_conexion_nueva(pg, "R005")["ficha"] == {"requiere_permiso": True}


def test_modificacion_con_valor_invalido_no_toca_nada(pg, ensayo):
    with abrir_conexion(pg) as conn:
        with pytest.raises(FichaInvalida):
            repo.actualizar_campo_ficha(conn, "R001", "temporada", "mayo")
    assert leer_ruta_en_conexion_nueva(pg, "R001")["ficha"] == ruta_ensayo(ensayo, "R001")["ficha"]


# ----------------------------------------------------------------- nulo / ausente / vacío
def test_estados_nulo_ausente_y_vacio(pg, esperados):
    with abrir_conexion(pg) as conn:
        assert repo.ids_ficha_sql_null(conn) == esperados["ficha_sql_null"]                # NULL SQL
        assert repo.ids_ficha_vacia(conn) == esperados["ficha_vacia"]                      # {}
        assert repo.ids_con_clave(conn, "punto_agua") == esperados["clave_punto_agua_presente"]
        assert repo.ids_clave_null_json(conn, "punto_agua") == esperados["punto_agua_null_json"]
        # la trampa: ->> IS NULL mezcla los tres casos
        assert repo.ids_texto_nulo_ingenuo(conn, "punto_agua") == esperados["punto_agua_texto_nulo_ingenuo"]


def test_quitar_clave_es_distinto_de_poner_null(pg):
    with abrir_conexion(pg) as conn:
        repo.quitar_campo_ficha(conn, "R001", "punto_agua")           # ausente
        repo.actualizar_campo_ficha(conn, "R003", "punto_agua", None)  # null JSON
        conn.commit()
    with abrir_conexion(pg) as conn:
        assert "punto_agua" not in repo.obtener_ruta(conn, "R001")["ficha"]
        ficha_r003 = repo.obtener_ruta(conn, "R003")["ficha"]
        assert "punto_agua" in ficha_r003 and ficha_r003["punto_agua"] is None
        assert repo.ids_clave_null_json(conn, "punto_agua") == ["R002", "R003"]


# ----------------------------------------------------------------- transacción con rollback
PLAN_NUEVO = {"id_plan": "P003", "id_ruta": "R001", "fecha_inicio": "2027-08-01",
              "fecha_fin": "2027-08-02", "estado": "planificado",
              "nombre_ruta_al_planificar": "Ibones de Anayet"}


def test_transaccion_con_exito_aplica_los_dos_cambios(pg):
    repo.cambio_atomico(pg, "R001", "temporada", "invierno", PLAN_NUEVO)
    with abrir_conexion(pg) as conn:
        assert repo.obtener_ruta(conn, "R001")["ficha"]["temporada"] == "invierno"
        assert repo.obtener_plan(conn, "P003")["id_ruta"] == "R001"


def test_fallo_antes_de_confirmar_no_deja_ninguno_de_los_dos_cambios(pg, ensayo):
    with pytest.raises(repo.FalloSimulado):
        repo.cambio_atomico(pg, "R001", "temporada", "invierno", PLAN_NUEVO, fallar=True)
    with abrir_conexion(pg) as conn:                              # conexión NUEVA
        assert repo.obtener_ruta(conn, "R001")["ficha"] == ruta_ensayo(ensayo, "R001")["ficha"]
        assert repo.obtener_plan(conn, "P003") is None
        assert repo.contar(conn, "plan") == 2


def test_fallo_por_restriccion_de_la_bd_tambien_revierte(pg, ensayo):
    plan_malo = {**PLAN_NUEVO, "fecha_inicio": "2027-08-05", "fecha_fin": "2027-08-01"}
    with pytest.raises(psycopg.errors.CheckViolation):
        repo.cambio_atomico(pg, "R001", "temporada", "invierno", plan_malo)
    with abrir_conexion(pg) as conn:
        assert repo.obtener_ruta(conn, "R001")["ficha"] == ruta_ensayo(ensayo, "R001")["ficha"]
        assert repo.contar(conn, "plan") == 2


@pytest.mark.parametrize("fallar", [False, True])
def test_la_conexion_se_cierra_tras_exito_y_tras_fallo(pg, monkeypatch, fallar):
    abiertas = []
    original = repo.abrir_conexion

    def espia(*a, **k):
        c = original(*a, **k)
        abiertas.append(c)
        return c

    monkeypatch.setattr(repo, "abrir_conexion", espia)
    try:
        repo.cambio_atomico(pg, "R001", "temporada", "invierno", PLAN_NUEVO, fallar=fallar)
    except repo.FalloSimulado:
        pass
    assert len(abiertas) == 1 and abiertas[0].closed


# ----------------------------------------------------------------- relación con C
def test_c_compartida_cambia_sin_tocar_a_sus_referentes(pg):
    antes = {i: leer_ruta_en_conexion_nueva(pg, i) for i in ("R001", "R002")}
    with abrir_conexion(pg) as conn:
        repo.actualizar_normativa_valle(conn, "V01", "Normativa nueva del valle")
        conn.commit()
    with abrir_conexion(pg) as conn:
        filas = repo.rutas_del_valle(conn, "Tena")
        assert [f["normativa"] for f in filas] == ["Normativa nueva del valle"] * 2
    for i in ("R001", "R002"):                                  # las filas de A no cambiaron
        assert leer_ruta_en_conexion_nueva(pg, i) == antes[i]


def test_borrar_a_conserva_c_y_borrar_c_en_uso_se_prohibe(pg):
    with abrir_conexion(pg) as conn:
        conn.execute("DELETE FROM ruta WHERE id_ruta = 'R002'")
        conn.commit()
    with abrir_conexion(pg) as conn:
        assert [f["id_ruta"] for f in repo.rutas_del_valle(conn, "Tena")] == ["R001"]   # V01 sigue
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            conn.execute("DELETE FROM valle WHERE id_valle = 'V01'")


def test_referencia_a_valle_inexistente_se_rechaza(pg, ensayo):
    nueva = {**ruta_ensayo(ensayo, "R001"), "id_ruta": "R901", "id_valle": "V99"}
    with abrir_conexion(pg) as conn:
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            repo.insertar_ruta(conn, nueva)


def test_el_historico_es_copia_y_no_referencia(pg):
    with abrir_conexion(pg) as conn:
        repo.renombrar_ruta(conn, "R001", "Anayet (nombre nuevo)")
        conn.commit()
    with abrir_conexion(pg) as conn:
        assert repo.obtener_ruta(conn, "R001")["nombre"] == "Anayet (nombre nuevo)"
        assert repo.obtener_plan(conn, "P001")["nombre_ruta_al_planificar"] == "Ibones de Anayet"
        assert repo.obtener_plan(conn, "P001")["fecha_inicio"] == date(2027, 7, 10)
