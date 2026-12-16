# Comparación de los dos modelos (una página)

Mismo problema —rutas con ficha variable que comparten valle— resuelto con **PostgreSQL + JSONB**
(objeto-relacional) y con **ZODB** (objetos nativos). Las referencias a pruebas son de `tests/`.

| | Objeto-relacional (PostgreSQL + JSONB) | Objetos nativos (ZODB) |
|---|---|---|
| **Identidad** | Clave primaria de negocio (`id_ruta`, `id_valle`). La fila se identifica por su valor | Dos identidades: la de negocio (`id_ruta`) y el **oid persistente** (`_p_oid`) que asigna el gestor. Dentro de un contexto hay una sola instancia por oid; entre contextos las instancias son distintas pero el oid es el mismo (`test_la_identidad_se_mantiene_entre_contextos_pero_no_la_instancia`) |
| **Consulta** | SQL declarativo: el motor decide el plan. `dificultad = 'alta'`, `ficha @> '{...}'`, `ficha -> 'material' ? 'crampones'` y un `JOIN`. Un índice GIN aceleraría las consultas sobre la ficha a costa de escrituras más lentas y más espacio | No hay lenguaje de consulta. Tres mecanismos reales: **índice manual** (BTree dificultad → ids, O(log n) pero lo mantenemos nosotros en cada escritura), **navegación** (`valle.rutas`) y **recorrido en memoria** (consulta por `material`, O(n): válido con 6 objetos, no con millones) |
| **Relaciones** | Clave foránea declarada: el motor impide valles inexistentes y borrados que dejarían huérfanos (`ForeignKeyViolation`). La relación se reconstruye con un `JOIN` | Referencia directa entre objetos (`ruta.valle`). Navegar es seguir un puntero. **Sin integridad referencial en el motor**: la comprobamos en código (`insertar_ruta`, `borrar_ruta`) |
| **Detección de cambios** | Explícita: cada `UPDATE` es una sentencia. Cambiar una clave de la ficha se hace en el servidor con `jsonb_set`, sin reescribir toda la estructura | Automática pero con letra pequeña: ZODB detecta asignaciones de atributos y cambios en `PersistentMapping`/`PersistentList`/BTrees. **No detecta** mutaciones dentro de un `dict` o `list` normal (`test_mutar_un_dict_plano_anidado_no_se_detecta`); hay que usar contenedores persistentes o marcar `_p_changed = True` |
| **Transacciones** | `commit`/`rollback` de la conexión. El rollback descarta los dos cambios (ficha de A + nuevo B) aunque el fallo sea propio o de una restricción (`CheckViolation`) | `commit`/`abort` del gestor de transacciones del contexto. Tras `abort` los objetos vuelven al último estado confirmado. Cerrar el contexto sin confirmar descarta todo |
| **Borrado** | `DELETE` inmediato; `RESTRICT` protege a C | El objeto sin referencias **permanece en el fichero** hasta `pack()` (`test_objeto_sin_referencias_permanece_hasta_empaquetar`) |
| **Dependencia del gestor** | La estructura (`jsonb`, operadores `@>`, `?`, `jsonb_set`, GIN) es **específica de PostgreSQL**; otro SGBD usa otros tipos y funciones. El resto (tablas, FK, SQL) es portable | Las clases dependen de `persistent` y `ZODB` (herencia de `Persistent`, `PersistentMapping`, BTrees, `transaction`). Cambiar de gestor implica reescribir modelos y repositorio |

## Por qué el apartado 2 no es "una tabla disfrazada" ni "un fichero serializado"

* No hay filas, columnas ni conversión: se guardan instancias de clases Python con referencias entre ellas.
* Un `pickle` de un dict guarda una copia de cada ruta con su propio valle dentro; al cargarlo, dos rutas
  tendrían **dos copias** de C. Aquí las dos rutas apuntan al mismo oid (`test_dos_a_apuntan_a_la_misma_identidad_de_c`).
* ZODB carga los objetos bajo demanda y confirma solo lo que cambió, con transacciones y rollback; un
  fichero serializado se reescribe entero y no sabe revertir.

## Cuándo elegiría cada uno

PostgreSQL + JSONB si hay muchos datos, consultas variadas y otros programas que acceden a la base:
el optimizador y los índices hacen el trabajo. ZODB si el modelo ya es un grafo de objetos de una sola
aplicación y interesa navegarlo sin traducirlo; el precio es mantener índices e integridad a mano.
