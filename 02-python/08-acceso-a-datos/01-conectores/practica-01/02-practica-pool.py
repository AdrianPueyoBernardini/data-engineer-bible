from psycopg2 import pool

mi_pool = pool.SimpleConnectionPool(
    1,
    5,
    host="localhost",
    user="postgres",
    dbname="postgres",
    password="postgres"
)

conn = mi_pool.getconn()
try:
    with conn.cursor() as cur:
        cur.execute("INSERT INTO zona (nombre) VALUES ('Zona de prueba')")
        
    conn.commit()

    print("Comiteado el insert!")

except Exception:
    conn.rollback()

finally:
    mi_pool.putconn(conn)

    


 