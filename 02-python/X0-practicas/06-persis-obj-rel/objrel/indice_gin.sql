-- OPCIONAL (apartado 7 del enunciado): índice sobre la estructura JSONB.
-- Ayuda a:  ficha @> '{"requiere_permiso": true}'   y   ficha -> 'material' ? 'crampones'
--   (jsonb_path_ops solo acelera @>; el operador por defecto jsonb_ops acelera también ? y ?|)
-- Coste: cada INSERT/UPDATE que toque ficha también actualiza el índice (escrituras más lentas
-- y más espacio). Con 6 filas el planificador seguirá usando recorrido secuencial.
CREATE INDEX IF NOT EXISTS idx_ruta_ficha_gin ON ruta USING gin (ficha);

-- Medición antes/después (con más datos):
--   EXPLAIN ANALYZE SELECT id_ruta FROM ruta WHERE ficha @> '{"requiere_permiso": true}';
