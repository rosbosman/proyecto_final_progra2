"""Utilidades compartidas por las pestañas de la interfaz."""
import traceback
from tkinter import messagebox, ttk

from src.services import ErrorDeNegocio


def formato_pesos(valor):
    """2500 -> '$2.500' (formato chileno)."""
    return "$" + f"{valor:,.0f}".replace(",", ".")


def crear_tabla(padre, columnas, alto=10):
    """Crea un Treeview con barra de desplazamiento.

    columnas: lista de (id, titulo, ancho). Devuelve (marco, tree); el marco hay que empaquetarlo.
    """
    marco = ttk.Frame(padre)
    tree = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings",
                        selectmode="browse", height=alto)
    for columna_id, titulo, ancho in columnas:
        tree.heading(columna_id, text=titulo)
        tree.column(columna_id, width=ancho, anchor="w")
    barra = ttk.Scrollbar(marco, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=barra.set)
    tree.pack(side="left", fill="both", expand=True)
    barra.pack(side="right", fill="y")
    return marco, tree


def vaciar_tabla(tree):
    tree.delete(*tree.get_children())


def mostrar_error(mensaje):
    messagebox.showerror("No se pudo completar la operación", mensaje)


def mostrar_info(mensaje):
    messagebox.showinfo("Información", mensaje)


def confirmar(mensaje):
    return messagebox.askyesno("Confirmar", mensaje)


def intentar(funcion, *args, **kwargs):
    """Ejecuta una operación de servicio y muestra el error al usuario si falla.

    Devuelve (ok, resultado). Así las pestañas no repiten try/except en cada botón.
    """
    try:
        return True, funcion(*args, **kwargs)
    except ErrorDeNegocio as error:
        mostrar_error(str(error))
    except Exception as error:  # error inesperado: se informa y se deja el detalle en consola
        traceback.print_exc()
        mostrar_error(f"Ocurrió un error inesperado: {error}")
    return False, None
