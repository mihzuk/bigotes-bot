import unittest
from unittest import mock

import zarpa

from bot import version
from bot.amino import eventos
from bot.funciones.staff import comandos as staff_comandos
from bot.nucleo.config import Config
from bot.nucleo.db import BaseDeDatos
from tests.ayudantes import SubClientDeMentira


class SubClientNovedades(SubClientDeMentira):
    def __init__(self):
        super().__init__()
        self.enviados = []

    async def send_message(self, chat_id, contenido, **opciones):
        self.enviados.append((chat_id, contenido))


class PruebasNovedadesBigotes(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        config = Config(email="", password="", device_id="0" * 82, comunidad_id="123")
        self.client = zarpa.AsyncClient(deviceId="0" * 82)
        self.sub = SubClientNovedades()
        self.client.get_community_client = lambda comId=None, aminoId=None: self.sub
        self.bigotes = eventos.registrar(self.client, config, self.db)
        self.bigotes.ajustes.de("123").poner("novedades-bigotes", "si")
        self.db.guardar_ajuste(staff_comandos.CLAVE_NOVEDADES_BIGOTES + "123", "chat-general")

    async def test_primer_uso_guarda_la_version_sin_anunciarla(self):
        with mock.patch("bot.amino.eventos.vigilante.blog_mod.novedades",
                        return_value=(version.VERSION, ["Un cambio"])):
            await self.bigotes.revisar_novedades_bigotes()
        self.assertEqual(self.sub.enviados, [])
        self.assertEqual(
            self.db.ajuste(staff_comandos.CLAVE_VERSION_NOVEDADES_BIGOTES + "123"),
            version.VERSION,
        )

    async def test_anuncia_una_vez_aunque_se_reinicie(self):
        clave_version = staff_comandos.CLAVE_VERSION_NOVEDADES_BIGOTES + "123"
        self.db.guardar_ajuste(clave_version, "versión anterior")
        cambios = [f"Cambio {i}" for i in range(7)]
        with mock.patch("bot.amino.eventos.vigilante.blog_mod.novedades",
                        return_value=(version.VERSION, cambios)):
            await self.bigotes.revisar_novedades_bigotes()

        self.assertEqual(len(self.sub.enviados), 1)
        chat, mensaje = self.sub.enviados[0]
        self.assertEqual(chat, "chat-general")
        self.assertEqual(mensaje.count("◆ Cambio"), 5)
        self.assertIn("Quedan", mensaje)
        self.assertIn("novedades y arreglos más", mensaje)
        self.assertEqual(self.db.ajuste(clave_version), version.VERSION)

        reiniciado = eventos.registrar(self.client, self.bigotes.config, self.db)
        reiniciado.turnos.olvidar("novedades_bigotes")
        with mock.patch("bot.amino.eventos.vigilante.blog_mod.novedades",
                        return_value=(version.VERSION, cambios)):
            await reiniciado.revisar_novedades_bigotes()
        self.assertEqual(len(self.sub.enviados), 1)

    async def test_si_falla_el_envio_no_marca_la_version_como_anunciada(self):
        clave_version = staff_comandos.CLAVE_VERSION_NOVEDADES_BIGOTES + "123"
        self.db.guardar_ajuste(clave_version, "versión anterior")

        async def fallar(*args, **kwargs):
            raise ConnectionError("sin conexión")

        self.sub.send_message = fallar
        with mock.patch("bot.amino.eventos.vigilante.blog_mod.novedades",
                        return_value=(version.VERSION, ["Un cambio"])):
            await self.bigotes.revisar_novedades_bigotes()
        self.assertEqual(self.db.ajuste(clave_version), "versión anterior")


if __name__ == "__main__":
    unittest.main()
