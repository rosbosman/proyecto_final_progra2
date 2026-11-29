"""Pestaña de Categorías: formulario + botones + tabla (CRUD)."""
import tkinter as tk
from tkinter import ttk

from src import services
from src.ui.utils import confirmar, crear_tabla, intentar, mostrar_info, vaciar_tabla


class TabCategorias(ttk.Frame):
    def __init__(self, padre, session):
        super().__init__(padre, padding=10)
        self.session = session
        self.id_seleccionado = None
        self.var_nombre = tk.StringVar()
        self.var_descripcion = tk.StringVar()

        formulario = ttk.LabelFrame(self, text="Datos de la categoría", padding=10)
        formulario.pack(fill="x")
        formulario.columnconfigure(1, weight=1)
        ttk.Label(formulario, text="Nombre:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(formulario, textvariable=self.var_nombre).grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Label(formulario, text="Descripción:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(formulario, textvariable=self.var_descripcion).grid(row=1, column=1, sticky="ew", padx=4, pady=4)

        botones = ttk.Frame(self)
        botones.pack(fill="x", pady=8)
        ttk.Button(botones, text="Crear", command=self.crear).pack(side="left", padx=4)
        ttk.Button(botones, text="Actualizar seleccionada", command=self.actualizar).pack(side="left", padx=4)
        ttk.Button(botones, text="Eliminar seleccionada", command=self.eliminar).pack(side="left", padx=4)
        ttk.Button(botones, text="Limpiar formulario", command=self.limpiar).pack(side="left", padx=4)

        marco, self.tree = crear_tabla(self, [
            ("id", "ID", 50),
            ("nombre", "Nombre", 220),
            ("descripcion", "Descripción", 380),
            ("equipos", "N° de equipos", 110),
        ])
        marco.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._al_seleccionar)

    # ---------------------------------------------------------------- acciones
    def crear(self):
        ok, _ = intentar(services.crear_categoria, self.session,
                         self.var_nombre.get(), self.var_descripcion.get())
        if ok:
            self.limpiar()
            self.refrescar()

    def actualizar(self):
        if self.id_seleccionado is None:
            mostrar_info("Primero seleccione una categoría de la tabla.")
            return
        ok, _ = intentar(services.actualizar_categoria, self.session, self.id_seleccionado,
                         self.var_nombre.get(), self.var_descripcion.get())
        if ok:
            self.limpiar()
            self.refrescar()

    def eliminar(self):
        if self.id_seleccionado is None:
            mostrar_info("Primero seleccione una categoría de la tabla.")
            return
        if not confirmar("¿Eliminar la categoría seleccionada?"):
            return
        ok, _ = intentar(services.eliminar_categoria, self.session, self.id_seleccionado)
        if ok:
            self.limpiar()
            self.refrescar()

    def limpiar(self):
        self.id_seleccionado = None
        self.var_nombre.set("")
        self.var_descripcion.set("")
        self.tree.selection_remove(self.tree.selection())

    def _al_seleccionar(self, _evento=None):
        seleccion = self.tree.selection()
        if not seleccion:
            return
        valores = self.tree.item(seleccion[0], "values")
        self.id_seleccionado = int(valores[0])
        self.var_nombre.set(valores[1])
        self.var_descripcion.set(valores[2])

    # ---------------------------------------------------------------- datos
    def refrescar(self):
        vaciar_tabla(self.tree)
        for categoria in services.listar_categorias(self.session):
            self.tree.insert("", "end", values=(
                categoria.id, categoria.nombre, categoria.descripcion or "", len(categoria.equipos)))
