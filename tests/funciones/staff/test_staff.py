"""Pruebas: Staff, Mantenimiento."""

import asyncio
import time
import unittest
import unittest.mock as mock

from bot import comandos, textos
from bot.funciones.staff import comandos as staff_comandos
from bot.funciones.staff import textos as textos_staff
from tests.ayudantes import (
    AltAminoMantenimientoFalso,
    contexto,
    nueva_db,
    responder,
    tearDownModule,  # noqa: F401
)


class TestStaff(unittest.TestCase):
    def test_comando_de_staff_bloqueado_para_miembros(self):
        self.assertEqual(responder("!estado"), textos.SOLO_STAFF)

    def test_comando_de_staff_para_staff(self):
        respuesta = responder("!estado", es_staff=True, encendido_desde=time.time() - 3700,
                              comandos_respondidos=7)
        self.assertIn("1 h 1 min", respuesta)
        self.assertIn("7", respuesta)

    def test_la_ayuda_del_staff_incluye_sus_comandos(self):
        self.assertNotIn("!ayuda-staff", responder("!ayuda"))
        self.assertIn("!ayuda-staff", responder("!ayuda", es_staff=True))


class TestNovedadesBigotes(unittest.TestCase):
    def setUp(self):
        self.db = nueva_db()

    def c(self, texto, chat="chat-general", staff=True):
        return responder(texto, db=self.db, chat_id=chat, es_staff=staff)

    def test_solo_staff_y_chat_configurable(self):
        self.assertEqual(self.c("!novedades-bigotes aquí", staff=False), textos.SOLO_STAFF)
        self.assertEqual(self.c("!novedades-bigotes aquí"), textos_staff.NOVEDADES_BIGOTES_OK)
        self.assertEqual(self.db.ajuste(staff_comandos.CLAVE_NOVEDADES_BIGOTES + "123"), "chat-general")
        self.assertEqual(self.c("!novedades-bigotes", chat="otro-chat"),
                         textos_staff.NOVEDADES_BIGOTES_FORMATO)
        self.assertEqual(self.c("!novedades-bigotes", chat="chat-general"),
                         textos_staff.NOVEDADES_BIGOTES_AQUI)
        self.assertEqual(self.c("!novedades-bigotes no"), textos_staff.NOVEDADES_BIGOTES_QUITADAS)
        self.assertIsNone(self.db.ajuste(staff_comandos.CLAVE_NOVEDADES_BIGOTES + "123"))

    def test_anuncio_corto_indica_cuantas_quedan(self):
        mensaje = textos_staff.novedades_bigotes("1.2.3", [f"cambio {i}" for i in range(7)])
        self.assertIn("versión 1.2.3", mensaje)
        self.assertIn("Quedan 2 novedades y arreglos más", mensaje)
        self.assertEqual(mensaje.count("◆"), textos_staff.NOVEDADES_BIGOTES_MAX_CAMBIOS)


class TestMantenimiento(unittest.TestCase):
    def setUp(self):
        self.db = nueva_db()
        self.falso = AltAminoMantenimientoFalso()
        self.apagado = []
        pausa = mock.patch("bot.funciones.staff.mantenimiento.PAUSA_ENTRE_AVISOS", 0)
        pausa.start()
        self.addCleanup(pausa.stop)

    def irse(self, texto, staff=True, chat="chat-general", dueno=True):
        async def correr():
            ctx = contexto(db=self.db, es_staff=staff, es_dueno=dueno, chat_id=chat, bot_id="uid-bot",
                           sub_client=self.falso, enviar_a=self.falso.enviar_a,
                           apagar=lambda: self.apagado.append(True))
            with mock.patch("bot.funciones.staff.mantenimiento.ESPERA_APAGADO", 0):
                respuesta = comandos.responder(texto, ctx)
                if asyncio.iscoroutine(respuesta):
                    respuesta = await respuesta
                await asyncio.sleep(0.01)
            return respuesta

        return asyncio.run(correr())

    def test_solo_staff(self):
        self.assertEqual(self.irse("!mantenimiento", staff=False), textos.SOLO_STAFF)
        self.assertEqual(self.apagado, [])

    def test_staff_que_no_es_dueno_no_apaga(self):
        self.assertEqual(self.irse("!mantenimiento", dueno=False), textos.SOLO_DUENO)
        self.assertEqual(self.falso.enviados, [])
        self.assertEqual(self.apagado, [])

    def test_avisa_cambia_la_biografia_y_se_apaga(self):
        self.assertIsNone(self.irse("!mantenimiento nuevas funciones"))
        avisados = [chat for chat, _ in self.falso.enviados]
        self.assertEqual(avisados, ["chat-general", "chat-grupo"])
        self.assertIn("nuevas funciones", self.falso.enviados[0][1])
        self.assertTrue(self.falso.biografia.startswith("[CB]୨ ᴇɴ ᴍᴀɴᴛᴇɴɪᴍɪᴇɴᴛᴏ ୧\n[CI]nuevas funciones"))
        self.assertTrue(self.falso.biografia.endswith("¡Miau! Soy Bigotes"))
        self.assertEqual(self.apagado, [True])

    def test_desde_un_chat_privado_responde_ahi(self):
        self.assertEqual(self.irse("!mantenimiento", chat="chat-privado"),
                         textos.MANTENIMIENTO_OK.format(chats=2))

    def test_al_volver_deja_todo_como_estaba(self):
        from bot.funciones.staff import mantenimiento
        self.irse("!mantenimiento")
        self.falso.enviados.clear()
        asyncio.run(mantenimiento.volver(self.falso, self.db))
        self.assertEqual(self.falso.biografia, "¡Miau! Soy Bigotes")
        self.assertEqual([c for c, _ in self.falso.enviados], ["chat-general", "chat-grupo"])
        self.assertIn("He vuelto", self.falso.enviados[0][1])
        #la segunda vez ya no hay nada que hacer: un reinicio normal no avisa
        self.falso.enviados.clear()
        asyncio.run(mantenimiento.volver(self.falso, self.db))
        self.assertEqual(self.falso.enviados, [])

    def test_si_falla_no_se_apaga(self):
        self.falso.chats = None  #la lista de chats falla
        self.assertEqual(self.irse("!mantenimiento"), textos.MANTENIMIENTO_ERROR)
        self.assertEqual(self.apagado, [])


if __name__ == "__main__":
    unittest.main()
