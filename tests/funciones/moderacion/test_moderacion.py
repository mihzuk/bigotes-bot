"""Pruebas de la moderación automática: automod, anti-raid, historial y las listas del staff."""

import asyncio
import unittest
from types import SimpleNamespace

from bot import comandos, textos
from bot.funciones.moderacion import moderacion as m
from bot.funciones.moderacion import textos as textos_moderacion
from bot.nucleo.db import BaseDeDatos


class TestAutomod(unittest.TestCase):
    def test_aviso_de_imagen_menciona_que_el_filtro_no_es_perfecto(self):
        resultado = textos_moderacion.aviso_imagen_clasificada(
            "Fathi", "moderación", "msg-1", SimpleNamespace(etiqueta="NSFW", confianza=0.91))
        self.assertIn("no es fiable al 100%", resultado)
        self.assertIn("omitir imágenes", resultado)
        self.assertIn("marcar imágenes seguras", resultado)

    def test_normalizar(self):
        self.assertEqual(m.normalizar("H0LAAA Áh"), "hola ah")

    def test_palabras_aunque_las_disfracen(self):
        prohibidas = ["tonto", "cara de pan"]
        for texto in ("eres un tonto", "TONTOOO", "t0nt0!", "eres tóntó", "Tienes cara  de   pan"):
            self.assertIsNotNone(m.palabra_prohibida(texto, prohibidas), texto)
        #dentro de otra palabra, no
        for texto in ("tontería", "hola", "caramelo de panadería"):
            self.assertIsNone(m.palabra_prohibida(texto, prohibidas), texto)

    def test_enlaces(self):
        self.assertEqual(m.sitios_enlazados("mira https://www.Ejemplo.com/x y discord.gg/abc"),
                         ["ejemplo.com", "discord.gg"])
        #frases con punto y versiones no son enlaces
        self.assertEqual(m.sitios_enlazados("bueno.ya me voy, la 1.20.4 mola"), [])
        self.assertEqual(m.enlace_no_permitido("https://es.minecraft.wiki/w/Ajolote", []), None)
        self.assertEqual(m.enlace_no_permitido("https://youtu.be/abc", []), "youtu.be")
        self.assertIsNone(m.enlace_no_permitido("https://youtu.be/abc", ["youtu.be"]))

    def test_mayusculas(self):
        self.assertTrue(m.demasiadas_mayusculas("ESTO ES UN MENSAJE GRITANDO"))
        self.assertFalse(m.demasiadas_mayusculas("HOLA"))
        self.assertFalse(m.demasiadas_mayusculas("Esto es un mensaje normal con TNT"))

    def test_revisar_solo_los_filtros_activos(self):
        texto = "TONTO TONTO TONTO TONTO HTTPS://RARO.COM"
        todas = m.revisar(texto, 6, set(m.FILTROS), ["tonto"], [])
        self.assertEqual({f.filtro for f in todas}, {m.PALABRAS, m.ENLACES, m.MENCIONES, m.MAYUSCULAS})
        self.assertEqual(m.revisar(texto, 6, set(), ["tonto"], []), [])

    def test_flood(self):
        ahora = [1000.0]
        flood = m.Flood(reloj=lambda: ahora[0])
        #el mismo mensaje tres veces
        self.assertIsNone(flood.revisar("c", "u", "hola"))
        self.assertIsNone(flood.revisar("c", "u", "hola"))
        self.assertEqual(flood.revisar("c", "u", "HOLAAA").filtro, m.FLOOD)
        #muchos mensajes distintos en pocos segundos
        flood2 = m.Flood(reloj=lambda: ahora[0])
        faltas = [flood2.revisar("c", "u", f"mensaje {i}") for i in range(6)]
        self.assertIsNone(faltas[4])
        self.assertIsNotNone(faltas[5])
        #cada persona y cada chat por separado
        self.assertIsNone(flood2.revisar("c", "otra", "mensaje"))

    def test_no_avisa_dos_veces_seguidas(self):
        ahora = [0.0]
        avisados = m.Avisados(espera=300, reloj=lambda: ahora[0])
        self.assertTrue(avisados.permitir("123", "u", "flood"))
        self.assertFalse(avisados.permitir("123", "u", "flood"))
        self.assertTrue(avisados.permitir("123", "u", "palabras"))
        ahora[0] += 301
        self.assertTrue(avisados.permitir("123", "u", "flood"))

    def test_anti_raid(self):
        ahora = [0.0]
        raid = m.Raid(reloj=lambda: ahora[0])
        self.assertIsNone(raid.contar("123", 5, 8))
        self.assertEqual(raid.contar("123", 3, 8), 8)
        #ya avisó: no repite enseguida
        self.assertIsNone(raid.contar("123", 5, 8))
        #pasada la ventana, los de antes no cuentan
        ahora[0] += m.RAID_ESPERA + 1
        self.assertIsNone(raid.contar("123", 2, 8))

    def test_anti_raid_imagenes_exige_varias_cuentas_y_usa_ventana(self):
        ahora = [100.0]
        raid = m.RaidImagenes(reloj=lambda: ahora[0])
        self.assertIsNone(raid.contar("123", "chat-a", "u1", "m1", 3, 30, 2))
        self.assertIsNone(raid.contar("123", "chat-a", "u1", "m2", 3, 30, 2))
        resultado = raid.contar("123", "chat-a", "u2", "m3", 3, 30, 2)
        self.assertEqual(resultado, (3, 2, ["m1", "m2", "m3"], ["u1", "u2"]))
        self.assertIsNone(raid.contar("123", "chat-a", "u3", "m4", 3, 30, 2))
        ahora[0] += 31
        self.assertIsNone(raid.contar("123", "chat-a", "u3", "m5", 3, 30, 2))

    def test_anti_raid_imagenes_separa_comunidades_y_chats(self):
        raid = m.RaidImagenes(reloj=lambda: 100.0)
        self.assertIsNone(raid.contar("123", "chat-a", "u1", "m1", 2, 30, 2))
        self.assertIsNone(raid.contar("123", "chat-b", "u2", "m2", 2, 30, 2))
        self.assertIsNone(raid.contar("150", "chat-a", "u3", "m3", 2, 30, 2))
        self.assertEqual(raid.contar("123", "chat-a", "u4", "m4", 2, 30, 2),
                         (2, 2, ["m1", "m4"], ["u1", "u4"]))

    def test_ban_por_imagenes_exige_dos_mensajes_distintos_y_confianza_alta(self):
        ahora = [100.0]
        raid = m.RaidImagenes(reloj=lambda: ahora[0])
        self.assertEqual(raid.confirmar_imagen_nsfw("123", "u1", "m1", 0.998, "h1"), 0)
        self.assertEqual(raid.confirmar_imagen_nsfw("123", "u1", "m1", 0.999, "h1"), 1)
        #un evento repetido no da una segunda falta
        self.assertEqual(raid.confirmar_imagen_nsfw("123", "u1", "m1", 1.0, "h1"), 1)
        #el mismo archivo en otro mensaje tampoco confirma una amenaza independiente
        self.assertEqual(raid.confirmar_imagen_nsfw("123", "u1", "m1b", 1.0, "h1"), 1)
        #una comunidad distinta no comparte evidencia
        self.assertEqual(raid.confirmar_imagen_nsfw("150", "u1", "m2", 1.0, "h2"), 1)
        self.assertEqual(raid.confirmar_imagen_nsfw("123", "u1", "m2", 0.999, "h2"), 2)
        ahora[0] += 901
        self.assertEqual(raid.confirmar_imagen_nsfw("123", "u1", "m3", 1.0, "h3"), 1)

    def test_quitar_autores_de_staff_anula_o_recalcula_la_rafaga(self):
        ahora = [100.0]
        raid = m.RaidImagenes(reloj=lambda: ahora[0])
        raid.contar("123", "chat-a", "staff1", "m1", 3, 30, 2)
        raid.contar("123", "chat-a", "staff1", "m2", 3, 30, 2)
        self.assertEqual(
            raid.contar("123", "chat-a", "u2", "m3", 3, 30, 2),
            (3, 2, ["m1", "m2", "m3"], ["staff1", "u2"]),
        )
        #al excluir al staff ya no hay ráfaga ni queda bloqueada la espera
        self.assertIsNone(raid.quitar_autores("123", "chat-a", {"staff1"}, 3, 30, 2))
        raid.contar("123", "chat-a", "u3", "m4", 3, 30, 2)
        self.assertEqual(
            raid.contar("123", "chat-a", "u2", "m5", 3, 30, 2),
            (3, 2, ["m3", "m4", "m5"], ["u2", "u3"]),
        )


class TestListasYRegistro(unittest.TestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)

    def test_palabras(self):
        self.assertTrue(m.prohibir(self.db, "123", "  Cara   de PAN "))
        self.assertFalse(m.prohibir(self.db, "123", "cara de pan"))
        self.assertFalse(m.prohibir(self.db, "123", "123"))
        self.assertEqual(m.palabras_prohibidas(self.db, "123"), ["cara de pan"])
        self.assertEqual(m.palabras_prohibidas(self.db, "150"), [])
        self.assertTrue(m.permitir_palabra(self.db, "123", "cara de pan"))
        self.assertFalse(m.permitir_palabra(self.db, "123", "cara de pan"))

    def test_registro(self):
        m.apuntar(self.db, "123", "-", None, m.RAID, "9 personas nuevas")
        m.apuntar(self.db, "123", "uid-a", "Alex", m.AUTOMOD, "flood")
        m.apuntar(self.db, "123", "uid-a", "Alex", m.AUTOMOD, "palabra prohibida")
        self.assertEqual(m.cuentas(self.db, "123", "uid-a"), {m.AUTOMOD: 2})
        self.assertEqual([f["motivo"] for f in m.historial(self.db, "123", "uid-a")],
                         ["palabra prohibida", "flood"])
        self.assertEqual(len(m.ultimos(self.db, "123", m.RAID)), 1)


class TestComandos(unittest.TestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        self.enviados = []

        class Sub:
            async def get_chat(self, chat_id):
                return SimpleNamespace(title={"staff": "Staff", "general": "General"}.get(chat_id))

            async def get_user_info(self, user_id):
                return SimpleNamespace(nickname="Desconocido")

        self.sub = Sub()

    async def _enviar(self, chat_id, texto, menciones=None):
        self.enviados.append((chat_id, texto))

    def c(self, texto, staff=False, chat="general", **datos):
        ctx = comandos.Contexto(args=[], autor_id="uid-yo", autor_nick="Yo", com_id="123", db=self.db,
                                es_staff=staff, chat_id=chat, bot_id="uid-bot", sub_client=self.sub,
                                enviar_a=self._enviar, **datos)
        respuesta = comandos.responder(texto, ctx)
        return asyncio.run(respuesta) if asyncio.iscoroutine(respuesta) else respuesta

    def test_solo_staff(self):
        for comando in ("!modlog", "!historial @x", "!filtro", "!enlaces"):
            self.assertEqual(self.c(comando), textos.SOLO_STAFF, comando)

    def test_modlog(self):
        self.assertEqual(self.c("!modlog", staff=True), textos.MODLOG_NINGUNO)
        self.assertEqual(self.c("!modlog aquí", staff=True, chat="staff"), textos.MODLOG_PUESTO)
        self.assertIn("«Staff»", self.c("!modlog", staff=True))
        self.assertEqual(self.c("!modlog no", staff=True), textos.MODLOG_QUITADO)
        self.assertIsNone(m.chat_modlog(self.db, "123"))

    def test_historial(self):
        m.apuntar(self.db, "123", "uid-steve", "Steve", m.AUTOMOD, "flood: 6 mensajes en 10 s")
        m.apuntar(self.db, "123", "uid-steve", "Steve", m.AUTOMOD, "palabra prohibida: tonto")
        historial = self.c("!historial @Steve", staff=True, menciones=["uid-steve"])
        self.assertIn("[CU]Historial de Steve", historial)
        self.assertIn("Avisos del automod: 2", historial)
        self.assertLess(historial.index("palabra prohibida"), historial.index("flood"))

    def test_historial_limpio(self):
        self.assertEqual(self.c("!historial", staff=True), textos.HISTORIAL_FORMATO)
        self.assertEqual(self.c("!historial @x", staff=True, menciones=["uid-x"]),
                         textos.HISTORIAL_VACIO.format(nombre="Desconocido"))

    def test_filtro(self):
        self.assertEqual(self.c("!filtro", staff=True), textos.FILTRO_VACIO)
        self.assertEqual(self.c("!filtro añadir Cara de Pan", staff=True),
                         textos.FILTRO_ANADIDA.format(palabra="cara de pan"))
        self.assertEqual(self.c("!filtro añadir cara de pan", staff=True), textos.FILTRO_YA.format(palabra="cara de pan"))
        self.assertIn("cara de pan", self.c("!filtro", staff=True))
        self.assertEqual(self.c("!filtro quitar cara de pan", staff=True),
                         textos.FILTRO_QUITADA.format(palabra="cara de pan"))
        self.assertEqual(self.c("!filtro hola", staff=True), textos.FILTRO_FORMATO)

    def test_enlaces(self):
        self.assertIn("minecraft.wiki", self.c("!enlaces", staff=True))
        self.assertEqual(self.c("!enlaces permitir https://www.youtube.com/watch", staff=True),
                         textos.ENLACES_PERMITIDO.format(sitio="youtube.com"))
        self.assertEqual(self.c("!enlaces permitir youtube.com", staff=True), textos.ENLACES_YA.format(sitio="youtube.com"))
        self.assertEqual(self.c("!enlaces permitir hola", staff=True), textos.ENLACES_NO_ES_SITIO)
        self.assertEqual(self.c("!enlaces quitar youtube.com", staff=True),
                         textos.ENLACES_QUITADO.format(sitio="youtube.com"))
        self.assertEqual(self.c("!enlaces", staff=False), textos.SOLO_STAFF)


if __name__ == "__main__":
    unittest.main()


class TestEtapa2(unittest.TestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)

    def test_que_se_borra_y_que_saca_del_chat(self):
        self.assertTrue(m.hay_que_borrar([m.Falta(m.PALABRAS)]))
        self.assertFalse(m.hay_que_borrar([m.Falta(m.MAYUSCULAS)]))
        self.assertTrue(m.hay_que_expulsar([m.Falta(m.FLOOD)]))
        self.assertFalse(m.hay_que_expulsar([m.Falta(m.PALABRAS)]))

    def test_cuenta_nueva(self):
        ahora = 1_800_000_000
        import time as t
        hace = lambda dias: t.strftime("%Y-%m-%dT%H:%M:%SZ", t.gmtime(ahora - dias * 86400))  # noqa: E731
        self.assertTrue(m.es_cuenta_nueva(hace(1), ahora))
        self.assertFalse(m.es_cuenta_nueva(hace(10), ahora))
        self.assertFalse(m.es_cuenta_nueva(None, ahora))

    def test_chats_para_silenciar(self):
        #solo los públicos donde Bigotes es anfitrión o coanfitrión (ser curador no basta)
        chats = [{"threadId": f"p{i}", "type": 2, "latestActivityTime": f"2026-12-01T10:{i:02d}:00Z",
                  "extensions": {"coHost": ["uid-bot"]}} for i in range(25)]
        chats.append({"threadId": "suyo", "type": 2, "author": {"uid": "uid-bot"}, "latestActivityTime": "2026-12-01T11:00:00Z"})
        chats.append({"threadId": "ajeno", "type": 2, "author": {"uid": "otro"}, "latestActivityTime": "2026-12-01T12:00:00Z"})
        chats.append({"threadId": "privado", "type": 0, "author": {"uid": "uid-bot"}, "latestActivityTime": "2026-12-01T23:00:00Z"})
        elegidos = m.chats_para_silenciar(chats, "uid-bot")
        self.assertEqual(len(elegidos), m.RAID_MAX_CHATS)
        self.assertEqual(elegidos[0], "suyo")
        for fuera in ("ajeno", "privado"):
            self.assertNotIn(fuera, elegidos)
        self.assertEqual(m.chats_para_silenciar(chats, None), [])

    def test_silencios_guardados(self):
        m.silenciar(self.db, "123", "chat-a", 100)
        m.silenciar(self.db, "123", "chat-b", 500)
        self.assertEqual(m.silencios_vencidos(self.db, 200), [("123", "chat-a")])
        m.quitar_silencio(self.db, "123", "chat-a")
        self.assertEqual(m.silencios_vencidos(self.db, 1000), [("123", "chat-b")])
