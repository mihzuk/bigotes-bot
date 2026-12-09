"""Pruebas: los turnos de las tareas periódicas y la vuelta del vigilante."""

import unittest
import unittest.mock as mock

from bot.amino import api
from bot.amino.eventos import constantes as c
from bot.nucleo.config import Config
from bot.nucleo.db import BaseDeDatos
from bot.nucleo.turnos import Turnos
from main import crear_cliente


class TestTurnos(unittest.TestCase):
    def test_toca_la_primera_vez_y_luego_tras_el_intervalo(self):
        turnos = Turnos()
        #aunque el reloj marque poco (time.monotonic recién arrancado), la primera vez toca
        self.assertTrue(turnos.toca("likes", 300, 5))
        self.assertFalse(turnos.toca("likes", 300, 200))
        self.assertTrue(turnos.toca("likes", 300, 305))

    def test_cada_comunidad_lleva_su_turno_y_se_pueden_olvidar(self):
        turnos = Turnos()
        self.assertTrue(turnos.toca(("blog", "1"), 60, 100))
        self.assertTrue(turnos.toca(("blog", "2"), 60, 100))
        self.assertTrue(turnos.toca("sesion", 60, 100))
        turnos.olvidar("blog")
        self.assertTrue(turnos.toca(("blog", "1"), 60, 101))
        self.assertFalse(turnos.toca("sesion", 60, 101))
        turnos.olvidar()
        self.assertTrue(turnos.toca("sesion", 60, 101))

    def test_marcar_en_el_futuro_aplaza(self):
        turnos = Turnos()
        turnos.marcar(("seguir", "1"), 1000)
        self.assertFalse(turnos.toca(("seguir", "1"), 60, 1050))
        self.assertTrue(turnos.toca(("seguir", "1"), 60, 1060))


class TestVueltaDelVigilante(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        config = Config(email="", password="", device_id="0" * 82, comunidad_id="")
        self.bot = crear_cliente(config, self.db).handlers["on_text_message"][0].__self__

    def tareas(self, *errores):
        tareas = []
        for n, error in enumerate(errores):
            tarea = mock.AsyncMock(side_effect=error)
            tarea.__name__ = f"tarea_{n}"
            tareas.append(tarea)
        return tareas

    async def test_los_fallos_de_altamino_salen_en_un_solo_aviso(self):
        tareas = self.tareas(Exception("Attempt to decode JSON with unexpected mimetype: text/html"),
                             ConnectionError("sin red"), None, ValueError("un error de Bigotes"))
        with mock.patch.object(self.bot, "tareas", return_value=tareas), self.assertLogs("bot") as avisos:
            await self.bot.dar_una_vuelta()
            await self.bot.dar_una_vuelta()
        for tarea in tareas:
            self.assertEqual(tarea.await_count, 2)
        servidor = [r for r in avisos.records if "AltAmino no responde" in r.getMessage()]
        self.assertEqual(len(servidor), 1)
        self.assertIn("tarea_0, tarea_1", servidor[0].getMessage())
        errores = [r for r in avisos.records if r.levelname == "ERROR"]
        self.assertEqual(len(errores), 2)
        self.assertIn("tarea_3", errores[0].getMessage())

    def test_que_es_un_fallo_pasajero(self):
        class InvalidResponse(Exception):
            pass
        self.assertTrue(api.es_fallo_pasajero(InvalidResponse("502")))
        self.assertTrue(api.es_fallo_pasajero(ConnectionError()))
        self.assertFalse(api.es_fallo_pasajero(KeyError("x")))

    def test_las_tareas_son_las_del_vigilante(self):
        nombres = [t.__name__ for t in self.bot.tareas()]
        self.assertEqual(nombres[0], "revisar_sesion")
        self.assertEqual(nombres[-1], "hacer_copia")
        self.assertEqual(len(nombres), len(set(nombres)))
        self.assertGreater(c.ESPERA_AVISO_SERVIDOR, 0)


class TestSanciones(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        config = Config(email="", password="", device_id="0" * 82, comunidad_id="")
        self.bot = crear_cliente(config, self.db).handlers["on_text_message"][0].__self__

    async def test_cada_sancion_dice_que_paso(self):
        sub = mock.AsyncMock()
        esperado = {"banear": "cuenta baneada de la comunidad", "expulsar": "expulsado del chat",
                    "strike": "strike comunitario de 1 hora", "advertir": "advertencia comunitaria"}
        for accion, texto in esperado.items():
            self.assertEqual(await self.bot._sancionar(sub, accion, "u1", "c1", "motivo"), texto)
        sub.ban_user.assert_awaited_once_with("u1")
        sub.kick.assert_awaited_once_with("u1", "c1", True)
        sub.strike.assert_awaited_once_with("u1", time=1, title="Imagen explícita", reason="motivo")
        sub.warn.assert_awaited_once_with("u1", reason="motivo")

    async def test_si_falla_pide_revision_del_staff(self):
        sub = mock.AsyncMock()
        sub.kick.side_effect = Exception("sin permiso")
        with self.assertLogs("bot", level="WARNING"):
            texto = await self.bot._sancionar(sub, "expulsar", "u1", "c1", "motivo")
        self.assertEqual(texto, "no se pudo completar la expulsión; requiere revisión del staff")


if __name__ == "__main__":
    unittest.main()
