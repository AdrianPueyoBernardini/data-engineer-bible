import psycopg2

# PASO 1: Conectar con PostgreSQL introduciendo paramentos
with psycopg2.connect(
    host="localhost",      # Marcamos localhost
    dbname="postgres",     # Nombre de nuestra base de datos (NO TABLA)
    user="postgres",           # Nombre del usuario que conecta a la bbdd
    password="postgres"     # Contraseña de acceso
) as conn:
    # PASO 2 y 3: Con el objeto cursor hacemos un select de la tabla y cerramos la conexión
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM ibon")
        print(cur.fetchone())
        cur.close()

