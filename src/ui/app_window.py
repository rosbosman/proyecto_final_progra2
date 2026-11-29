"""Ventana principal: un ttk.Notebook con una pestaña por función."""
import tkinter as tk
from tkinter import ttk

from src.ui.tab_arriendos import TabArriendos
from src.ui.tab_categorias import TabCategorias
from src.ui.tab_clientes import TabClientes
from src.ui.tab_equipos import TabEquipos
from src.ui.tab_reportes import TabReportes


class VentanaPrincipal(tk.Tk):
    def __init__(self, session):
        super().__init__()
        self.title("Gestión de Arriendo de Equipamiento Deportivo")
        self.geometry("1050x680")
        self.minsize(950, 600)
        self.session = session

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)

        pestanas = [
            (TabArriendos, "Arriendos"),
            (TabEquipos, "Equipos"),
            (TabCategorias, "Categorías"),
            (TabClientes, "Clientes"),
            (TabReportes, "Reportes"),
        ]
        for clase, titulo in pestanas:
            self.notebook.add(clase(self.notebook, session), text=titulo)

        # Cada vez que se cambia de pestaña se recargan sus datos (así ven los cambios de las demás).
        self.notebook.bind("<<NotebookTabChanged>>", self._al_cambiar_pestana)
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self._al_cambiar_pestana()

    def _al_cambiar_pestana(self, _evento=None):
        pestana = self.nametowidget(self.notebook.select())
        pestana.refrescar()

    def _cerrar(self):
        self.session.close()
        self.destroy()
