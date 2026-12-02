from sqlalchemy import create_engine, select, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, text

# 0) ENGINE: la conexión a la base de datos (cambia usuario, clave, puerto y nombre por los tuyos)
engine = create_engine("postgresql+psycopg2://usuario:clave@localhost:5432/midb")

# 1) MAPEO: una clase de Python = una tabla
class Base(DeclarativeBase):                  # clase "madre" de todas las entidades
    pass

class Ibon(Base):
    __tablename__ = "ibon"                                    # nombre de la tabla en la BD
    id: Mapped[int] = mapped_column(primary_key=True)         # clave primaria
    nombre: Mapped[str] = mapped_column(String(100))          # texto de hasta 100 caracteres
    zona_id: Mapped[int]                                      # número entero obligatorio
    altitud_m: Mapped[int]

# 2) CONSULTA: ibones por encima de 2200 m
with Session(engine) as session:                              # la sesión se cierra sola al salir del with
    altos = session.scalars(
        select(Ibon).where(Ibon.altitud_m > 2200)             # SELECT * FROM ibon WHERE altitud_m > 2200
    ).all()                                                   # .all() → lista de objetos Ibon
    for i in altos:
        print(i.nombre, i.altitud_m)                          # salen 6

# 3) TRANSACCIÓN: guardar un ibón (commit si va bien, rollback si falla)
with Session(engine) as session:
    try:
        session.add(Ibon(nombre="Ibón de prueba", zona_id=1, altitud_m=2000))   # lo añado a la sesión
        session.commit()                                      # confirma: ahora sí se guarda en la BD
    except Exception:
        session.rollback()                                    # algo falló: se deshace todo
        raise                                                 # y se avisa del error

# 5) BUSCAR POR CLAVE PRIMARIA, MODIFICAR Y BORRAR
with Session(engine) as session:
    ibon = session.get(Ibon, 1)                               # SELECT … WHERE id = 1  (None si no existe)
    if ibon:
        ibon.altitud_m = 2210                                 # cambio el atributo: la sesión lo detecta
        session.commit()                                      # UPDATE ibon SET altitud_m = 2210 WHERE id = 1

        session.delete(ibon)                                  # lo marco para borrar
        session.commit()                                      # DELETE FROM ibon WHERE id = 1

with Session(engine) as session:
    total = session.execute(
        text("SELECT count(*) FROM ibon WHERE altitud_m > :alt"),   # marcador con nombre
        {"alt": 2200}                                         # valores en un diccionario
    ).scalar()                                                # .scalar() → un único valor
    print(total)