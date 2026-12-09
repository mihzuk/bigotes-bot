"""Que Bigotes vuelva a iniciar sesión solo cuando la de AltAmino caduca o deja de responder."""

import time
import unittest
import unittest.mock as mock

from zarpa.utils import exceptions

from bot.amino import api
from bot.amino.eventos import constantes as c
from bot.nucleo.config import Config
from bot.nucleo.db import BaseDeDatos
from main import crear_cliente


class TestSesion(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        config = Config(email="bot@ejemplo.com", password="clave", device_id="0" * 82, comunidad_id="")
        client = crear_cliente(config, self.db)
        self.bot = client.handlers["on_text_message"][0].__self__
        self.comprobar = self.parchear("comprobar_sesion")
        self.entrar = self.parchear("entrar")

    def parchear(self, nombre):
        parche = mock.patch.object(api, nombre, new=mock.AsyncMock())
        self.addCleanup(parche.stop)
        return parche.start()

    def toca_revisar(self, horas_desde_login=0.0):
        ahora = time.monotonic()
        self.bot.ultima_revision_sesion[0] = ahora - c.INTERVALO_SESION
        self.bot.ultimo_login[0] = ahora - horas_desde_login * 3600

    async def test_no_comprueba_antes_de_tiempo(self):
        await self.bot.revisar_sesion()
        self.comprobar.assert_not_awaited()
        self.entrar.assert_not_awaited()

    async def test_con_la_sesion_buena_no_vuelve_a_entrar(self):
        self.toca_revisar()
        self.bot.fallos_sesion[0] = 2
        await self.bot.revisar_sesion()
        self.comprobar.assert_awaited_once()
        self.entrar.assert_not_awaited()
        self.assertEqual(self.bot.fallos_sesion[0], 0)

    async def test_si_caduca_vuelve_a_entrar_con_la_cuenta_del_env(self):
        self.toca_revisar()
        self.comprobar.side_effect = exceptions.InvalidSession("caducada")
        antes = self.bot.ultimo_login[0]
        with self.assertLogs("bot", level="INFO") as avisos:
            await self.bot.revisar_sesion()
        self.entrar.assert_awaited_once_with(self.bot.client, "bot@ejemplo.com", "clave")
        self.assertGreater(self.bot.ultimo_login[0], antes)
        self.assertIn("Sesión renovada", avisos.output[-1])

    async def test_la_renueva_cada_poco_aunque_siga_valiendo(self):
        self.toca_revisar(horas_desde_login=c.RENOVAR_SESION / 3600)
        with self.assertLogs("bot", level="INFO"):
            await self.bot.revisar_sesion()
        self.comprobar.assert_not_awaited()
        self.entrar.assert_awaited_once()

    async def test_un_corte_de_red_no_cuenta_como_fallo(self):
        self.toca_revisar()
        self.comprobar.side_effect = exceptions.ConnectionFailed("sin red")
        await self.bot.revisar_sesion()
        self.entrar.assert_not_awaited()
        self.assertEqual(self.bot.fallos_sesion[0], 0)

    async def test_vuelve_a_entrar_tras_varias_respuestas_raras_seguidas(self):
        #como las páginas HTML que da AltAmino en vez de JSON
        self.comprobar.side_effect = Exception("Attempt to decode JSON with unexpected mimetype: text/html")
        with self.assertLogs("bot", level="WARNING"):
            for _ in range(c.FALLOS_SESION - 1):
                self.toca_revisar()
                await self.bot.revisar_sesion()
            self.entrar.assert_not_awaited()
            self.toca_revisar()
            await self.bot.revisar_sesion()
        self.entrar.assert_awaited_once()
        self.assertEqual(self.bot.fallos_sesion[0], 0)

    async def test_si_no_puede_entrar_lo_reintenta_en_la_siguiente_revision(self):
        self.toca_revisar()
        self.comprobar.side_effect = exceptions.InvalidSession("caducada")
        self.entrar.side_effect = exceptions.TooManyRequests("espera")
        with self.assertLogs("bot", level="ERROR"):
            await self.bot.revisar_sesion()
        self.entrar.side_effect = None
        self.toca_revisar()
        with self.assertLogs("bot", level="INFO"):
            await self.bot.revisar_sesion()
        self.assertEqual(self.entrar.await_count, 2)



class TestApiSesion(unittest.IsolatedAsyncioTestCase):
    async def test_entrar_reconecta_el_websocket_con_la_sesion_nueva(self):
        client = mock.AsyncMock()
        await api.entrar(client, "a@b.c", "x")
        client.login.assert_awaited_once_with("a@b.c", "x")
        client.reconnect.assert_awaited_once()
        await api.comprobar_sesion(client)
        client.get_account_info.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
