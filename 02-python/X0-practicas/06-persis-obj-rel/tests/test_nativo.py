"""Pruebas de aceptación del apartado 2 (objetos nativos, ZODB).

Regla: tras confirmar o revertir se CIERRA el contexto y se lee desde uno NUEVO.
La identidad se comprueba con el id de negocio y con el oid persistente (_p_oid),
nunca con direcciones de memoria: dos cargas distintas dan instancias distintas.
"""
import pytest
from ZODB.POSException import POSKeyError

from nativo import repositorio as repo
from nativo.almacen import Almacen
from nativo.modelos import RutaIngenua
from nativo.repositorio import ficha_python


def ruta_ensayo(ensayo, id_ruta):
    return next(r for r in ensayo["rutas"] if r["id_ruta"] == id_ruta)


# ----------------------------------------------------------------- guardar y recuperar
def test_objetos_recuperables_en_un_contexto_nuevo(almacen, ensayo, esperados):
    with almacen.contexto() as ctx:                               # contexto NUEVO
        raiz = ctx.raiz
        assert repo.contar(raiz, "valles") == esperados["conteos_iniciales"]["valles"]
        assert repo.contar(raiz, "rutas") == esperados["conteos_iniciales"]["rutas"]
        assert repo.contar(raiz, "planes") == esperados["conteos_iniciales"]["planes"]
        for original in ensayo["rutas"]:
            ruta = repo.obtener_ruta(raiz, original["id_ruta"])
            assert ruta.nombre == original["nombre"]
            assert ruta.valle.id_valle == original["id_valle"]
            assert ficha_python(ruta) == original["ficha"]        # estructura como parte del objeto


def test_los_datos_sobreviven_a_cerrar_y_reabrir_el_almacen(ruta_almacen, ensayo):
    with Almacen(ruta_almacen) as alm:
        with alm.contexto() as ctx:
            repo.cargar_ensayo(ctx.raiz, ensayo)
            ctx.confirmar()
    assert alm.cerrado
    with Almacen(ruta_almacen) as alm2:                           # "otra ejecución"
        with alm2.contexto() as ctx:
            assert repo.contar(ctx.raiz, "rutas") == 6


def test_estructura_invalida_se_rechaza_antes_de_escribir(almacen, ensayo):
    from common.validacion import FichaInvalida
    mala = {**ruta_ensayo(ensayo, "R001"), "id_ruta": "R900", "ficha": {"temporada": "mayo"}}
    with almacen.contexto() as ctx:
        with pytest.raises(FichaInvalida):
            repo.insertar_ruta(ctx.raiz, mala)
        assert "R900" not in ctx.raiz["rutas"]


# ----------------------------------------------------------------- referencia compartida
def test_dos_a_apuntan_a_la_misma_identidad_de_c(almacen):
    with almacen.contexto() as ctx:                               # contexto nuevo tras confirmar
        r1 = repo.obtener_ruta(ctx.raiz, "R001")
        r2 = repo.obtener_ruta(ctx.raiz, "R002")
        assert r1.valle.id_valle == r2.valle.id_valle == "V01"    # identidad de negocio
        assert r1.valle._p_oid == r2.valle._p_oid                 # identidad persistente (oid)
        assert r1.valle is r2.valle                               # y UNA sola instancia en el contexto
        assert r1.valle is ctx.raiz["valles"]["V01"]
        otra = repo.obtener_ruta(ctx.raiz, "R003")
        assert otra.valle._p_oid != r1.valle._p_oid               # otro valle, otra identidad


def test_la_identidad_se_mantiene_entre_contextos_pero_no_la_instancia(almacen):
    with almacen.contexto() as ctx1:
        oid1 = repo.obtener_ruta(ctx1.raiz, "R001").valle._p_oid
        instancia1 = repo.obtener_ruta(ctx1.raiz, "R001").valle
        with almacen.contexto() as ctx2:
            instancia2 = repo.obtener_ruta(ctx2.raiz, "R001").valle
            assert instancia2._p_oid == oid1                      # misma identidad persistente
            assert instancia2 is not instancia1                   # distinta instancia en memoria


def test_cambiar_c_se_ve_desde_todos_sus_referentes(almacen):
    with almacen.contexto() as ctx:
        repo.actualizar_normativa_valle(ctx.raiz, "V01", "Normativa nueva del valle")
        ctx.confirmar()
    with almacen.contexto() as ctx:
        for id_ruta in ("R001", "R002"):
            assert repo.obtener_ruta(ctx.raiz, id_ruta).valle.normativa == "Normativa nueva del valle"


# ----------------------------------------------------------------- consultas
def test_consulta_por_atributo_con_indice_y_con_recorrido(almacen, esperados):
    with almacen.contexto() as ctx:
        assert repo.ids_por_dificultad_indice(ctx.raiz, "alta") == esperados["dificultad_alta"]
        assert repo.ids_por_dificultad_recorrido(ctx.raiz, "alta") == esperados["dificultad_alta"]
        assert repo.ids_por_dificultad_indice(ctx.raiz, "inexistente") == []


def test_consulta_que_navega_la_relacion(almacen, esperados):
    with almacen.contexto() as ctx:
        assert repo.ids_de_valle(ctx.raiz, "V02") == esperados["rutas_del_valle_Ordesa"]
        assert repo.ids_de_valle(ctx.raiz, "V01") == esperados["rutas_del_valle_Tena"]


def test_consulta_dentro_de_la_estructura_por_recorrido(almacen, esperados):
    with almacen.contexto() as ctx:
        assert repo.ids_con_material(ctx.raiz, "crampones") == esperados["con_crampones"]


def test_el_indice_se_mantiene_al_cambiar_el_atributo(almacen):
    with almacen.contexto() as ctx:
        repo.cambiar_dificultad(ctx.raiz, "R002", "muy_alta")
        ctx.confirmar()
    with almacen.contexto() as ctx:
        assert repo.ids_por_dificultad_indice(ctx.raiz, "alta") == ["R005"]
        assert repo.ids_por_dificultad_indice(ctx.raiz, "muy_alta") == ["R002", "R006"]
        assert repo.ids_por_dificultad_recorrido(ctx.raiz, "alta") == ["R005"]


# ----------------------------------------------------------------- modificar, confirmar, revertir
def test_modificar_confirmar_y_revertir(almacen):
    ctx = almacen.contexto()
    ctx.iniciar()
    repo.renombrar_ruta(ctx.raiz, "R001", "Actualizado")
    ctx.confirmar()
    ctx.iniciar()
    repo.renombrar_ruta(ctx.raiz, "R001", "Cambio que debe desaparecer")
    ctx.revertir()
    assert repo.obtener_ruta(ctx.raiz, "R001").nombre == "Actualizado"      # mismo contexto
    ctx.cerrar()
    with almacen.contexto() as nuevo:                                       # contexto nuevo
        assert repo.obtener_ruta(nuevo.raiz, "R001").nombre == "Actualizado"
    almacen.cerrar()
    with Almacen(almacen.ruta) as reabierto:                                # y desde el fichero
        with reabierto.contexto() as desde_disco:
            assert repo.obtener_ruta(desde_disco.raiz, "R001").nombre == "Actualizado"


def test_rollback_de_una_modificacion_parcial_de_la_ficha(almacen, ensayo):
    original = ruta_ensayo(ensayo, "R001")["ficha"]
    with almacen.contexto() as ctx:
        repo.actualizar_campo_ficha(ctx.raiz, "R001", "temporada", "invierno")
        repo.renombrar_ruta(ctx.raiz, "R001", "No debe quedar")
        ctx.revertir()
    with almacen.contexto() as ctx:
        ruta = repo.obtener_ruta(ctx.raiz, "R001")
        assert ficha_python(ruta) == original
        assert ruta.nombre == "Ibones de Anayet"


def test_cerrar_el_contexto_sin_confirmar_descarta_los_cambios(almacen):
    ctx = almacen.contexto()
    repo.renombrar_ruta(ctx.raiz, "R001", "Sin confirmar")
    ctx.cerrar()
    assert ctx.cerrado
    with almacen.contexto() as nuevo:
        assert repo.obtener_ruta(nuevo.raiz, "R001").nombre == "Ibones de Anayet"


def test_modificacion_parcial_de_la_ficha_conserva_el_resto(almacen, ensayo):
    original = ruta_ensayo(ensayo, "R001")["ficha"]
    with almacen.contexto() as ctx:
        repo.actualizar_campo_ficha(ctx.raiz, "R001", "temporada", "invierno")
        repo.actualizar_campo_ficha(ctx.raiz, "R001", "material", ["botas", "bastones", "crampones"])
        ctx.confirmar()
    with almacen.contexto() as ctx:
        ficha = ficha_python(repo.obtener_ruta(ctx.raiz, "R001"))
        assert ficha == {**original, "temporada": "invierno",
                         "material": ["botas", "bastones", "crampones"]}


def test_modificacion_sobre_ficha_vacia_y_sin_ficha(almacen):
    with almacen.contexto() as ctx:
        repo.actualizar_campo_ficha(ctx.raiz, "R004", "temporada", "verano")        # era {}
        repo.actualizar_campo_ficha(ctx.raiz, "R005", "punto_agua", None)           # era None
        ctx.confirmar()
    with almacen.contexto() as ctx:
        assert ficha_python(repo.obtener_ruta(ctx.raiz, "R004")) == {"temporada": "verano"}
        assert ficha_python(repo.obtener_ruta(ctx.raiz, "R005")) == {"punto_agua": None}


# ----------------------------------------------------------------- qué mutaciones detecta ZODB
def test_mutar_un_dict_plano_anidado_no_se_detecta(ruta_almacen):
    with Almacen(ruta_almacen) as alm:
        with alm.contexto() as ctx:
            ctx.raiz["ingenua"] = RutaIngenua("X1", {"temporada": "verano", "material": ["botas"]})
            ctx.confirmar()
        with alm.contexto() as ctx:
            obj = ctx.raiz["ingenua"]
            obj.ficha["temporada"] = "invierno"        # muta el dict por dentro...
            obj.ficha["material"].append("crampones")  # ...y la lista anidada
            ctx.confirmar()                            # ZODB no sabe que algo cambió
    # OJO: hay que reabrir el almacén desde el FICHERO. Un contexto nuevo del mismo proceso
    # reutiliza la caché del pool de conexiones y seguiría viendo el cambio solo en memoria.
    with Almacen(ruta_almacen) as alm:
        with alm.contexto() as ctx:
            assert ctx.raiz["ingenua"].ficha == {"temporada": "verano", "material": ["botas"]}  # PERDIDO


def test_mutar_un_dict_plano_se_arregla_marcando_el_objeto(ruta_almacen):
    with Almacen(ruta_almacen) as alm:
        with alm.contexto() as ctx:
            ctx.raiz["ingenua"] = RutaIngenua("X1", {"temporada": "verano"})
            ctx.confirmar()
        with alm.contexto() as ctx:
            obj = ctx.raiz["ingenua"]
            obj.ficha["temporada"] = "invierno"
            obj._p_changed = True                      # marcado explícito
            ctx.confirmar()
    with Almacen(ruta_almacen) as alm:                 # lectura desde el fichero
        with alm.contexto() as ctx:
            assert ctx.raiz["ingenua"].ficha["temporada"] == "invierno"


def test_mutar_contenedores_persistentes_si_se_detecta(almacen):
    with almacen.contexto() as ctx:
        ruta = repo.obtener_ruta(ctx.raiz, "R001")
        ruta.ficha["temporada"] = "invierno"           # PersistentMapping
        ruta.ficha["material"].append("crampones")     # PersistentList anidada
        ctx.confirmar()
    almacen.cerrar()
    with Almacen(almacen.ruta) as reabierto:           # lectura desde el fichero
        with reabierto.contexto() as ctx:
            ficha = ficha_python(repo.obtener_ruta(ctx.raiz, "R001"))
            assert ficha["temporada"] == "invierno"
            assert ficha["material"] == ["botas", "bastones", "crampones"]


# ----------------------------------------------------------------- borrado y referencias
def test_borrar_un_a_conserva_c_para_el_otro_a(almacen):
    with almacen.contexto() as ctx:
        repo.borrar_ruta(ctx.raiz, "R002")             # R001 y R002 compartían V01
        ctx.confirmar()
    with almacen.contexto() as ctx:
        assert "R002" not in ctx.raiz["rutas"]
        r1 = repo.obtener_ruta(ctx.raiz, "R001")
        assert r1.valle.id_valle == "V01"              # C sigue existiendo
        assert [r.id_ruta for r in r1.valle.rutas] == ["R001"]
        assert repo.ids_por_dificultad_indice(ctx.raiz, "alta") == ["R005"]


def test_no_se_borra_una_ruta_con_planes(almacen):
    with almacen.contexto() as ctx:
        with pytest.raises(repo.RutaConPlanes):
            repo.borrar_ruta(ctx.raiz, "R001")         # tiene el plan P001
        assert "R001" in ctx.raiz["rutas"]


def test_objeto_sin_referencias_permanece_hasta_empaquetar(almacen):
    with almacen.contexto() as ctx:
        oid = repo.obtener_ruta(ctx.raiz, "R002")._p_oid
        repo.borrar_ruta(ctx.raiz, "R002")
        ctx.confirmar()
    almacen.storage.load(oid)                           # sigue en el fichero: nadie lo borra solo
    almacen.empaquetar()
    with pytest.raises(POSKeyError):
        almacen.storage.load(oid)                       # tras pack() desaparece


# ----------------------------------------------------------------- recursos
def test_contexto_y_almacen_se_cierran_tras_error(ruta_almacen, ensayo):
    alm = Almacen(ruta_almacen)
    try:
        with pytest.raises(repo.RutaNoEncontrada):
            with alm.contexto() as ctx:
                repo.cargar_ensayo(ctx.raiz, ensayo)
                repo.obtener_ruta(ctx.raiz, "R999")
        assert ctx.cerrado
    finally:
        alm.cerrar()
    assert alm.cerrado
