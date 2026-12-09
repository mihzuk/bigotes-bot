"""Pruebas: !botlog, el registro de mensajes borrados que se guarda unas horas."""

import unittest
from types import SimpleNamespace
from unittest import mock

import zarpa
from zarpa.objects.resp import Message

from bot import textos
from bot.amino import api, eventos
from bot.funciones.moderacion import botlog
from bot.funciones.moderacion import moderacion as moderacion_mod
from bot.nucleo.ajustes import Ajustes
from bot.nucleo.config import Config
from tests.ayudantes import (
    SubClientDeMentira,
    SubClientRanking,
    nueva_db,
    responder,
    tearDownModule,  # noqa: F401
    top,
)

COM = "123"


def guardar(db, message_id, chat="c", texto="hola", enviado=1000, autor="Alex"):
    botlog.guardar(db, COM, chat, message_id, "uid-" + autor, autor, texto, enviado)


class PruebasLogica(unittest.TestCase):
    def setUp(self):
        self.db = nueva_db()

    def test_horas_entre_1_y_24(self):
        self.assertEqual(botlog.horas(None), 24)
        self.assertEqual(botlog.horas("12"), 12)
        self.assertEqual(botlog.horas("0"), 1)
        self.assertEqual(botlog.horas("99"), 24)
        self.assertEqual(botlog.horas("mucho"), 24)

    def test_sin_texto_o_sin_id_no_guarda(self):
        guardar(self.db, "m1", texto="")
        guardar(self.db, None)
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 0))

    def test_corta_los_textos_largos(self):
        guardar(self.db, "m1", texto="x" * 2000)
        botlog.marcar(self.db, COM, "c", "m1", False, 2000)
        self.assertEqual(len(botlog.ultimos(self.db, COM, "c", 1)[0].texto), botlog.MAX_TEXTO)

    def test_marcar_lo_pasa_a_borrados_una_sola_vez(self):
        guardar(self.db, "m1")
        borrado = botlog.marcar(self.db, COM, "c", "m1", True, 2000)
        self.assertEqual((borrado.autor, borrado.texto, borrado.por_moderacion, borrado.borrado),
                         ("Alex", "hola", True, 2000))
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 1))
        self.assertIsNone(botlog.marcar(self.db, COM, "c", "m1", True, 2001))
        #un mensaje que no vio, o de otro chat
        guardar(self.db, "m2")
        self.assertIsNone(botlog.marcar(self.db, COM, "c", "desconocido", False, 2000))
        self.assertIsNone(botlog.marcar(self.db, COM, "otro", "m2", False, 2000))
        self.assertIsNone(botlog.marcar(self.db, COM, "c", None, False, 2000))

    def test_revisar_historial(self):
        guardar(self.db, "m1", autor="Alex")
        guardar(self.db, "m2", autor="Steve")
        guardar(self.db, "m3", autor="Caro")
        historial = [{"messageId": "m1", "type": 100}, {"messageId": "m2", "type": 0},
                     {"messageId": "m3", "type": 119}, {"messageId": "viejo", "type": 100}]
        nuevos = botlog.revisar_historial(self.db, COM, "c", historial, 2000)
        self.assertEqual([(b.autor, b.por_moderacion) for b in nuevos], [("Alex", False), ("Caro", True)])
        #la segunda vez ya no hay nada nuevo
        self.assertEqual(botlog.revisar_historial(self.db, COM, "c", historial, 2001), [])

    def test_avisos_pendientes(self):
        for i in range(3):
            guardar(self.db, f"m{i}")
            botlog.marcar(self.db, COM, "c", f"m{i}", False, 2000 + i)
        self.assertEqual(botlog.cuantos_sin_avisar(self.db, COM), 3)
        primeros = botlog.sin_avisar(self.db, COM, 2)
        self.assertEqual([b.message_id for b in primeros], ["m0", "m1"])
        botlog.marcar_avisados(self.db, COM, primeros)
        self.assertEqual([b.message_id for b in botlog.sin_avisar(self.db, COM)], ["m2"])

    def test_ultimos_del_chat_en_orden(self):
        for i, chat in enumerate(["c", "c", "otro", "c"]):
            guardar(self.db, f"m{i}", chat=chat, enviado=1000 + i)
            botlog.marcar(self.db, COM, chat, f"m{i}", False, 2000)
        self.assertEqual([b.message_id for b in botlog.ultimos(self.db, COM, "c", 2)], ["m1", "m3"])

    def test_chats_a_revisar_el_mas_reciente_primero(self):
        guardar(self.db, "m1", chat="a", enviado=1000)
        guardar(self.db, "m2", chat="b", enviado=3000)
        guardar(self.db, "m3", chat="a", enviado=2000)
        self.assertEqual(botlog.chats_a_revisar(self.db, COM), ["b", "a"])
        self.assertEqual(botlog.chats_a_revisar(self.db, COM, 1), ["b"])

    def test_limpiar_lo_caducado(self):
        hora = 3600
        guardar(self.db, "viejo", enviado=0)
        guardar(self.db, "nuevo", enviado=20 * hora)
        guardar(self.db, "borrado-viejo", enviado=0)
        botlog.marcar(self.db, COM, "c", "borrado-viejo", False, hora)
        botlog.limpiar(self.db, COM, 12, 24 * hora)
        self.assertEqual(botlog.chats_a_revisar(self.db, COM), ["c"])
        self.assertEqual(botlog.cuantos(self.db, COM), (1, 0))

    def test_avisos_caducados(self):
        hora = 3600
        botlog.apuntar_avisos(self.db, COM, "registro", ["a1", "a2"], 0)
        botlog.apuntar_avisos(self.db, COM, "registro", ["a3"], 20 * hora)
        botlog.apuntar_avisos(self.db, "150", "otro", ["b1"], 0)
        caducados = botlog.avisos_caducados(self.db, COM, 12, 24 * hora)
        self.assertEqual(caducados, [("registro", "a1"), ("registro", "a2")])
        self.assertEqual(botlog.avisos_caducados(self.db, COM, 12, 24 * hora, cantidad=1), [("registro", "a1")])
        botlog.olvidar_aviso(self.db, COM, "a1")
        self.assertEqual(botlog.avisos_caducados(self.db, COM, 12, 24 * hora), [("registro", "a2")])
        #al apagarlo se olvidan (los mensajes se quedan en el chat del staff)
        botlog.borrar_todo(self.db, COM)
        self.assertEqual(botlog.avisos_caducados(self.db, COM, 1, 100 * hora), [])
        self.assertEqual(botlog.avisos_caducados(self.db, "150", 12, 24 * hora), [("otro", "b1")])

    def test_olvidar_y_borrar_todo_por_comunidad(self):
        guardar(self.db, "m1", chat="privado")
        guardar(self.db, "m2", chat="grupo")
        botlog.marcar(self.db, COM, "grupo", "m2", False, 2000)
        botlog.guardar(self.db, "150", "otro", "m3", "u", "Alex", "hola", 1000)
        botlog.olvidar_chats(self.db, COM, ["privado"])
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 1))
        botlog.borrar_todo(self.db, COM)
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 0))
        self.assertEqual(botlog.cuantos(self.db, "150"), (1, 0))


class PruebasIdDeMensaje(unittest.TestCase):
    def test_lo_saca_de_la_respuesta_de_altamino(self):
        #lo que devuelve zarpa al enviar: AltAmino da el mensaje dentro de «message»
        self.assertEqual(api.id_de_mensaje(Message({"message": {"messageId": "m1"}})), "m1")
        self.assertEqual(api.id_de_mensaje(Message({"messageId": "m2"})), "m2")
        self.assertIsNone(api.id_de_mensaje(Message({})))
        self.assertIsNone(api.id_de_mensaje(None))


class PruebasComando(unittest.TestCase):
    def setUp(self):
        self.db = nueva_db()
        self.ajustes = Ajustes(self.db, com_id=COM)

    def botlog(self, texto, **datos):
        return top(texto, db=self.db, es_staff=True, ajustes=self.ajustes, chat_id="registro", **datos)

    def test_solo_staff(self):
        self.assertEqual(responder("!botlog aquí"), textos.SOLO_STAFF)

    def test_aqui_lo_enciende_en_este_chat(self):
        self.assertIn("24 horas", self.botlog("!botlog aquí"))
        self.assertTrue(self.ajustes.si("botlog"))
        self.assertEqual(moderacion_mod.chat_modlog(self.db, COM), "registro")

    def test_horas(self):
        self.assertEqual(self.botlog("!botlog horas 30"), textos.BOTLOG_HORAS_FORMATO)
        self.assertEqual(self.botlog("!botlog horas"), textos.BOTLOG_HORAS_FORMATO)
        guardar(self.db, "viejo", enviado=0)
        self.assertEqual(self.botlog("!botlog horas 12"), textos.BOTLOG_HORAS.format(horas=12))
        self.assertEqual(botlog.horas(self.ajustes.valor("botlog-horas")), 12)
        #lo que pasa de 12 horas ya no está
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 0))

    def test_apagar_borra_todo(self):
        self.botlog("!botlog aquí")
        guardar(self.db, "m1")
        self.assertEqual(self.botlog("!botlog apagar"), textos.BOTLOG_APAGADO)
        self.assertFalse(self.ajustes.si("botlog"))
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 0))

    def test_estado(self):
        self.assertIn("apagado", self.botlog("!botlog"))
        self.botlog("!botlog aquí")
        guardar(self.db, "m1")
        estado = self.botlog("!botlog")
        self.assertNotIn("apagado", estado)
        self.assertIn("24", estado)

    def test_uso(self):
        self.assertEqual(self.botlog("!botlog qué"), textos.BOTLOG_USO)

    def test_borrados_usa_lo_guardado(self):
        self.botlog("!botlog aquí")
        self.assertEqual(self.botlog("!borrados"), textos.BORRADOS_VACIO_BOTLOG.format(horas=24))
        guardar(self.db, "m1", chat="registro", texto="spam", autor="Caro")
        sub = SubClientRanking()
        sub.historial = [{"messageId": "m1", "type": 119}]
        respuesta = self.botlog("!borrados", sub_client=sub)
        self.assertIn("Caro" + textos.MARCA_MODERACION + " — spam", respuesta)


class PruebasRevision(unittest.IsolatedAsyncioTestCase):
    """La vuelta periódica de Bigotes: busca borrados en el historial y avisa en el registro."""

    def setUp(self):
        self.db = nueva_db()
        config = Config(email="", password="", device_id="0" * 82, comunidad_id=COM)
        client = zarpa.AsyncClient(deviceId="0" * 82)
        self.borrados_del_chat = []

        async def delete_message(chat_id, message_id):
            self.borrados_del_chat.append((chat_id, message_id))
            if message_id == "roto":
                raise ConnectionError("502")
        self.sub = SimpleNamespace(get_chat=mock.AsyncMock(return_value=SimpleNamespace(title="General")),
                                   delete_message=delete_message)
        client.get_community_client = lambda comId=None, aminoId=None: self.sub
        self.bigotes = eventos.registrar(client, config, self.db)
        self.enviados = []

        async def enviar(sub_client, chat_id, texto, *args, **opciones):
            self.enviados.append((chat_id, texto))
            return [f"aviso-{len(self.enviados)}"]
        self.bigotes.enviar = enviar
        self.chats = [{"threadId": "grupo"}]
        self.historial = {"grupo": [{"messageId": "m1", "type": 100}]}
        self.addCleanup(mock.patch.stopall)
        mock.patch("bot.amino.api.chats_del_bot", self.chats_del_bot).start()
        mock.patch("bot.amino.api.historial", self.leer_historial).start()

    async def chats_del_bot(self, sub_client, com_id, tipos=None):
        self.assertEqual(tipos, botlog.TIPOS_CHAT)
        return self.chats

    async def leer_historial(self, sub_client, com_id, chat_id, cantidad=100):
        return self.historial.get(chat_id, [])

    def encender(self):
        self.bigotes.ajustes.de(COM).poner("botlog", "si")
        moderacion_mod.poner_chat_modlog(self.db, COM, "registro")

    async def vuelta(self):
        self.bigotes.turnos.olvidar("botlog")
        await self.bigotes.revisar_botlog()

    def mensaje(self, message_id, chat="grupo", texto="algo feo"):
        msg = SimpleNamespace(chatId=chat, messageId=message_id, content=texto)
        autor = SimpleNamespace(userId="uid-alex", nickname="Alex")
        self.bigotes.guardar_en_botlog(COM, msg, autor)

    async def test_apagado_no_guarda_ni_avisa(self):
        self.mensaje("m1")
        await self.vuelta()
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 0))
        self.assertEqual(self.enviados, [])

    async def test_apagado_borra_lo_que_quedara(self):
        self.encender()
        self.mensaje("m1")
        self.bigotes.ajustes.de(COM).poner("botlog", "no")
        await self.vuelta()
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 0))

    async def test_avisa_de_los_borrados_una_vez(self):
        self.encender()
        self.mensaje("m1")
        self.mensaje("m2", texto="hola")
        await self.vuelta()
        self.assertEqual(len(self.enviados), 1)
        chat, texto = self.enviados[0]
        self.assertEqual(chat, "registro")
        self.assertIn("algo feo", texto)
        self.assertIn("General", texto)
        self.assertNotIn("hola", texto)
        await self.vuelta()
        self.assertEqual(len(self.enviados), 1)

    async def test_no_revisa_antes_de_tiempo(self):
        self.encender()
        self.mensaje("m1")
        await self.bigotes.revisar_botlog()
        self.mensaje("m3")
        self.historial["grupo"].append({"messageId": "m3", "type": 100})
        await self.bigotes.revisar_botlog()
        self.assertEqual(len(self.enviados), 1)

    async def test_al_acabarse_el_tiempo_se_borra_todo(self):
        #pasadas las horas del ajuste no queda nada: ni los mensajes ni los borrados ya avisados
        self.encender()
        self.bigotes.ajustes.de(COM).poner("botlog-horas", "12")
        self.mensaje("m1")
        self.mensaje("m2", texto="hola")
        await self.vuelta()
        self.assertEqual(botlog.cuantos(self.db, COM), (1, 1))
        dentro_de_13_horas = self.db.ahora() + 13 * 3600
        with mock.patch.object(self.db, "ahora", return_value=dentro_de_13_horas):
            await self.vuelta()
        self.assertEqual(botlog.cuantos(self.db, COM), (0, 0))

    async def test_al_acabarse_el_tiempo_borra_sus_avisos_del_chat(self):
        self.encender()
        self.mensaje("m1")
        await self.vuelta()
        await self.vuelta()
        self.assertEqual(self.borrados_del_chat, [])
        dentro_de_25_horas = self.db.ahora() + 25 * 3600
        with mock.patch.object(self.db, "ahora", return_value=dentro_de_25_horas):
            await self.vuelta()
        self.assertEqual(self.borrados_del_chat, [("registro", "aviso-1")])
        #y no lo vuelve a intentar
        with mock.patch.object(self.db, "ahora", return_value=dentro_de_25_horas):
            await self.vuelta()
        self.assertEqual(len(self.borrados_del_chat), 1)

    async def test_si_no_puede_borrar_el_aviso_lo_olvida_igual(self):
        self.encender()
        botlog.apuntar_avisos(self.db, COM, "registro", ["roto"], 0)
        await self.vuelta()
        self.assertEqual(self.borrados_del_chat, [("registro", "roto")])
        self.assertEqual(botlog.avisos_caducados(self.db, COM, 1, self.db.ahora()), [])

    async def test_enviar_devuelve_los_ids_de_lo_que_manda(self):
        from zarpa.objects.resp import Message
        mandados = []

        class SubClientQueContesta(SubClientDeMentira):
            async def send_message(self, chatId, message, replyId=None, mentionUserIds=None):
                mandados.append(message)
                #así contesta AltAmino: el mensaje va dentro de «message»
                return Message({"message": {"messageId": f"id-{len(mandados)}"}})
        del self.bigotes.enviar
        self.assertEqual(await self.bigotes.enviar(SubClientQueContesta(), "chat-1", "hola"), ["id-1"])

    async def test_olvida_los_chats_privados(self):
        self.encender()
        self.mensaje("p1", chat="privado")
        await self.vuelta()
        self.assertEqual(botlog.chats_a_revisar(self.db, COM), [])

    async def test_sin_registro_guarda_para_luego(self):
        self.bigotes.ajustes.de(COM).poner("botlog", "si")
        self.mensaje("m1")
        await self.vuelta()
        self.assertEqual(self.enviados, [])
        self.assertEqual(botlog.cuantos_sin_avisar(self.db, COM), 1)

    async def test_si_falla_el_envio_lo_intenta_otra_vez(self):
        self.encender()
        self.mensaje("m1")

        async def falla(*args, **opciones):
            raise ConnectionError("502")
        self.bigotes.enviar = falla
        await self.vuelta()
        self.assertEqual(botlog.cuantos_sin_avisar(self.db, COM), 1)

    async def test_muchos_borrados_van_en_varios_avisos(self):
        self.encender()
        total = botlog.POR_AVISO + 3
        for i in range(total):
            self.mensaje(f"n{i}")
        self.historial["grupo"] = [{"messageId": f"n{i}", "type": 100} for i in range(total)]
        await self.vuelta()
        self.assertIn("3", self.enviados[0][1])
        await self.vuelta()
        self.assertEqual(len(self.enviados), 2)
        self.assertEqual(botlog.cuantos_sin_avisar(self.db, COM), 0)

    async def test_si_altamino_no_da_los_chats_no_olvida_nada(self):
        self.encender()
        self.mensaje("m1")

        async def falla(*args, **opciones):
            raise ConnectionError("502")
        with mock.patch("bot.amino.api.chats_del_bot", falla):
            await self.vuelta()
        self.assertEqual(botlog.cuantos(self.db, COM), (1, 0))


if __name__ == "__main__":
    unittest.main()
