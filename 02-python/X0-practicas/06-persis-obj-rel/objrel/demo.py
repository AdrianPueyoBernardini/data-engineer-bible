"""Demostración del apartado 1 para la defensa:  python -m objrel.demo

Muestra un A con estructura, una modificación parcial, un rollback y que el dato confirmado sobrevive,
leyendo siempre desde una conexión NUEVA.
"""
import json

from objrel import repositorio as repo
from objrel.db import abrir_conexion, cargar_config
from objrel.preparar import preparar

PLAN = {"id_plan": "P003", "id_ruta": "R001", "fecha_inicio": "2027-08-01", "fecha_fin": "2027-08-02",
        "estado": "planificado", "nombre_ruta_al_planificar": "Ibones de Anayet"}


def ficha_de(cfg, id_ruta):
    with abrir_conexion(cfg) as conn:                     # conexión nueva en cada lectura
        return repo.obtener_ruta(conn, id_ruta)["ficha"]


def n_planes(cfg):
    with abrir_conexion(cfg) as conn:
        return repo.contar(conn, "plan")


def titulo(texto):
    print(f"\n=== {texto}")


def main():
    cfg = cargar_config()
    titulo("0. Preparar laboratorio (base vacía -> esquema + lote)")
    print("PostgreSQL", preparar(cfg))

    titulo("1. A con estructura, leído desde una conexión nueva")
    print(json.dumps(ficha_de(cfg, "R001"), ensure_ascii=False))

    with abrir_conexion(cfg) as conn:
        titulo("2. Tres consultas")
        print("por atributo   (dificultad = alta)  :", repo.ids_por_dificultad(conn, "alta"))
        print("en la estructura (@> permiso true)   :", repo.ids_requieren_permiso(conn))
        print("en la estructura (? 'crampones')     :", repo.ids_con_material(conn, "crampones"))
        print("A con C (valle Ordesa)               :",
              [(f["id_ruta"], f["valle"]) for f in repo.rutas_del_valle(conn, "Ordesa")])

        titulo("3. NULL de SQL vs clave ausente vs null JSON (clave punto_agua)")
        print("ficha NULL (sin ficha)        :", repo.ids_ficha_sql_null(conn))
        print("ficha {} (vacía)              :", repo.ids_ficha_vacia(conn))
        print("clave presente                :", repo.ids_con_clave(conn, "punto_agua"))
        print("clave con null JSON           :", repo.ids_clave_null_json(conn, "punto_agua"))
        print("TRAMPA ->> IS NULL (mezcla 3) :", repo.ids_texto_nulo_ingenuo(conn, "punto_agua"))

    titulo("4. Modificación parcial: solo 'temporada'")
    antes = ficha_de(cfg, "R001")
    with abrir_conexion(cfg) as conn:
        repo.actualizar_campo_ficha(conn, "R001", "temporada", "invierno")
        conn.commit()
    despues = ficha_de(cfg, "R001")
    print("cambió     :", {k: (antes.get(k), v) for k, v in despues.items() if antes.get(k) != v})
    print("intacto    :", all(despues[k] == v for k, v in antes.items() if k != "temporada"))

    titulo("5. Rollback: cambio válido en A + nuevo B, con fallo antes de confirmar")
    try:
        repo.cambio_atomico(cfg, "R001", "temporada", "primavera", PLAN, fallar=True)
    except repo.FalloSimulado as e:
        print("fallo capturado:", e)
    print("temporada sigue siendo :", ficha_de(cfg, "R001")["temporada"], "(el dato confirmado sobrevive)")
    print("planes                 :", n_planes(cfg), "(P003 no existe)")

    titulo("6. Misma transacción sin fallo: entran los dos cambios")
    repo.cambio_atomico(cfg, "R001", "temporada", "primavera", PLAN)
    print("temporada :", ficha_de(cfg, "R001")["temporada"], "| planes:", n_planes(cfg))


if __name__ == "__main__":
    main()
