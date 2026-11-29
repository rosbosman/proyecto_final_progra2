"""Pestaña de Equipos: CRUD. Al crear, usa el Factory Method según el tipo elegido."""
import tkinter as tk
from tkinter import ttk

from src import services
from src.factories import tipos_disponibles
from src.models import Equipo
from src.ui.utils import confirmar, crear_tabla, formato_pesos, intentar, mostrar_info, vaciar_tabla


class TabEquipos(ttk.Frame):
    def __init__(self, padre, session):
        super().__init__(padre, padding=10)
        self.session = session
        self.id_seleccionado = None
        self._categorias = {}  # nombre de categoría -> id

        self._tipos = dict((etiqueta, clave) for clave, etiqueta in tipos_disponibles())
        self.var_tipo = tk.StringVar()
        self.var_nombre = tk.StringVar()
        self.var_categoria = tk.StringVar()
        self.var_precio = tk.StringVar()
        self.var_stock = tk.StringVar()
        self.var_recomendacion = tk.StringVar()

        formulario = ttk.LabelFrame(self, text="Datos del equipo", padding=10)
        formulario.pack(fill="x")
        formulario.columnconfigure(1, weight=1)
        formulario.columnconfigure(3, weight=1)

        ttk.Label(formulario, text="Tipo (solo al crear):").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.combo_tipo = ttk.Combobox(formulario, textvariable=self.var_tipo, state="readonly",
                                       values=list(self._tipos))
        self.combo_tipo.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Label(formulario, text="Categoría:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.combo_categoria = ttk.Combobox(formulario, textvariable=self.var_categoria, state="readonly")
        self.combo_categoria.grid(row=0, column=3, sticky="ew", padx=4, pady=4)

        ttk.Label(formulario, text="Nombre:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(formulario, textvariable=self.var_nombre).grid(row=1, column=1, sticky="ew", padx=4, pady=4)
        ttk.Label(formulario, text="Precio diario ($):").grid(row=1, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(formulario, textvariable=self.var_precio).grid(row=1, column=3, sticky="ew", padx=4, pady=4)

        ttk.Label(formulario, text="Stock total:").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(formulario, textvariable=self.var_stock).grid(row=2, column=1, sticky="ew", padx=4, pady=4)

        ttk.Label(self, textvariable=self.var_recomendacion, foreground="#555555",
                  wraplength=900).pack(fill="x", pady=(6, 0))

        botones = ttk.Frame(self)
        botones.pack(fill="x", pady=8)
        ttk.Button(botones, text="Crear (Factory Method)", command=self.crear).pack(side="left", padx=4)
        ttk.Button(botones, text="Actualizar seleccionado", command=self.actualizar).pack(side="left", padx=4)
        ttk.Button(botones, text="Eliminar seleccionado", command=self.eliminar).pack(side="left", padx=4)
        ttk.Button(botones, text="Limpiar formulario", command=self.limpiar).pack(side="left", padx=4)

        marco, self.tree = crear_tabla(self, [
            ("id", "ID", 45),
            ("nombre", "Nombre", 200),
            ("tipo", "Tipo", 140),
            ("categoria", "Categoría", 160),
            ("precio", "Precio/día", 90),
            ("total", "Stock total", 90),
            ("disponible", "Disponible", 90),
        ])
        marco.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._al_seleccionar)

    # ---------------------------------------------------------------- acciones
    def crear(self):
        if not self.var_tipo.get():
            mostrar_info("Elija el tipo de equipo.")
            return
        if not self.var_categoria.get():
            mostrar_info("Elija una categoría (créela antes en la pestaña Categorías).")
            return
        ok, _ = intentar(
            services.crear_equipo, self.session,
            self._tipos[self.var_tipo.get()], self.var_nombre.get(),
            self._categorias[self.var_categoria.get()], self.var_precio.get(), self.var_stock.get(),
        )
        if ok:
            self.limpiar()
            self.refrescar()

    def actualizar(self):
        if self.id_seleccionado is None:
            mostrar_info("Primero seleccione un equipo de la tabla.")
            return
        if not self.var_categoria.get():
            mostrar_info("Elija una categoría.")
            return
        ok, _ = intentar(
            services.actualizar_equipo, self.session, self.id_seleccionado,
            self.var_nombre.get(), self._categorias[self.var_categoria.get()],
            self.var_precio.get(), self.var_stock.get(),
        )
        if ok:
            self.limpiar()
            self.refrescar()

    def eliminar(self):
        if self.id_seleccionado is None:
            mostrar_info("Primero seleccione un equipo de la tabla.")
            return
        if not confirmar("¿Eliminar el equipo seleccionado?"):
            return
        ok, _ = intentar(services.eliminar_equipo, self.session, self.id_seleccionado)
        if ok:
            self.limpiar()
            self.refrescar()

    def limpiar(self):
        self.id_seleccionado = None
        self.var_tipo.set("")
        self.var_nombre.set("")
        self.var_categoria.set("")
        self.var_precio.set("")
        self.var_stock.set("")
        self.var_recomendacion.set("")
        self.tree.selection_remove(self.tree.selection())

    def _al_seleccionar(self, _evento=None):
        seleccion = self.tree.selection()
        if not seleccion:
            return
        id_equipo = int(self.tree.item(seleccion[0], "values")[0])
        equipo = self.session.get(Equipo, id_equipo)
        if equipo is None:
            return
        self.id_seleccionado = equipo.id
        self.var_tipo.set(equipo.ETIQUETA)
        self.var_nombre.set(equipo.nombre)
        self.var_categoria.set(equipo.categoria.nombre)
        self.var_precio.set(f"{equipo.precio_diario:g}")
        self.var_stock.set(str(equipo.stock_total))
        # Método polimórfico: cada subclase devuelve su propio texto.
        self.var_recomendacion.set(f"Recomendación de entrega ({equipo.ETIQUETA}): {equipo.recomendacion()}")

    # ---------------------------------------------------------------- datos
    def refrescar(self):
        categorias = services.listar_categorias(self.session)
        self._categorias = {c.nombre: c.id for c in categorias}
        self.combo_categoria.configure(values=list(self._categorias))

        vaciar_tabla(self.tree)
        for equipo in services.listar_equipos(self.session):
            self.tree.insert("", "end", values=(
                equipo.id, equipo.nombre, equipo.ETIQUETA, equipo.categoria.nombre,
                formato_pesos(equipo.precio_diario), equipo.stock_total, equipo.stock_disponible))
