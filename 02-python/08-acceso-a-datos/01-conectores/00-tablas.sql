-- a)
CREATE TABLE zona (
    id      SERIAL PRIMARY KEY,
    nombre  VARCHAR(100) NOT NULL
);

CREATE TABLE ibon (
    id             SERIAL PRIMARY KEY,
    nombre         VARCHAR(100) NOT NULL,
    zona_id        INTEGER NOT NULL REFERENCES zona(id),
    altitud_m      INTEGER NOT NULL CHECK (altitud_m > 0),
    superficie_ha  NUMERIC(6,2),
    profundidad_m  NUMERIC(5,2)
);

CREATE INDEX idx_ibon_zona ON ibon(zona_id);

-- b)
SELECT i.nombre, z.nombre AS zona
FROM ibon i
JOIN zona z ON z.id = i.zona_id
WHERE i.altitud_m > 2000
ORDER BY i.altitud_m DESC;
-- Resultado esperado (8 filas): Marboré, Munia, Billamuerta, Azul,
-- Anayet, Bachimaña, Respomuso, Sabocos.

-- c)
SELECT z.nombre,
       COUNT(*)                 AS num_ibones,
       AVG(i.superficie_ha)     AS superficie_media
FROM zona z
JOIN ibon i ON i.zona_id = z.id
GROUP BY z.nombre
HAVING COUNT(*) >= 2;
-- Resultado esperado: Zona 1 → 6 ibones, 6.40 · Zona 2 → 3, 5.35 · Zona 3 → 3, 3.93
INSERT INTO zona (id, nombre) VALUES
(1,'Zona 1'),(2,'Zona 2'),(3,'Zona 3'),(5,'Zona 5'),(6,'Zona 6');

INSERT INTO ibon (id, nombre, zona_id, altitud_m, superficie_ha, profundidad_m) VALUES
(1,'Ibón de Piedrafita',1,1635,12.50,12.00),
(2,'Ibón de Bachimaña',1,2237,6.80,30.00),
(3,'Ibón de Respomuso',1,2140,9.40,30.00),
(4,'Ibón Azul (Lagos del Infierno)',1,2380,1.20,8.00),
(5,'Ibón d''Anayet',1,2245,2.10,NULL),
(6,'Ibón de Sabocos',1,2087,NULL,NULL),
(7,'Ibón de los Baños de Panticosa',5,1630,NULL,3.50),
(8,'Ibón de Estanés',2,1754,8.90,15.50),
(9,'Ibón de Ip',2,1910,1.80,7.20),
(10,'Ibón de Acherito',2,1798,NULL,NULL),
(11,'Ibón de Marboré',3,2612,5.30,20.00),
(12,'Ibones de la Munia',3,2500,3.00,10.00),
(13,'Ibón de Plan (Basa de la Mora)',3,1700,3.50,14.00),
(14,'Ibón de Billamuerta',6,2417,NULL,NULL);

-- Trampa clásica: al insertar ids a mano, la secuencia SERIAL no avanza.
-- Sin esto, el siguiente INSERT sin id da "duplicate key".
SELECT setval(pg_get_serial_sequence('zona','id'), (SELECT MAX(id) FROM zona));
SELECT setval(pg_get_serial_sequence('ibon','id'), (SELECT MAX(id) FROM ibon));