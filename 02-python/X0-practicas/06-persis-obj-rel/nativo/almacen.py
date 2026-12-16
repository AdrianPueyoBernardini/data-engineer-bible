"""Apertura y cierre del almacén ZODB (FileStorage) y de los contextos de trabajo.

Propiedad de los recursos:
  * Almacen es dueño del fichero (FileStorage) y de la DB. Se cierra con `with` o cerrar().
  * Contexto es dueño de UNA conexión ZODB con su propio gestor de transacciones. Se cierra con
    `with` o cerrar(); al cerrar descarta (abort) lo que no se haya confirmado.
Ningún commit es implícito: se confirma siempre de forma explícita con ctx.confirmar().
"""
from pathlib import Path

import transaction
from ZODB import DB
from ZODB.FileStorage import FileStorage


class Contexto:
    """Una conexión ZODB + su gestor de transacciones. Equivale a una "sesión" aislada."""

    def __init__(self, db):
        self._tm = transaction.TransactionManager()
        self._conn = db.open(self._tm)
        self._cerrado = False

    @property
    def raiz(self):
        return self._conn.root()

    def iniciar(self):
        self._tm.begin()

    def confirmar(self):
        self._tm.commit()

    def revertir(self):
        self._tm.abort()

    def cerrar(self):
        if not self._cerrado:
            self._tm.abort()          # nada sin confirmar sobrevive al cierre
            self._conn.close()
            self._cerrado = True

    @property
    def cerrado(self):
        return self._cerrado

    def __enter__(self):
        self.iniciar()
        return self

    def __exit__(self, *exc):
        self.cerrar()


class Almacen:
    """El almacén de objetos: un fichero .fs (temporal en laboratorio, nunca compartido)."""

    def __init__(self, ruta_fichero):
        self.ruta = Path(ruta_fichero)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.storage = FileStorage(str(self.ruta))
        self.db = DB(self.storage)
        self._cerrado = False

    def contexto(self):
        return Contexto(self.db)

    def empaquetar(self):
        """pack: elimina del fichero los objetos que ya no son alcanzables desde la raíz."""
        self.db.pack()

    def cerrar(self):
        if not self._cerrado:
            self.db.close()           # cierra también el FileStorage
            self._cerrado = True

    @property
    def cerrado(self):
        return self._cerrado

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cerrar()
