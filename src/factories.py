"""Patrón Factory Method para crear los distintos tipos de equipamiento.

Problema: el sistema maneja varios tipos de equipo (balón, acuático, montaña, contacto...).
Si el resto del código hiciera `if tipo == "BALON": EquipoBalon(...)` en todas partes,
cada tipo nuevo obligaría a modificar muchos archivos.

Solución (Factory Method):
  * `EquipoCreator` (Creator) define el método de plantilla `crear_equipo()`, que arma el
    objeto con las reglas comunes (por ejemplo: stock_disponible = stock_total al crear).
  * Cada creador concreto sobrescribe `factory_method()` y decide QUÉ clase concreta de
    Equipo se instancia (el Product).
  * Los productos son las subclases ORM de `Equipo` (herencia de tabla única), por lo que
    el objeto creado ya es persistible con SQLAlchemy: basta `session.add(equipo)`.

Para agregar un tipo nuevo: una subclase de Equipo en models.py + un creador aquí +
una línea en CREADORES. Nada más cambia (principio abierto/cerrado).
"""
from abc import ABC, abstractmethod

from src.models import (
    Equipo,
    EquipoAcuatico,
    EquipoBalon,
    EquipoContacto,
    EquipoMontana,
)


class EquipoCreator(ABC):
    """Creator: declara el factory method y la lógica común de creación."""

    @abstractmethod
    def factory_method(self) -> type[Equipo]:
        """Devuelve la clase concreta de equipo que este creador fabrica."""

    def crear_equipo(self, nombre, categoria_id, precio_diario, stock_total) -> Equipo:
        clase_equipo = self.factory_method()
        return clase_equipo(
            nombre=nombre,
            categoria_id=categoria_id,
            precio_diario=precio_diario,
            stock_total=stock_total,
            stock_disponible=stock_total,  # al crearlo, todo el stock está disponible
        )


class EquipoGenericoCreator(EquipoCreator):
    def factory_method(self):
        return Equipo


class EquipoBalonCreator(EquipoCreator):
    def factory_method(self):
        return EquipoBalon


class EquipoAcuaticoCreator(EquipoCreator):
    def factory_method(self):
        return EquipoAcuatico


class EquipoMontanaCreator(EquipoCreator):
    def factory_method(self):
        return EquipoMontana


class EquipoContactoCreator(EquipoCreator):
    def factory_method(self):
        return EquipoContacto


# Registro clave de tipo -> creador. Es lo único que la interfaz y los servicios consultan.
CREADORES: dict[str, EquipoCreator] = {
    "GENERICO": EquipoGenericoCreator(),
    "BALON": EquipoBalonCreator(),
    "ACUATICO": EquipoAcuaticoCreator(),
    "MONTANA": EquipoMontanaCreator(),
    "CONTACTO": EquipoContactoCreator(),
}


def obtener_creador(tipo: str) -> EquipoCreator:
    try:
        return CREADORES[tipo]
    except KeyError:
        raise ValueError(f"Tipo de equipo desconocido: {tipo!r}") from None


def tipos_disponibles() -> list[tuple[str, str]]:
    """Lista (clave, etiqueta legible) para mostrar en la interfaz."""
    return [(clave, creador.factory_method().ETIQUETA) for clave, creador in CREADORES.items()]
