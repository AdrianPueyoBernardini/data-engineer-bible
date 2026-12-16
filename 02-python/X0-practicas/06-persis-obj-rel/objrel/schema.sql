-- Apartado 1 (objeto-relacional). Se ejecuta dentro del esquema de laboratorio
-- (search_path ya apunta a él; lo fija preparar.py).

-- C: entidad compartida con vida propia. Varias rutas la referencian.
CREATE TABLE valle (
    id_valle  text PRIMARY KEY,           -- código del valle (V01, V02...)
    nombre    text NOT NULL UNIQUE,
    normativa text NOT NULL               -- puede cambiar sin tocar las rutas
);

-- A: catálogo. Columnas tipadas para lo común + JSONB para la ficha variable.
CREATE TABLE ruta (
    id_ruta      text PRIMARY KEY,        -- código de catálogo (R001, R002...)
    nombre       text NOT NULL,
    distancia_km numeric(5,1) NOT NULL CHECK (distancia_km > 0),
    desnivel_m   integer NOT NULL CHECK (desnivel_m >= 0),
    dificultad   text NOT NULL CHECK (dificultad IN ('baja','media','alta','muy_alta')),
    id_valle     text NOT NULL REFERENCES valle (id_valle) ON DELETE RESTRICT,
    ficha        jsonb,                   -- NULL = sin ficha; {} = ficha vacía
    CONSTRAINT ficha_es_objeto CHECK (ficha IS NULL OR jsonb_typeof(ficha) = 'object')
);

-- B: registros que referencian a A. Guardan una COPIA (instantánea) del nombre.
CREATE TABLE plan (
    id_plan      text PRIMARY KEY,        -- código del plan (P001...)
    id_ruta      text NOT NULL REFERENCES ruta (id_ruta) ON DELETE RESTRICT,
    fecha_inicio date NOT NULL,
    fecha_fin    date NOT NULL,
    estado       text NOT NULL CHECK (estado IN ('planificado','en_curso','completado','cancelado')),
    nombre_ruta_al_planificar text NOT NULL,   -- dato histórico: copia, no referencia
    CONSTRAINT fechas_coherentes CHECK (fecha_fin >= fecha_inicio)
);

CREATE INDEX idx_ruta_valle ON ruta (id_valle);
CREATE INDEX idx_plan_ruta  ON plan (id_ruta);
