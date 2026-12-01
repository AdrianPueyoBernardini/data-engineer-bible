#Mismo ejemplo anterior pero con la pool
from psycopg2 import pool

# 1. Creamos la pool con sus datos
mi_pool = pool.SimpleConnectionPool(1,
                                    5,
                                    host="localhost",
                                    user="postgres",
                                    dbname="postgres",
                                    password="postgres")

# 2. Abrimos la conexion
conn = mi_pool.getconn() #Cogemos conexión del pool
with conn.cursor() as cur:
    cur.execute("SELECT * FROM ibon")
    print(cur.fetchone())
# 3. Cerramos la conexion
mi_pool.putconn(conn) #La devolvemos conexión del pool