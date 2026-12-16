# Tabla de decisiones de modelado (P4)

Dominio reutilizado de P1–P3: **A = ruta** (catálogo), **B = plan** (registro que referencia a A),
**C = valle** (entidad compartida con vida propia: una ruta pertenece a un valle y un valle tiene
muchas rutas). C no es una tercera entidad de negocio nueva: el valle ya existía como atributo de
la ruta y ahora pasa a ser una entidad con identidad propia (su normativa).

| Elemento | Decisión | Motivo |
|---|---|---|
| `ruta.id_ruta` (A) | Columna tipada `text` PK / atributo simple `id_ruta` | Identidad de negocio: código de catálogo (R001…). Se consulta y valida siempre |
| `ruta.nombre`, `distancia_km`, `desnivel_m`, `dificultad` (A) | Columnas tipadas con `CHECK` / atributos simples | Comunes a todas las rutas; se filtran y ordenan siempre; la BD puede garantizarlos |
| `ruta.ficha` (A): material, temporada, requiere_permiso, punto_agua, altitud_max_m, etiquetas, notas | **JSONB** / objeto anidado (`PersistentMapping`) | Varía según la ruta (R004 no tiene datos, R006 tiene piolet y casco) y pertenece a su ruta. Un tipo compuesto no sirve porque las claves cambian; un array solo cubriría `material` |
| `ruta.id_valle` (A → C) | Clave foránea `ON DELETE RESTRICT` / referencia al objeto `Valle` | Varias rutas comparten el mismo valle; el valle puede cambiar sin tocar las rutas |
| `valle.id_valle`, `nombre`, `normativa` (C) | Tabla propia / objeto `Valle` con identidad propia | Vida propia: la normativa cambia una sola vez y todas las rutas la ven |
| `plan.id_plan` (B) | Columna `text` PK / atributo simple | Identidad de negocio del plan (P001…) |
| `plan.id_ruta` (B → A) | Clave foránea `ON DELETE RESTRICT` / referencia al objeto `Ruta` | Un plan apunta a una ruta viva; no se borra una ruta con planes |
| `plan.fecha_inicio`, `fecha_fin`, `estado` (B) | Columnas tipadas con `CHECK` / atributos simples | Se filtran siempre; el estado es un conjunto cerrado |
| `plan.nombre_ruta_al_planificar` (B) | **Copia** (instantánea) | Dato histórico: debe conservar el nombre que tenía la ruta al planificar, aunque la ruta se renombre |

## ¿Por qué C no es una copia dentro de cada A?

Si cada ruta llevara su propia copia de la normativa del valle, cambiar la normativa obligaría a
modificar todas las rutas (y alguna se quedaría con el valor viejo). Con una referencia hay una
sola fuente de verdad: se cambia C una vez y todas las rutas lo ven. Se comprueba en
`test_c_compartida_cambia_sin_tocar_a_sus_referentes` (PostgreSQL) y
`test_cambiar_c_se_ve_desde_todos_sus_referentes` (nativo).

## ¿Qué ocurre al borrar un A que referencia a C?

* **C nunca desaparece**: la dirección de la referencia es A → C, así que borrar una ruta no toca su valle.
  Se comprueba con R002 (comparte V01 con R001): tras borrarla, V01 sigue existiendo para R001.
* En PostgreSQL, borrar un valle que todavía tiene rutas falla (`ON DELETE RESTRICT`).
* En el almacén nativo no hay claves foráneas: `borrar_ruta` se desengancha de todas partes
  (`valle.rutas`, índice por dificultad, raíz) y se niega a borrar una ruta con planes. El objeto
  `Ruta` queda sin referencias y **sigue ocupando el fichero hasta que se ejecuta `pack()`**.

## Contrato de los tres "vacíos" de la ficha

| Estado | PostgreSQL | Objeto nativo | Significado |
|---|---|---|---|
| Sin ficha | `ficha IS NULL` | `ruta.ficha is None` | La ruta nunca ha tenido ficha (R005) |
| Ficha vacía | `ficha = '{}'` | `ficha` sin claves | Ficha existente sin datos (R004) |
| Clave ausente | clave no existe (`NOT ficha ? 'k'`) | `'k' not in ficha` | Atributo no registrado para esa ruta |
| `null` explícito | `ficha -> 'k' = 'null'::jsonb` | `ficha['k'] is None` | Se consultó y no se conoce el valor (solo `punto_agua` y `notas`) |

Trampa documentada: `ficha ->> 'punto_agua' IS NULL` devuelve verdadero en los tres primeros casos a la vez.
