
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy.exc import IntegrityError  

from src import services  
from src.database import crear_motor, crear_sesion, init_db  
from src.models import (  
    ESTADO_ACTIVO,
    ESTADO_DEVUELTO,
    Arriendo,
    Equipo,
    EquipoAcuatico,
    EquipoBalon,
    EquipoContacto,
)
from src.services import ErrorDeNegocio  

HOY = "2026-11-10"
MANANA = "2026-11-11"


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.motor = crear_motor("sqlite:///:memory:")
        init_db(self.motor)
        self.session = crear_sesion(self.motor)

    def tearDown(self):
        self.session.close()
        self.motor.dispose()

    def crear_base(self, stock=5):
        categoria = services.crear_categoria(self.session, "Balones", "Deportes de balón")
        equipo = services.crear_equipo(self.session, "BALON", "Balón N°5", categoria.id, 2500, stock)
        cliente = services.crear_cliente(self.session, "Ana Pérez", "ana@correo.cl", "123")
        return categoria, equipo, cliente


class TestFlujoMinimo(BaseTest):
   

    def test_pasos_1_a_5(self):
       
        _, equipo, cliente = self.crear_base(stock=5)
        self.assertEqual(equipo.stock_total, 5)
        self.assertEqual(equipo.stock_disponible, 5)

       
        arriendo = services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, 2)
        self.assertEqual(equipo.stock_disponible, 3)
        self.assertEqual(arriendo.estado, ESTADO_ACTIVO)

        with self.assertRaises(ErrorDeNegocio):
            services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, 4)
        self.session.refresh(equipo)
        self.assertEqual(equipo.stock_disponible, 3)

       
        services.registrar_devolucion(self.session, arriendo.id)
        self.session.refresh(equipo)
        self.assertEqual(equipo.stock_disponible, 5)
        self.assertEqual(arriendo.estado, ESTADO_DEVUELTO)

        
        with self.assertRaises(ErrorDeNegocio):
            services.registrar_devolucion(self.session, arriendo.id)
        self.session.refresh(equipo)
        self.assertEqual(equipo.stock_disponible, 5)


class TestPaso6Persistencia(unittest.TestCase):
    def test_datos_y_graficos_sobreviven_al_cierre(self):
        with tempfile.TemporaryDirectory() as carpeta:
            url = f"sqlite:///{Path(carpeta) / 'prueba.db'}"

           
            motor = crear_motor(url)
            init_db(motor)
            with crear_sesion(motor) as s:
                cat = services.crear_categoria(s, "Balones")
                eq = services.crear_equipo(s, "BALON", "Balón N°5", cat.id, 2500, 5)
                cli = services.crear_cliente(s, "Ana", "ana@correo.cl")
                services.registrar_arriendo(s, eq.id, cli.id, HOY, MANANA, 2)
            motor.dispose()

            
            motor = crear_motor(url)
            init_db(motor)  
            with crear_sesion(motor) as s:
                equipos = services.listar_equipos(s)
                self.assertEqual(len(equipos), 1)
                self.assertEqual(equipos[0].stock_disponible, 3)
                self.assertIsInstance(equipos[0], EquipoBalon)  
                self.assertEqual(len(services.listar_arriendos(s, ESTADO_ACTIVO)), 1)
                self.assertEqual(services.arriendos_por_categoria(s), [("Balones", 1)])
                self.assertEqual(services.equipos_mas_arrendados(s), [("Balón N°5", 1)])
            motor.dispose()


class TestValidaciones(BaseTest):
    def test_cantidad_no_positiva(self):
        _, equipo, cliente = self.crear_base()
        for cantidad in (0, -1, "abc", ""):
            with self.assertRaises(ErrorDeNegocio, msg=f"cantidad={cantidad!r}"):
                services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, cantidad)
        self.assertEqual(equipo.stock_disponible, 5)

    def test_fecha_fin_anterior_a_inicio(self):
        _, equipo, cliente = self.crear_base()
        with self.assertRaises(ErrorDeNegocio):
            services.registrar_arriendo(self.session, equipo.id, cliente.id, MANANA, HOY, 1)
        with self.assertRaises(ErrorDeNegocio):
            services.registrar_arriendo(self.session, equipo.id, cliente.id, "10-11-2026", MANANA, 1)

    def test_equipo_o_cliente_inexistente(self):
        _, equipo, cliente = self.crear_base()
        with self.assertRaises(ErrorDeNegocio):
            services.registrar_arriendo(self.session, 999, cliente.id, HOY, MANANA, 1)
        with self.assertRaises(ErrorDeNegocio):
            services.registrar_arriendo(self.session, equipo.id, 999, HOY, MANANA, 1)
        with self.assertRaises(ErrorDeNegocio):
            services.registrar_devolucion(self.session, 999)

    def test_arriendo_exacto_al_stock_y_luego_agotado(self):
        _, equipo, cliente = self.crear_base(stock=3)
        services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, 3)
        self.assertEqual(equipo.stock_disponible, 0)
        with self.assertRaises(ErrorDeNegocio):
            services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, 1)
        self.assertEqual(services.listar_equipos_disponibles(self.session), [])

    def test_equipo_datos_invalidos(self):
        categoria, _, _ = self.crear_base()
        casos = [
            ("", 100, 1),  
            ("X", 0, 1),  
            ("X", -5, 1),  
            ("X", "caro", 1), 
            ("X", 100, -1), 
            ("X", 100, "1.5"), 
        ]
        for nombre, precio, stock in casos:
            with self.assertRaises(ErrorDeNegocio, msg=f"{(nombre, precio, stock)}"):
                services.crear_equipo(self.session, "BALON", nombre, categoria.id, precio, stock)
        with self.assertRaises(ErrorDeNegocio):
            services.crear_equipo(self.session, "BALON", "X", 999, 100, 1)  
        with self.assertRaises(ErrorDeNegocio):
            services.crear_equipo(self.session, "NO_EXISTE", "X", categoria.id, 100, 1)

    def test_unicidad_categoria_y_correo(self):
        categoria, _, cliente = self.crear_base()
        with self.assertRaises(ErrorDeNegocio):
            services.crear_categoria(self.session, "balones") 
        with self.assertRaises(ErrorDeNegocio):
            services.crear_cliente(self.session, "Otra", "ANA@correo.cl")
        with self.assertRaises(ErrorDeNegocio):
            services.crear_cliente(self.session, "Sin arroba", "correo-malo")

    def test_eliminar_registros_vinculados(self):
        categoria, equipo, cliente = self.crear_base()
        arriendo = services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, 1)
        with self.assertRaises(ErrorDeNegocio):
            services.eliminar_categoria(self.session, categoria.id)
        with self.assertRaises(ErrorDeNegocio):
            services.eliminar_equipo(self.session, equipo.id)
        with self.assertRaises(ErrorDeNegocio):
            services.eliminar_cliente(self.session, cliente.id)
        services.registrar_devolucion(self.session, arriendo.id)
        with self.assertRaises(ErrorDeNegocio):
            services.eliminar_equipo(self.session, equipo.id)
        libre = services.crear_cliente(self.session, "Libre", "libre@correo.cl")
        services.eliminar_cliente(self.session, libre.id)

    def test_actualizar_equipo_respeta_unidades_en_arriendo(self):
        categoria, equipo, cliente = self.crear_base(stock=5)
        services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, 2)
        with self.assertRaises(ErrorDeNegocio):  
            services.actualizar_equipo(self.session, equipo.id, "Balón", categoria.id, 2500, 1)
        services.actualizar_equipo(self.session, equipo.id, "Balón", categoria.id, 3000, 10)
        self.assertEqual((equipo.stock_total, equipo.stock_disponible), (10, 8))

    def test_restricciones_en_la_base_de_datos(self):
        
        categoria, equipo, cliente = self.crear_base()
        malo = Equipo(nombre="Malo", categoria_id=categoria.id, precio_diario=10,
                      stock_total=2, stock_disponible=5)  # disponible > total
        self.session.add(malo)
        with self.assertRaises(IntegrityError):
            self.session.commit()
        self.session.rollback()

        huerfano = Arriendo(equipo_id=999, cliente_id=cliente.id, cantidad=1,
                            fecha_inicio=date(2026, 11, 10), fecha_fin_prevista=date(2026, 11, 11))
        self.session.add(huerfano)
        with self.assertRaises(IntegrityError):  
            self.session.commit()
        self.session.rollback()


class TestFactoryMethod(BaseTest):
    def test_cada_tipo_crea_su_subclase_y_se_recarga_igual(self):
        categoria, _, _ = self.crear_base()
        acuatico = services.crear_equipo(self.session, "ACUATICO", "Kayak", categoria.id, 15000, 2)
        self.assertIsInstance(acuatico, EquipoAcuatico)
        self.assertEqual(acuatico.tipo, "ACUATICO")
        self.assertEqual(acuatico.stock_disponible, acuatico.stock_total)

        contacto = services.crear_equipo(self.session, "CONTACTO", "Guantes", categoria.id, 4000, 3)
        self.assertIsInstance(contacto, EquipoContacto)
        self.assertEqual(contacto.tipo, "CONTACTO")
        self.assertEqual(contacto.stock_disponible, 3)

        
        id_acuatico, id_contacto = acuatico.id, contacto.id
        self.session.expunge_all()  

        recargado = self.session.get(Equipo, id_acuatico)
        self.assertIsInstance(recargado, EquipoAcuatico)
        self.assertIn("chaleco", recargado.recomendacion())  

        recargado = self.session.get(Equipo, id_contacto)
        self.assertIsInstance(recargado, EquipoContacto)
        self.assertIn("higienizado", recargado.recomendacion())


class TestGraficos(BaseTest):
    def test_cuenta_operaciones_no_unidades(self):
        categoria, equipo, cliente = self.crear_base(stock=20)
        vacia = services.crear_categoria(self.session, "Sin uso")
        services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, 10)
        services.registrar_arriendo(self.session, equipo.id, cliente.id, HOY, MANANA, 1)
        por_categoria = dict(services.arriendos_por_categoria(self.session))
        self.assertEqual(por_categoria["Balones"], 2)
        self.assertEqual(por_categoria["Sin uso"], 0)  
        self.assertEqual(services.equipos_mas_arrendados(self.session), [("Balón N°5", 2)])
        self.assertIsNotNone(vacia.id)


if __name__ == "__main__":
    unittest.main(verbosity=2)
