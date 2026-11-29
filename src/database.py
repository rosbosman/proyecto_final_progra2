#Configuración de la base de datos: Engine SQLite, sesión y clase Base del ORM.
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

# La base vive en <proyecto>/data/arriendo_deportivo.db y se crea sola si no existe.
RUTA_BD = Path(__file__).resolve().parent.parent / "data" / "arriendo_deportivo.db"


class Base(DeclarativeBase):
    """Clase base de todos los modelos ORM."""


def _activar_foreign_keys(conexion_dbapi, _registro):
    # SQLite NO verifica las llaves foráneas por defecto: hay que pedirlo en cada conexión.
    cursor = conexion_dbapi.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def crear_motor(url=None):
    """Crea el Engine. Sin argumentos usa el archivo SQLite persistente del proyecto.

    Para pruebas se puede pasar "sqlite:///:memory:" o la ruta de un archivo temporal.
    """
    if url is None:
        RUTA_BD.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{RUTA_BD}"
    motor = create_engine(url)
    event.listen(motor, "connect", _activar_foreign_keys)
    return motor


def crear_sesion(motor):
    """Devuelve una Session ligada al motor."""
    return Session(motor)


def init_db(motor):
    """Crea las tablas si todavía no existen (los datos existentes se conservan)."""
    from src import models  # noqa: F401  (importar registra los modelos en Base.metadata)

    Base.metadata.create_all(motor)
