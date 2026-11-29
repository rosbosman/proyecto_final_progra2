"""Pestaña de Arriendos: registrar, devolver y consultar (activos, historial, disponibles)."""
import tkinter as tk
from datetime import date, timedelta
from tkinter import ttk

from src import services
from src.models import ESTADO_ACTIVO
from src.ui.utils import (
    confirmar,
    crear_tabla,
    formato_pesos,
    intentar,
    mostrar_info,
    vaciar_tabla,
)


class TabArriendos(ttk.Frame):
    def __init__(self, padre, session):
        super().__init__(padre, padding=10)
        self.session = session
        self._equipos = {}   # texto del combo -> id del equipo
        self._clientes = {}  # texto del combo -> id del cliente

        self.var_equipo = tk.StringVar()
        self.var_cliente = tk.StringVar()
        self.var_cantidad = tk.StringVar(value="1")
        self.var_inicio = tk.StringVar()
        self.var_fin = tk.StringVar()

        formulario = ttk.LabelFrame(self, text="Nuevo arriendo", padding=10)
        formulario.pack(fill="x")
        formulario.columnconfigure(1, weight=1)
        formulario.columnconfigure(3, weight=1)

        ttk.Label(formulario, text="Equipo:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.combo_equipo = ttk.Combobox(formulario, textvariable=self.var_equipo, state="readonly")
        self.combo_equipo.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Label(formulario, text="Cliente:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.combo_cliente = ttk.Combobox(formulario, textvariable=self.var_cliente, state="readonly")
        self.combo_cliente.grid(row=0, column=3, sticky="ew", padx=4, pady=4)

        ttk.Label(formulario, text="Cantidad:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(formulario, textvariable=self.var_cantidad, width=8).grid(row=1, column=1, sticky="w", padx=4, pady=4)
        ttk.Label(formulario, text="Inicio (AAAA-MM-DD):").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(formulario, textvariable=self.var_inicio, width=14).grid(row=2, column=1, sticky="w", padx=4, pady=4)
        ttk.Label(formulario, text="Término previsto (AAAA-MM-DD):").grid(row=2, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(formulario, textvariable=self.var_fin, width=14).grid(row=2, column=3, sticky="w", padx=4, pady=4)

        ttk.Button(self, text="Registrar arriendo", command=self.registrar).pack(anchor="w", pady=8)

        # Sub-pestañas de consulta
        self.sub = ttk.Notebook(self)
        self.sub.pack(fill="both", expand=True)

        cols_arriendo = [
            ("id", "ID", 45), ("equipo", "Equipo", 190), ("cliente", "Cliente", 150),
            ("cantidad", "Cant.", 50), ("inicio", "Inicio", 90), ("fin", "Fin previsto", 95),
            ("estado", "Estado", 85), ("devuelto", "Devuelto el", 95),
        ]

        # Arriendos activos (con botón de devolución)
        activos = ttk.Frame(self.sub, padding=6)
        self.sub.add(activos, text="Arriendos activos")
        marco, self.tree_activos = crear_tabla(activos, cols_arriendo, alto=8)
        marco.pack(fill="both", expand=True)
        ttk.Button(activos, text="Registrar devolución del arriendo seleccionado",
                   command=self.devolver).pack(anchor="w", pady=(6, 0))

        # Historial completo
        historial = ttk.Frame(self.sub, padding=6)
        self.sub.add(historial, text="Historial de arriendos")
        marco, self.tree_historial = crear_tabla(historial, cols_arriendo, alto=8)
        marco.pack(fill="both", expand=True)

        # Equipos disponibles
        disponibles = ttk.Frame(self.sub, padding=6)
        self.sub.add(disponibles, text="Equipos disponibles")
        marco, self.tree_disponibles = crear_tabla(disponibles, [
            ("id", "ID", 45), ("nombre", "Nombre", 230), ("categoria", "Categoría", 170),
            ("precio", "Precio/día", 100), ("disponible", "Disponible", 90), ("total", "Stock total", 90),
        ], alto=8)
        marco.pack(fill="both", expand=True)

    # ---------------------------------------------------------------- acciones
    def registrar(self):
        if not self.var_equipo.get() or not self.var_cliente.get():
            mostrar_info("Elija un equipo y un cliente. (Si no hay opciones, créelos en sus pestañas.)")
            return
        ok, arriendo = intentar(
            services.registrar_arriendo, self.session,
            self._equipos[self.var_equipo.get()], self._clientes[self.var_cliente.get()],
            self.var_inicio.get(), self.var_fin.get(), self.var_cantidad.get(),
        )
        if ok:
            mostrar_info(f"Arriendo #{arriendo.id} registrado. "
                         f"Stock disponible de '{arriendo.equipo.nombre}': {arriendo.equipo.stock_disponible}.")
            self.var_cantidad.set("1")
            self.refrescar()

    def devolver(self):
        seleccion = self.tree_activos.selection()
        if not seleccion:
            mostrar_info("Primero seleccione un arriendo activo de la tabla.")
            return
        id_arriendo = int(self.tree_activos.item(seleccion[0], "values")[0])
        if not confirmar(f"¿Registrar la devolución completa del arriendo #{id_arriendo}?"):
            return
        ok, arriendo = intentar(services.registrar_devolucion, self.session, id_arriendo)
        if ok:
            mostrar_info(f"Arriendo #{arriendo.id} devuelto. "
                         f"Stock disponible de '{arriendo.equipo.nombre}': {arriendo.equipo.stock_disponible}.")
            self.refrescar()

    # ---------------------------------------------------------------- datos
    @staticmethod
    def _fila(arriendo):
        return (
            arriendo.id, arriendo.equipo.nombre, arriendo.cliente.nombre, arriendo.cantidad,
            arriendo.fecha_inicio.isoformat(), arriendo.fecha_fin_prevista.isoformat(), arriendo.estado,
            arriendo.fecha_devolucion.isoformat() if arriendo.fecha_devolucion else "",
        )

    def refrescar(self):
        # Fechas por defecto: hoy y mañana (solo si el usuario no escribió otra cosa).
        if not self.var_inicio.get():
            self.var_inicio.set(date.today().isoformat())
        if not self.var_fin.get():
            self.var_fin.set((date.today() + timedelta(days=1)).isoformat())

        # Combos: solo equipos con stock disponible
        disponibles = services.listar_equipos_disponibles(self.session)
        self._equipos = {f"{e.nombre} (disp. {e.stock_disponible})": e.id for e in disponibles}
        self.combo_equipo.configure(values=list(self._equipos))
        if self.var_equipo.get() not in self._equipos:
            self.var_equipo.set("")

        clientes = services.listar_clientes(self.session)
        self._clientes = {f"{c.nombre} — {c.correo}": c.id for c in clientes}
        self.combo_cliente.configure(values=list(self._clientes))
        if self.var_cliente.get() not in self._clientes:
            self.var_cliente.set("")

        # Tablas
        vaciar_tabla(self.tree_activos)
        for arriendo in services.listar_arriendos(self.session, ESTADO_ACTIVO):
            self.tree_activos.insert("", "end", values=self._fila(arriendo))

        vaciar_tabla(self.tree_historial)
        for arriendo in services.listar_arriendos(self.session):
            self.tree_historial.insert("", "end", values=self._fila(arriendo))

        vaciar_tabla(self.tree_disponibles)
        for equipo in disponibles:
            self.tree_disponibles.insert("", "end", values=(
                equipo.id, equipo.nombre, equipo.categoria.nombre, formato_pesos(equipo.precio_diario),
                equipo.stock_disponible, equipo.stock_total))
