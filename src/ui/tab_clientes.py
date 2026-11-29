"""Pestaña de Clientes: formulario + botones + tabla (CRUD)."""
import tkinter as tk
from tkinter import ttk

from src import services
from src.ui.utils import confirmar, crear_tabla, intentar, mostrar_info, vaciar_tabla


class TabClientes(ttk.Frame):
    def __init__(self, padre, session):
        super().__init__(padre, padding=10)
        self.session = session
        self.id_seleccionado = None
        self.var_nombre = tk.StringVar()
        self.var_correo = tk.StringVar()
        self.var_telefono = tk.StringVar()

        formulario = ttk.LabelFrame(self, text="Datos del cliente", padding=10)
        formulario.pack(fill="x")
        formulario.columnconfigure(1, weight=1)
        campos = [("Nombre:", self.var_nombre), ("Correo:", self.var_correo), ("Teléfono:", self.var_telefono)]
        for fila, (texto, variable) in enumerate(campos):
            ttk.Label(formulario, text=texto).grid(row=fila, column=0, sticky="w", padx=4, pady=4)
            ttk.Entry(formulario, textvariable=variable).grid(row=fila, column=1, sticky="ew", padx=4, pady=4)

        botones = ttk.Frame(self)
        botones.pack(fill="x", pady=8)
        ttk.Button(botones, text="Crear", command=self.crear).pack(side="left", padx=4)
        ttk.Button(botones, text="Actualizar seleccionado", command=self.actualizar).pack(side="left", padx=4)
        ttk.Button(botones, text="Eliminar seleccionado", command=self.eliminar).pack(side="left", padx=4)
        ttk.Button(botones, text="Limpiar formulario", command=self.limpiar).pack(side="left", padx=4)

        marco, self.tree = crear_tabla(self, [
            ("id", "ID", 50),
            ("nombre", "Nombre", 240),
            ("correo", "Correo", 260),
            ("telefono", "Teléfono", 160),
            ("arriendos", "N° de arriendos", 120),
        ])
        marco.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._al_seleccionar)

    # ---------------------------------------------------------------- acciones
    def _datos(self):
        return self.var_nombre.get(), self.var_correo.get(), self.var_telefono.get()

    def crear(self):
        ok, _ = intentar(services.crear_cliente, self.session, *self._datos())
        if ok:
            self.limpiar()
            self.refrescar()

    def actualizar(self):
        if self.id_seleccionado is None:
            mostrar_info("Primero seleccione un cliente de la tabla.")
            return
        ok, _ = intentar(services.actualizar_cliente, self.session, self.id_seleccionado, *self._datos())
        if ok:
            self.limpiar()
            self.refrescar()

    def eliminar(self):
        if self.id_seleccionado is None:
            mostrar_info("Primero seleccione un cliente de la tabla.")
            return
        if not confirmar("¿Eliminar el cliente seleccionado?"):
            return
        ok, _ = intentar(services.eliminar_cliente, self.session, self.id_seleccionado)
        if ok:
            self.limpiar()
            self.refrescar()

    def limpiar(self):
        self.id_seleccionado = None
        for variable in (self.var_nombre, self.var_correo, self.var_telefono):
            variable.set("")
        self.tree.selection_remove(self.tree.selection())

    def _al_seleccionar(self, _evento=None):
        seleccion = self.tree.selection()
        if not seleccion:
            return
        valores = self.tree.item(seleccion[0], "values")
        self.id_seleccionado = int(valores[0])
        self.var_nombre.set(valores[1])
        self.var_correo.set(valores[2])
        self.var_telefono.set(valores[3])

    # ---------------------------------------------------------------- datos
    def refrescar(self):
        vaciar_tabla(self.tree)
        for cliente in services.listar_clientes(self.session):
            self.tree.insert("", "end", values=(
                cliente.id, cliente.nombre, cliente.correo, cliente.telefono or "", len(cliente.arriendos)))
