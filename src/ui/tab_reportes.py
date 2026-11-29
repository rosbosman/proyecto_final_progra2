"""Pestaña de Reportes: dos gráficos Matplotlib incrustados en Tkinter.

Los datos salen de consultas SQL a la base real (ver services.py); los gráficos cuentan
OPERACIONES de arriendo (filas), no unidades arrendadas.
"""
import textwrap
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from src import services

COLOR_BARRAS = "#2a7ab9"


def _envolver(texto, ancho=14):
    return textwrap.fill(texto, ancho)


def construir_figura_categorias(datos):
    """Gráfico de barras: cantidad de arriendos por categoría. datos = [(categoría, cantidad)]."""
    figura = Figure(figsize=(5.2, 4.2), dpi=100)
    ejes = figura.add_subplot(111)
    if not datos:
        ejes.text(0.5, 0.5, "Aún no hay categorías", ha="center", va="center")
        ejes.set_axis_off()
    else:
        nombres = [_envolver(nombre) for nombre, _ in datos]
        cantidades = [cantidad for _, cantidad in datos]
        barras = ejes.bar(nombres, cantidades, color=COLOR_BARRAS)
        ejes.bar_label(barras, padding=2)
        ejes.set_title("Arriendos por categoría")
        ejes.set_ylabel("Cantidad de arriendos")
        ejes.yaxis.set_major_locator(MaxNLocator(integer=True))
        ejes.set_ylim(0, max(cantidades) * 1.15 + 1)
        ejes.tick_params(axis="x", labelsize=8)
    figura.tight_layout()
    return figura


def construir_figura_equipos(datos):
    """Barras horizontales: equipos con más arriendos. datos = [(equipo, cantidad)] de mayor a menor."""
    figura = Figure(figsize=(5.2, 4.2), dpi=100)
    ejes = figura.add_subplot(111)
    if not datos:
        ejes.text(0.5, 0.5, "Aún no hay arriendos registrados", ha="center", va="center")
        ejes.set_axis_off()
    else:
        nombres = [_envolver(nombre, 22) for nombre, _ in datos]
        cantidades = [cantidad for _, cantidad in datos]
        barras = ejes.barh(nombres, cantidades, color=COLOR_BARRAS)
        ejes.bar_label(barras, padding=3)
        ejes.invert_yaxis()  # el más arrendado arriba
        ejes.set_title("Equipos con más arriendos")
        ejes.set_xlabel("Cantidad de arriendos")
        ejes.xaxis.set_major_locator(MaxNLocator(integer=True))
        ejes.set_xlim(0, max(cantidades) * 1.15 + 1)
        ejes.tick_params(axis="y", labelsize=8)
    figura.tight_layout()
    return figura


class TabReportes(ttk.Frame):
    def __init__(self, padre, session):
        super().__init__(padre, padding=10)
        self.session = session
        self._canvas_categorias = None
        self._canvas_equipos = None

        ttk.Button(self, text="Actualizar gráficos", command=self.refrescar).pack(anchor="w")
        self.contenedor = ttk.Frame(self)
        self.contenedor.pack(fill="both", expand=True, pady=8)
        self.contenedor.columnconfigure(0, weight=1)
        self.contenedor.columnconfigure(1, weight=1)
        self.contenedor.rowconfigure(0, weight=1)

    def _mostrar(self, canvas_anterior, figura, columna):
        if canvas_anterior is not None:
            canvas_anterior.get_tk_widget().destroy()
        canvas = FigureCanvasTkAgg(figura, master=self.contenedor)
        canvas.draw()
        canvas.get_tk_widget().grid(row=0, column=columna, sticky="nsew", padx=4)
        return canvas

    def refrescar(self):
        datos_categorias = services.arriendos_por_categoria(self.session)
        datos_equipos = services.equipos_mas_arrendados(self.session, limite=5)
        self._canvas_categorias = self._mostrar(
            self._canvas_categorias, construir_figura_categorias(datos_categorias), 0)
        self._canvas_equipos = self._mostrar(
            self._canvas_equipos, construir_figura_equipos(datos_equipos), 1)
