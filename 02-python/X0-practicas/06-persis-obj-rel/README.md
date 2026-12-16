# P4 · Persistencia de objetos: objeto-relacional y objetos nativos (UD4 · RA4)

Mismo dominio que P1–P3 (rutas de senderismo del Pirineo aragonés):

| Papel | Entidad | Identificador (qué representa) |
|---|---|---|
| A | `ruta` (catálogo) con **ficha técnica variable** | `id_ruta`: código de catálogo (R001…R006) |
| B | `plan` (registro que referencia a A) | `id_plan`: código del plan de viaje (P001…) |
| C | `valle` (entidad compartida con vida propia) | `id_valle`: código del valle (V01 Tena, V02 Ordesa, V03 Benasque) |

Los códigos y valores de `datos/ensayo.json` son **ficticios/ilustrativos** (puedes sustituirlos por filas de tu `rutas.csv`).

* **Apartado 1 — objeto-relacional:** PostgreSQL con la ficha en una columna **JSONB**, clave foránea A → C, tres consultas, modificación parcial y transacción con rollback.
* **Apartado 2 — objetos nativos:** **ZODB** (FileStorage): objetos Python persistentes con referencia compartida, índice manual, `commit`/`abort` y borrado.

Decisiones de modelado: [`docs/decisiones.md`](docs/decisiones.md) · Comparación de una página: [`docs/comparacion.md`](docs/comparacion.md)

## Versiones usadas

| Componente | Versión probada |
|---|---|
| Python | 3.12 o superior (probado en 3.13) |
| PostgreSQL | 16 (válido 14+; en tu aula, el contenedor/instalación que uses) |
| psycopg (conector) | 3.3 (`psycopg[binary]`) |
| ZODB | 6.5 (con `persistent` 6.9, `BTrees` 6.5, `transaction` 5.1) |

## Preparar el entorno

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
```

PostgreSQL de laboratorio (si no usas ya un contenedor). El puerto 5434 evita chocar con el 5432 de una
instalación local y con otros contenedores de prácticas anteriores:

```bash
docker run --name pg-p4 -e POSTGRES_PASSWORD=tu_contraseña -p 5434:5432 -d postgres:16
```

Conexión **por configuración**: copia `config.ini.example` a `config.ini` y pon tu contraseña y puerto
(`config.ini` está en `.gitignore`). También sirven las variables `P4_PG_HOST`, `P4_PG_PORT`,
`P4_PG_DBNAME`, `P4_PG_USER`, `P4_PG_PASSWORD`, `P4_PG_SCHEMA`.

## Comandos

```bash
python -m objrel.preparar     # apartado 1: crea la base si falta, esquema de laboratorio y carga el lote (repetible)
python -m objrel.demo         # demostración del apartado 1
python -m nativo.demo         # demostración del apartado 2 (almacén temporal, no necesita servidor)
pytest                        # 52 pruebas de aceptación de los dos apartados
```

Si PostgreSQL no está accesible, las pruebas del apartado 1 se **omiten** con un aviso y las del apartado 2 se ejecutan igualmente.

## Datos de partida y lote

`datos/ensayo.json` es el **lote** que carga `preparar` (apartado 1) y `nativo.repositorio.cargar_ensayo` (apartado 2). Al inicio las dos bases están **vacías**; el lote aporta:

* 3 valles (C): V01 Tena, V02 Ordesa, V03 Benasque.
* 6 rutas (A): R001, R002 (V01) · R003, R004, R005 (V02) · R006 (V03). Cubren los casos de la ficha: R001/R003/R006 con datos, R002 con `punto_agua: null`, R004 con ficha `{}` vacía y R005 sin ficha (`NULL`).
* 2 planes (B): P001 → R001 y P002 → R003.

`datos/esperados.json` contiene los resultados esperados por identidad externa (ids de negocio); las pruebas comparan contra él.

## Pruebas de aceptación → dónde se comprueban

| Prueba del enunciado | Resultado verificable | Test |
|---|---|---|
| Preparar apartado 1 sobre base vacía | Esquema utilizable y repetible | `test_preparar_sobre_base_vacia_es_repetible` |
| Guardar A con estructura | Recuperada en otra conexión | `test_guardar_a_con_estructura_se_recupera_en_otra_conexion` |
| Consulta dentro de la estructura | Solo los A esperados | `test_consulta_dentro_de_la_estructura` |
| Modificación parcial | Campo nuevo; resto intacto | `test_modificacion_parcial_conserva_el_resto` |
| Nulo, ausente y vacío | Según contrato | `test_estados_nulo_ausente_y_vacio`, `test_quitar_clave_es_distinto_de_poner_null` |
| Fallo antes de confirmar (ap. 1) | Ninguno de los dos cambios | `test_fallo_antes_de_confirmar_no_deja_ninguno_de_los_dos_cambios` |
| Guardar objetos nativos | Recuperables en contexto nuevo | `test_objetos_recuperables_en_un_contexto_nuevo` |
| Referencia compartida | Dos A → misma identidad de C | `test_dos_a_apuntan_a_la_misma_identidad_de_c` |
| Consulta de objetos | Resultado y mecanismo indicado | `test_consulta_por_atributo_con_indice_y_con_recorrido`, `test_consulta_que_navega_la_relacion` |
| Revertir (ap. 2) | Tras releer, el valor confirmado | `test_modificar_confirmar_y_revertir` |
| Borrar un A | C conservado para el otro A | `test_borrar_un_a_conserva_c_para_el_otro_a` |
| Recursos | Conexión y almacén cerrados tras éxito y fallo | `test_la_conexion_se_cierra_tras_exito_y_tras_fallo`, `test_contexto_y_almacen_se_cierran_tras_error` |

## Criterios de RA4 → evidencia

| Crit. | Evidencia |
|---|---|
| a | `docs/decisiones.md` y `docs/comparacion.md` |
| b | `objrel/db.py` + `cambio_atomico` (abre/cierra conexión); `nativo/almacen.py` (abre/cierra almacén y contexto) |
| c | Columnas tipadas (`objrel/schema.sql`) y atributos simples (`nativo/modelos.py`) |
| d | Columna `ficha jsonb` + FK a `valle`; `PersistentMapping` + referencia `ruta.valle` |
| e | `objrel/repositorio.py` (3 consultas) · `nativo/repositorio.py` (índice, navegación, recorrido) |
| f | `actualizar_campo_ficha` (`jsonb_set`) en ambos apartados y sus tests de relectura |
| g | `cambio_atomico` + `test_objrel.py` · `ctx.revertir()` + `test_nativo.py` |
| h | `tests/` (52 pruebas) y este README |

## Quién posee cada recurso

* **PostgreSQL:** `abrir_conexion()` devuelve una conexión nueva y **quien la pide la cierra** (`with` o `try/finally`). Las funciones de `repositorio.py` reciben la conexión y no la abren ni la cierran. `cambio_atomico` abre la suya y la cierra en `finally`, tanto si confirma como si falla.
* **ZODB:** `Almacen` es dueño del fichero (`FileStorage`) y de la `DB`; cada `Contexto` es dueño de una conexión ZODB con su propio gestor de transacciones. Al cerrar un contexto se **descarta lo no confirmado**: no hay commits implícitos.

## Estructura

```
common/      validación de la ficha y carga de datos (compartido por los dos apartados)
objrel/      apartado 1: db.py, schema.sql, preparar.py, repositorio.py, demo.py, indice_gin.sql (opcional)
nativo/      apartado 2: modelos.py, almacen.py, repositorio.py, demo.py
datos/       ensayo.json (lote) y esperados.json (resultados esperados)
docs/        decisiones.md y comparacion.md
tests/       pruebas de aceptación (pytest)
```

## Guion de la demostración (≈5 min)

1. `python -m objrel.demo`: A con ficha → tres consultas → NULL/ausente/null JSON → modificación parcial → rollback → el dato confirmado sobrevive.
2. `python -m nativo.demo`: mismo oid de C desde dos A → consultas y mecanismo → revertir → borrar un A y conservar C → `pack()`.
3. `pytest`: 52 pruebas en verde.
4. Explicar por qué el apartado 2 no es una tabla disfrazada ni un fichero serializado (`docs/comparacion.md`).

## Opcional hecho

* Índice GIN sobre la ficha: `objrel/indice_gin.sql` (con el coste en escrituras explicado). La medición antes/después queda por hacer con más datos.
