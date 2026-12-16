"""Demostración del apartado 2 para la defensa:  python -m nativo.demo

Usa un almacén temporal de laboratorio (se borra al terminar). Cada comprobación se hace tras
CERRAR el contexto y abrir otro nuevo (y, donde importa, reabriendo el fichero).
"""
import json
import shutil
import tempfile
from pathlib import Path

from common.datos import cargar_ensayo
from nativo import repositorio as repo
from nativo.almacen import Almacen
from nativo.repositorio import ficha_python


def titulo(texto):
    print(f"\n=== {texto}")


def main():
    carpeta = Path(tempfile.mkdtemp(prefix="p4_lab_nativo_"))
    ruta_fs = carpeta / "almacen.fs"
    try:
        titulo("0. Abrir almacén (ZODB FileStorage temporal) y guardar el lote")
        with Almacen(ruta_fs) as alm:
            with alm.contexto() as ctx:
                repo.cargar_ensayo(ctx.raiz, cargar_ensayo())
                ctx.confirmar()
            print("fichero:", ruta_fs.name, "| cerrado el contexto, abro otro nuevo")

            titulo("1. Referencia compartida: dos A -> la MISMA identidad de C")
            with alm.contexto() as ctx:
                r1, r2 = (repo.obtener_ruta(ctx.raiz, i) for i in ("R001", "R002"))
                print(f"R001.valle={r1.valle.id_valle} oid={r1.valle._p_oid!r}")
                print(f"R002.valle={r2.valle.id_valle} oid={r2.valle._p_oid!r}")
                print("mismo oid persistente:", r1.valle._p_oid == r2.valle._p_oid)

            titulo("2. Consultas y su mecanismo real")
            with alm.contexto() as ctx:
                raiz = ctx.raiz
                print("por atributo, ÍNDICE manual (BTree) :", repo.ids_por_dificultad_indice(raiz, "alta"))
                print("por atributo, RECORRIDO en memoria  :", repo.ids_por_dificultad_recorrido(raiz, "alta"))
                print("navegando la relación (valle.rutas) :", repo.ids_de_valle(raiz, "V02"))
                print("dentro de la ficha, RECORRIDO       :", repo.ids_con_material(raiz, "crampones"))

            titulo("3. Modificar, confirmar, otra modificación, revertir")
            ctx = alm.contexto()
            ctx.iniciar()
            repo.renombrar_ruta(ctx.raiz, "R001", "Actualizado")
            ctx.confirmar()
            ctx.iniciar()
            repo.renombrar_ruta(ctx.raiz, "R001", "Cambio que debe desaparecer")
            repo.actualizar_campo_ficha(ctx.raiz, "R001", "temporada", "invierno")
            ctx.revertir()
            ctx.cerrar()
            with alm.contexto() as nuevo:
                ruta = repo.obtener_ruta(nuevo.raiz, "R001")
                print("nombre tras revertir :", ruta.nombre)
                print("ficha tras revertir  :", json.dumps(ficha_python(ruta), ensure_ascii=False))

            titulo("4. Borrar un A: C se conserva para el otro A")
            with alm.contexto() as ctx:
                oid_borrada = repo.obtener_ruta(ctx.raiz, "R002")._p_oid
                repo.borrar_ruta(ctx.raiz, "R002")
                ctx.confirmar()
            with alm.contexto() as ctx:
                valle = repo.obtener_ruta(ctx.raiz, "R001").valle
                print("V01 sigue existiendo:", valle.nombre, "| rutas:", [r.id_ruta for r in valle.rutas])
            alm.storage.load(oid_borrada)
            print("R002 sin referencias sigue en el fichero hasta hacer pack()")
            alm.empaquetar()
            try:
                alm.storage.load(oid_borrada)
            except Exception as e:
                print("tras pack():", type(e).__name__)
        print("\nAlmacén cerrado:", alm.cerrado)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)


if __name__ == "__main__":
    main()
