from configparser import ConfigParser
from pathlib import Path
from psycopg2 import pool

config = ConfigParser()
config.read(Path(__file__).with_name("config.ini"))

datos = config["postgres"]

mi_pool = pool.SimpleConnectionPool(
    1,5,
    dbname = datos["dbname"],
    user = datos["user"],
    password =datos["password"]
)

conexion = mi_pool.getconn()

try:
    with conexion.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXIST salas (
                id INTEGER AS PRIMARY KEY,
                nombre VARCHAR(30) NOT NULL
                )
        """)

        cur.execute("INSERT INTO salas (id, nombre) VALUES (%s, %s)",(1, "Sala pepe",))

    conexion.commit()
        
except Exception as e:
    conexion.rollback()
    print(e)


finally:
    mi_pool.putconn()

mi_pool.closeall()
