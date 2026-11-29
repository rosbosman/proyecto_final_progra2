# Sistema de Gestión de Arriendo de Equipamiento Deportivo

Proyecto Final – Evaluación 3 · Programación II · Universidad Católica de Temuco

Aplicación de escritorio para administrar categorías, equipos y clientes, registrar arriendos,
controlar la disponibilidad y procesar devoluciones. Los datos se guardan en SQLite mediante
SQLAlchemy ORM y la interfaz está hecha con Tkinter. Incluye dos gráficos Matplotlib y el patrón
Factory Method.

## 1. Requisitos e instalación

- Python 3.10 o superior (probado con 3.13)
- Tkinter (viene con Python en Windows y macOS; en Linux: `sudo apt install python3-tk`)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Ejecución

```bash
python main.py          # abre la aplicación; crea data/arriendo_deportivo.db si no existe
python main.py --demo   # igual, y carga datos de ejemplo si la base está vacía
```

La carpeta `data/` incluye una base de ejemplo ya cargada. Para empezar desde cero basta
borrar `data/arriendo_deportivo.db`: se vuelve a crear vacía al iniciar la aplicación.

## 3. Estructura

```
main.py                  Punto de entrada
src/database.py          Engine SQLite, sesión, Base y PRAGMA foreign_keys=ON
src/models.py            Modelos ORM: Categoria, Equipo (+ tipos), Cliente, Arriendo
src/factories.py         Factory Method para los tipos de equipamiento
src/services.py          Reglas de negocio, validaciones, CRUD, arriendos/devoluciones, consultas
src/seed.py              Datos de demostración
src/ui/                  Interfaz Tkinter (una pestaña por función) y gráficos Matplotlib
tests/                   Pruebas automáticas de los 6 pasos mínimos y de las reglas de negocio
```

La interfaz no contiene reglas de negocio: solo lee los formularios, llama a `services.py` y muestra
el resultado o el mensaje de error. Así las reglas se prueban sin abrir ninguna ventana.

## 4. Modelo de datos

```mermaid
erDiagram
    CATEGORIA ||--o{ EQUIPO : "tiene"
    EQUIPO ||--o{ ARRIENDO : "participa en"
    CLIENTE ||--o{ ARRIENDO : "realiza"
    CATEGORIA { int id PK  string nombre UK  string descripcion }
    EQUIPO { int id PK  string nombre  string tipo  int categoria_id FK  float precio_diario  int stock_total  int stock_disponible }
    CLIENTE { int id PK  string nombre  string correo UK  string telefono }
    ARRIENDO { int id PK  int equipo_id FK  int cliente_id FK  date fecha_inicio  date fecha_fin_prevista  int cantidad  string estado  date fecha_devolucion }
```

- Atributo agregado: `Equipo.tipo` (para el Factory Method) y `Arriendo.fecha_devolucion` (cuándo se devolvió realmente).
- Las llaves foráneas usan `ON DELETE RESTRICT` y SQLite las verifica (`PRAGMA foreign_keys=ON`).
- Las reglas también están como `CHECK` en la base: precio > 0, stock ≥ 0, disponible ≤ total, cantidad > 0, fecha fin ≥ inicio y estado ∈ {ACTIVO, DEVUELTO}. Así los datos quedan protegidos aunque se saltara la validación de la aplicación.

## 5. Reglas de negocio implementadas

- No se permite stock negativo ni stock disponible mayor al total (servicio + `CHECK`).
- Un arriendo requiere cantidad > 0 y ≤ stock disponible, equipo y cliente existentes, y fecha de término ≥ fecha de inicio.
- El stock se descuenta y el arriendo se guarda en **una sola transacción**: si algo falla se hace rollback y no cambia nada.
- La devolución es completa: solo arriendos ACTIVO, restituye exactamente las unidades prestadas y una segunda devolución del mismo arriendo se rechaza.
- No se puede eliminar una categoría con equipos, ni un equipo o cliente con arriendos (activos o históricos); se informa el motivo al usuario.
- Al editar un equipo, el stock total no puede quedar por debajo de las unidades que están en arriendo.
- Nombre de categoría y correo de cliente son únicos (sin distinguir mayúsculas).

## 6. Factory Method

**Qué resuelve.** El sistema maneja distintos tipos de equipo (balón, acuático, montaña, contacto). Sin el
patrón habría `if tipo == ...` repartidos por el código y cada tipo nuevo obligaría a modificar varios archivos.

**Cómo está aplicado** (`src/factories.py`):

| Rol del patrón | En el proyecto |
|---|---|
| Creator (abstracto) | `EquipoCreator`: declara `factory_method()` y el método `crear_equipo()` con la lógica común (por ejemplo `stock_disponible = stock_total` al crear) |
| Creators concretos | `EquipoBalonCreator`, `EquipoAcuaticoCreator`, `EquipoMontanaCreator`, `EquipoContactoCreator`, `EquipoGenericoCreator`: cada uno sobrescribe `factory_method()` |
| Product | Subclases ORM de `Equipo` (`EquipoBalon`, `EquipoAcuatico`, ...) |

**Integración con el modelo persistente.** `Equipo` usa herencia de tabla única de SQLAlchemy: todas las
subclases se guardan en la tabla `equipos` y la columna `tipo` es el discriminador. Por eso el objeto que
entrega la fábrica ya es persistible (`session.add(equipo)`) y al leerlo de la base SQLAlchemy reconstruye
la subclase correcta. Cada tipo tiene su propia `recomendacion()` (comportamiento polimórfico), visible en
la pestaña Equipos al seleccionar una fila.

**Cómo agregar un tipo nuevo.** Una subclase de `Equipo` en `models.py`, un creador en `factories.py` y una
línea en el diccionario `CREADORES`. El resto del sistema no cambia.

## 7. Pruebas

```bash
python -m unittest discover -s tests -v
```

Usan una base en memoria (o un archivo temporal), nunca la base real. Correspondencia con la tabla del enunciado:

| Paso | Acción | Resultado esperado | Prueba |
|---|---|---|---|
| 1 | Crear categoría y equipo con stock total 5 | Stock disponible 5 | `TestFlujoMinimo.test_pasos_1_a_5` |
| 2 | Crear cliente y arrendar 2 unidades | Disponible 3; arriendo ACTIVO | idem |
| 3 | Intentar arrendar 4 unidades adicionales | Rechazado; stock sigue en 3 | idem |
| 4 | Devolver el arriendo de 2 unidades | Disponible 5; estado DEVUELTO | idem |
| 5 | Intentar devolver el mismo arriendo | Rechazado; stock sigue en 5 | idem |
| 6 | Cerrar, reabrir y mostrar gráficos | Datos persistentes; gráficos desde la BD | `TestPaso6Persistencia` |

Además se prueban: cantidades inválidas, fechas inválidas, equipo/cliente inexistente, eliminación de
registros vinculados, unicidad, restricciones `CHECK` y llaves foráneas en la propia base, el Factory
Method (la subclase se conserva al recargar) y que los gráficos cuentan operaciones y no unidades.

**Demostración manual en la aplicación:** repetir los 6 pasos en las pestañas Categorías → Equipos →
Clientes → Arriendos (registrar y devolver) → cerrar la ventana → `python main.py` → pestaña Reportes.


## 8. Fuentes consultadas

- Tkinter: <https://docs.python.org/3/library/tkinter.html> y <https://docs.python.org/3/library/tkinter.ttk.html>
- Matplotlib (gráficos de barras): <https://matplotlib.org/stable/api/_as_gen/matplotlib.axes.Axes.bar.html>
- Matplotlib embebido en Tkinter: <https://matplotlib.org/stable/gallery/user_interfaces/embedding_in_tk_sgskip.html>
- Factory Method: <https://refactoring.guru/design-patterns/factory-method>
- SQLAlchemy ORM (herencia de tabla única): <https://docs.sqlalchemy.org/en/20/orm/inheritance.html>
