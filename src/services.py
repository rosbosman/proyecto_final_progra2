
import math
import re
from contextlib import contextmanager
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from src.factories import obtener_creador
from src.models import (
    ESTADO_ACTIVO,
    ESTADO_DEVUELTO,
    Arriendo,
    Categoria,
    Cliente,
    Equipo,
)

_REGEX_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ErrorDeNegocio(Exception):
    """Dato inválido o regla de negocio incumplida. El mensaje se muestra al usuario."""


#  utilidades
@contextmanager
def transaccion(session):
    """Confirma al terminar bien; deshace todo si ocurre cualquier error."""
    try:
        yield
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ErrorDeNegocio(
            "La base de datos rechazó la operación (dato duplicado, valor fuera de rango "
            "o registro vinculado)."
        ) from exc
    except Exception:
        session.rollback()
        raise


def _texto(valor, campo, obligatorio=True):
    texto = "" if valor is None else str(valor).strip()
    if obligatorio and not texto:
        raise ErrorDeNegocio(f"{campo} es obligatorio.")
    return texto


def _entero(valor, campo):
    try:
        return int(str(valor).strip())
    except ValueError:
        raise ErrorDeNegocio(f"{campo} debe ser un número entero.") from None


def _decimal(valor, campo):
    try:
        numero = float(str(valor).strip().replace(",", "."))
    except ValueError:
        raise ErrorDeNegocio(f"{campo} debe ser un número.") from None
    if not math.isfinite(numero):
        raise ErrorDeNegocio(f"{campo} debe ser un número válido.")
    return numero


def _fecha(valor, campo):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor).strip())
    except ValueError:
        raise ErrorDeNegocio(f"{campo} debe tener formato AAAA-MM-DD (ej: 2026-12-01).") from None


def _obtener(session, modelo, id_, descripcion):
    objeto = session.get(modelo, id_)
    if objeto is None:
        raise ErrorDeNegocio(f"No existe {descripcion} con id {id_}.")
    return objeto


# categorías
def _categoria_nombre_en_uso(session, nombre, excluir_id=None):
    consulta = select(Categoria.id).where(func.lower(Categoria.nombre) == nombre.lower())
    if excluir_id is not None:
        consulta = consulta.where(Categoria.id != excluir_id)
    return session.scalar(consulta) is not None


def crear_categoria(session, nombre, descripcion=""):
    nombre = _texto(nombre, "El nombre de la categoría")
    descripcion = _texto(descripcion, "La descripción", obligatorio=False)
    with transaccion(session):
        if _categoria_nombre_en_uso(session, nombre):
            raise ErrorDeNegocio(f"Ya existe una categoría llamada '{nombre}'.")
        categoria = Categoria(nombre=nombre, descripcion=descripcion)
        session.add(categoria)
    return categoria


def actualizar_categoria(session, categoria_id, nombre, descripcion=""):
    nombre = _texto(nombre, "El nombre de la categoría")
    descripcion = _texto(descripcion, "La descripción", obligatorio=False)
    with transaccion(session):
        categoria = _obtener(session, Categoria, categoria_id, "la categoría")
        if _categoria_nombre_en_uso(session, nombre, excluir_id=categoria.id):
            raise ErrorDeNegocio(f"Ya existe otra categoría llamada '{nombre}'.")
        categoria.nombre = nombre
        categoria.descripcion = descripcion
    return categoria


def eliminar_categoria(session, categoria_id):
    with transaccion(session):
        categoria = _obtener(session, Categoria, categoria_id, "la categoría")
        cantidad = session.scalar(
            select(func.count(Equipo.id)).where(Equipo.categoria_id == categoria.id)
        )
        if cantidad:
            raise ErrorDeNegocio(
                f"No se puede eliminar la categoría '{categoria.nombre}': tiene {cantidad} "
                "equipo(s) asociado(s). Elimine o cambie de categoría esos equipos primero."
            )
        session.delete(categoria)


#  equipos
def _validar_datos_equipo(nombre, precio_diario, stock_total):
    nombre = _texto(nombre, "El nombre del equipo")
    precio = _decimal(precio_diario, "El precio diario")
    if precio <= 0:
        raise ErrorDeNegocio("El precio diario debe ser mayor que 0.")
    stock = _entero(stock_total, "El stock total")
    if stock < 0:
        raise ErrorDeNegocio("El stock total no puede ser negativo.")
    return nombre, precio, stock


def crear_equipo(session, tipo, nombre, categoria_id, precio_diario, stock_total):
    """Crea un equipo usando el Factory Method según `tipo` (BALON, ACUATICO...)."""
    nombre, precio, stock = _validar_datos_equipo(nombre, precio_diario, stock_total)
    try:
        creador = obtener_creador(tipo)
    except ValueError as exc:
        raise ErrorDeNegocio(str(exc)) from None
    with transaccion(session):
        _obtener(session, Categoria, categoria_id, "la categoría")
        equipo = creador.crear_equipo(nombre, categoria_id, precio, stock)
        session.add(equipo)
    return equipo


def actualizar_equipo(session, equipo_id, nombre, categoria_id, precio_diario, stock_total):
    """Edita un equipo. El tipo no se cambia. El stock disponible se ajusta con el total
    respetando las unidades que están en arriendo."""
    nombre, precio, nuevo_total = _validar_datos_equipo(nombre, precio_diario, stock_total)
    with transaccion(session):
        equipo = _obtener(session, Equipo, equipo_id, "el equipo")
        _obtener(session, Categoria, categoria_id, "la categoría")
        en_arriendo = equipo.stock_total - equipo.stock_disponible
        if nuevo_total < en_arriendo:
            raise ErrorDeNegocio(
                f"El stock total no puede ser menor que las {en_arriendo} unidad(es) "
                "que están actualmente en arriendo."
            )
        equipo.nombre = nombre
        equipo.categoria_id = categoria_id
        equipo.precio_diario = precio
        equipo.stock_total = nuevo_total
        equipo.stock_disponible = nuevo_total - en_arriendo
    return equipo


def eliminar_equipo(session, equipo_id):
    with transaccion(session):
        equipo = _obtener(session, Equipo, equipo_id, "el equipo")
        cantidad = session.scalar(
            select(func.count(Arriendo.id)).where(Arriendo.equipo_id == equipo.id)
        )
        if cantidad:
            raise ErrorDeNegocio(
                f"No se puede eliminar '{equipo.nombre}': tiene {cantidad} arriendo(s) "
                "registrado(s) (activos o en el historial)."
            )
        session.delete(equipo)


# clientes
def _validar_datos_cliente(nombre, correo, telefono):
    nombre = _texto(nombre, "El nombre del cliente")
    correo = _texto(correo, "El correo").lower()
    if not _REGEX_CORREO.match(correo):
        raise ErrorDeNegocio("El correo no tiene un formato válido (ej: nombre@dominio.cl).")
    telefono = _texto(telefono, "El teléfono", obligatorio=False)
    return nombre, correo, telefono


def _correo_en_uso(session, correo, excluir_id=None):
    consulta = select(Cliente.id).where(func.lower(Cliente.correo) == correo)
    if excluir_id is not None:
        consulta = consulta.where(Cliente.id != excluir_id)
    return session.scalar(consulta) is not None


def crear_cliente(session, nombre, correo, telefono=""):
    nombre, correo, telefono = _validar_datos_cliente(nombre, correo, telefono)
    with transaccion(session):
        if _correo_en_uso(session, correo):
            raise ErrorDeNegocio(f"Ya existe un cliente con el correo '{correo}'.")
        cliente = Cliente(nombre=nombre, correo=correo, telefono=telefono)
        session.add(cliente)
    return cliente


def actualizar_cliente(session, cliente_id, nombre, correo, telefono=""):
    nombre, correo, telefono = _validar_datos_cliente(nombre, correo, telefono)
    with transaccion(session):
        cliente = _obtener(session, Cliente, cliente_id, "el cliente")
        if _correo_en_uso(session, correo, excluir_id=cliente.id):
            raise ErrorDeNegocio(f"Ya existe otro cliente con el correo '{correo}'.")
        cliente.nombre = nombre
        cliente.correo = correo
        cliente.telefono = telefono
    return cliente


def eliminar_cliente(session, cliente_id):
    with transaccion(session):
        cliente = _obtener(session, Cliente, cliente_id, "el cliente")
        cantidad = session.scalar(
            select(func.count(Arriendo.id)).where(Arriendo.cliente_id == cliente.id)
        )
        if cantidad:
            raise ErrorDeNegocio(
                f"No se puede eliminar a '{cliente.nombre}': tiene {cantidad} arriendo(s) "
                "registrado(s) (activos o en el historial)."
            )
        session.delete(cliente)


#  arriendos
def registrar_arriendo(session, equipo_id, cliente_id, fecha_inicio, fecha_fin_prevista, cantidad):
    """Registra un arriendo y descuenta el stock en la MISMA transacción."""
    cantidad = _entero(cantidad, "La cantidad")
    if cantidad <= 0:
        raise ErrorDeNegocio("La cantidad a arrendar debe ser mayor que 0.")
    inicio = _fecha(fecha_inicio, "La fecha de inicio")
    fin = _fecha(fecha_fin_prevista, "La fecha de término prevista")
    if fin < inicio:
        raise ErrorDeNegocio("La fecha de término prevista no puede ser anterior a la de inicio.")

    with transaccion(session):
        equipo = _obtener(session, Equipo, equipo_id, "el equipo")
        cliente = _obtener(session, Cliente, cliente_id, "el cliente")
        if cantidad > equipo.stock_disponible:
            raise ErrorDeNegocio(
                f"Stock insuficiente: se pidieron {cantidad} unidad(es) de '{equipo.nombre}' "
                f"y solo hay {equipo.stock_disponible} disponible(s)."
            )
        equipo.stock_disponible -= cantidad
        arriendo = Arriendo(
            equipo=equipo,
            cliente=cliente,
            fecha_inicio=inicio,
            fecha_fin_prevista=fin,
            cantidad=cantidad,
            estado=ESTADO_ACTIVO,
        )
        session.add(arriendo)
    return arriendo


def registrar_devolucion(session, arriendo_id):
    """Devuelve un arriendo ACTIVO: restituye exactamente las unidades prestadas."""
    with transaccion(session):
        arriendo = _obtener(session, Arriendo, arriendo_id, "el arriendo")
        if arriendo.estado != ESTADO_ACTIVO:
            raise ErrorDeNegocio(
                f"El arriendo #{arriendo.id} ya fue devuelto; no se puede devolver dos veces."
            )
        equipo = arriendo.equipo
        nuevo_stock = equipo.stock_disponible + arriendo.cantidad
        if nuevo_stock > equipo.stock_total:
            raise ErrorDeNegocio(
                "Inconsistencia de stock: la devolución superaría el stock total del equipo."
            )
        equipo.stock_disponible = nuevo_stock
        arriendo.estado = ESTADO_DEVUELTO
        arriendo.fecha_devolucion = date.today()
    return arriendo


#  consultas
def listar_categorias(session):
    return session.scalars(select(Categoria).order_by(Categoria.nombre)).all()


def listar_equipos(session):
    consulta = select(Equipo).options(joinedload(Equipo.categoria)).order_by(Equipo.nombre)
    return session.scalars(consulta).all()


def listar_equipos_disponibles(session):
    consulta = (
        select(Equipo)
        .options(joinedload(Equipo.categoria))
        .where(Equipo.stock_disponible > 0)
        .order_by(Equipo.nombre)
    )
    return session.scalars(consulta).all()


def listar_clientes(session):
    return session.scalars(select(Cliente).order_by(Cliente.nombre)).all()


def listar_arriendos(session, estado=None):
    """estado=None -> historial completo; ESTADO_ACTIVO / ESTADO_DEVUELTO -> filtrado."""
    consulta = (
        select(Arriendo)
        .options(joinedload(Arriendo.equipo), joinedload(Arriendo.cliente))
        .order_by(Arriendo.id.desc())
    )
    if estado is not None:
        consulta = consulta.where(Arriendo.estado == estado)
    return session.scalars(consulta).all()


#  datos para gráficos
def arriendos_por_categoria(session):
    """[(categoría, nº de arriendos)]. Cuenta OPERACIONES (filas), no unidades.
    Incluye categorías con 0 arriendos (outer join)."""
    total = func.count(Arriendo.id)
    consulta = (
        select(Categoria.nombre, total)
        .select_from(Categoria)
        .outerjoin(Equipo, Equipo.categoria_id == Categoria.id)
        .outerjoin(Arriendo, Arriendo.equipo_id == Equipo.id)
        .group_by(Categoria.id, Categoria.nombre)
        .order_by(total.desc(), Categoria.nombre)
    )
    return [(nombre, cantidad) for nombre, cantidad in session.execute(consulta).all()]


def equipos_mas_arrendados(session, limite=5):
    """[(equipo, nº de arriendos)] de mayor a menor. Cuenta OPERACIONES, no unidades."""
    total = func.count(Arriendo.id)
    consulta = (
        select(Equipo.nombre, total)
        .join(Arriendo, Arriendo.equipo_id == Equipo.id)
        .group_by(Equipo.id, Equipo.nombre)
        .order_by(total.desc(), Equipo.nombre)
        .limit(limite)
    )
    return [(nombre, cantidad) for nombre, cantidad in session.execute(consulta).all()]
