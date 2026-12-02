import sqlite3
from pathlib import Path

# Ruta del archivo que almacenará la bbdd
ruta = Path(__file__).with_name("laboratorio.sqlite3")

# PASO 1: abrir la conexión
conexion = sqlite3.connect(ruta)

try:

# PASO 2: creamos la tabla
    conexion.execute("""
        CREATE TABLE IF NOT EXISTS salas_prueba (
            id INTEGER PRIMARY KEY,
            nombre VARCHAR(30) NOT NULL
        )
    """)

# PASO 3: Insertar los datos a la tabla
    conexion.execute("""
        INSERT INTO salas_prueba (id, nombre)
        VALUES (22, 'Salas de clases')
    """)

# PASO 4: Insertar los datos a la tabla
    print("Cambios comiteados")
    conexion.commit()

# PASO EXTRA: Excepción para rollback en caso de error   
except Exception as e:
    conexion.rollback()
    print(e)

finally:
# PASO 5: Cerramos la conexión
    conexion.close()
    print("Primer conexión cerrada")