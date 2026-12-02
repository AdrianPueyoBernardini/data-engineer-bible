from sqlalchemy import create_engine, select, text, String, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, Session

engine = create_engine("postgres+psycopg2://usuario:clave@localhost:5432/midb")

class Base(DeclarativeBase):
    pass

class Zona(Base):
    __tablename__ = "zona"
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(50), unique=True)
    ibones: Mapped[list["Ibones"]] = relationship(back_populates="zona")

class Ibones(Base):
    __tablename__ = "ibones"
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(30), unique=True)
    altitud: Mapped[float] = mapped_column(nullable=False)
    profundidad: Mapped[float]
    zona: Mapped["Zona"] = relationship(back_populates="ibones") 

Base.metadata.create_all(engine)

with Session(engine) as session:
    altos = session.scalars(select(Ibones).where(Ibones.altitud) > 2000).all()

with Session(engine) as session:
    try:
        session.add(Ibones(nombre="ibon test", zona_id = 1, altitud = 200.3))
        session.commit()

    except:
        session.rollback()
        raise


with Session(engine) as session:
    mi_select = session.execute(text("SELECT count(*) FROM ibones WHERE altitud > :alt"), {"alt":2200}).scalar()