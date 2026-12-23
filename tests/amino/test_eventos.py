"""Pruebas sin conexión: simulan mensajes del websocket y capturan las respuestas.

Necesitan zarpa instalado (pip install -r requirements.txt).
"""

import asyncio
import base64
import itertools
import time
import unicodedata
import unittest
import unittest.mock as mock
from datetime import UTC, datetime

from zarpa.utils import exceptions

from bot import textos
from bot.dibujo.estilo import mencion
from bot.dibujo.estilo import vestir as v
from bot.funciones.comunidad import equipo, ranking
from bot.funciones.moderacion.imagenes import ResultadoImagen
from bot.funciones.voz import comandos as voz_comandos
from bot.nucleo.ajustes import Ajustes
from bot.nucleo.config import Config
from bot.nucleo.db import BaseDeDatos
from main import crear_cliente, iniciar_sesion
from tests.ayudantes import SubClientDeMentira

UID_BOT = "uid-del-bot"


class RespuestaJson:
    def __init__(self, datos):
        self._datos = datos

    async def json(self):
        return self._datos


async def sin_fotos(enlaces):
    """En las pruebas no se descarga nada de internet: todas las fotos faltan."""
    return [None] * len(enlaces)


async def esperar_imagenes(client) -> None:
    """Espera a que terminen las tareas en segundo plano de moderación de imágenes."""
    manejador = client.handlers["on_image_message"][0]
    await manejador.__self__.esperar_tareas_imagenes()

#primera línea del informe de !estado
INFORME = textos.ESTADO.split("\n")[0]


class SubClientFalso(SubClientDeMentira):
    def __init__(self):
        super().__init__()
        self.enviados = []
        #roles que devuelve get_user_info, por si el mensaje no trae el rol
        self.roles = {}
        #nivel, reputación... que devuelve get_user_info
        self.perfiles = {}
        #lo que devuelve el ranking de AltAmino
        self.ranking = []
        #los mensajes que devuelve el historial del chat
        self.historial = []
        self.req = self
        self.consultas = []
        self.comId = 123
        #mensajes con imagen que manda el bot directamente al servidor
        self.imagenes = []
        self.falla_imagen = False
        #miembros recientes de la comunidad y comentarios que deja el bot en los muros
        self.recientes = []
        self.comentarios = []
        #los comentarios del muro de Bigotes, del más nuevo al más antiguo
        self.muro = []
        #los comentarios del muro de otras personas: {uid: [comentarios]}
        self.muros = {}
        #chats privados abiertos por el bot: {"para", "mensaje"}
        self.privados = []
        #todas las peticiones directas: (método, ruta, datos)
        self.peticiones = []

    async def make_async_request(self, metodo, ruta, datos_enviados=None, **opciones):
        self.peticiones.append((metodo, ruta, datos_enviados))
        if metodo == "POST" and ruta.endswith("/comment"):
            self.comentarios.append({"ruta": ruta, **datos_enviados})
        if metodo == "POST" and ruta.endswith("/s/chat/thread"):
            #abrir un chat privado: el primer mensaje va dentro
            uid = datos_enviados["inviteeUids"][0]
            self.privados.append({"para": uid, "mensaje": datos_enviados["initialMessageContent"]})
            return RespuestaJson({"thread": {"threadId": f"privado-{uid}"}})
        if metodo == "GET" and "/comment?" in ruta:
            #el muro de cada persona; el de Bigotes es self.muro
            for uid, comentarios in self.muros.items():
                if f"/user-profile/{uid}/comment?" in ruta:
                    return RespuestaJson({"commentList": comentarios})
            return RespuestaJson({"commentList": self.muro})
        if "type=recent" in ruta:
            return RespuestaJson({"userProfileList": self.recientes})
        if metodo == "POST" and ruta.endswith("/message"):
            if self.falla_imagen:
                raise ConnectionError("502")
            self.imagenes.append({"ruta": ruta, **datos_enviados})
        datos = {"messageList": self.historial} if "/message" in ruta else {"userProfileList": self.ranking}

        class Respuesta:
            async def json(self):
                return datos

        return Respuesta()

    async def get_user_info(self, userId):
        from zarpa.objects.resp import UserProfile
        self.consultas.append(userId)
        datos = {"uid": userId, "role": self.roles.get(userId, 0)}
        datos.update(self.perfiles.get(userId, {}))
        return UserProfile(datos)

    async def send_message(self, chatId, message, replyId=None, mentionUserIds=None):
        self.enviados.append({"chatId": chatId, "mensaje": message, "replyId": replyId,
                              "menciones": mentionUserIds})


#cada mensaje de prueba lleva su propio ID, porque el bot ignora los repetidos
_IDS = itertools.count(1)


def evento(texto="", tipo=0, autor="uid-usuario", nick="Steve", comId=123, chat="chat-1",
           rol=None, menciones=(), nivel=None, message_id=None, reply=None, media_type=0,
           media_value=None):
    message_id = message_id or f"msg-auto-{next(_IDS)}"
    autor_datos = {"uid": autor, "nickname": nick}
    if nivel is not None:
        autor_datos["level"] = nivel
    if rol is not None:
        autor_datos["role"] = rol
    mensaje = {"type": tipo, "mediaType": media_type, "content": texto, "threadId": chat,
               "messageId": message_id, "author": autor_datos}
    if media_value is not None:
        mensaje["mediaValue"] = media_value
    if menciones:
        mensaje["extensions"] = {"mentionedArray": [{"uid": m} for m in menciones]}
    if reply is not None:
        mensaje["replyMessage"] = reply
    return {"t": 1000, "o": {"ndcId": comId, "chatMessage": mensaje}}


class TestEventos(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        ranking.olvidar()
        equipo.olvidar()

    def preparar(self, comunidad_id="", espera=3.0, staff_ids=frozenset(), formato=True,
                 tarjetas=False, despedida=False, ia_clave=""):
        config = Config(email="", password="", device_id="0" * 82, comunidad_id=comunidad_id,
                        espera_comandos=espera, staff_ids=staff_ids, formato=formato,
                        tarjetas=tarjetas, despedida=despedida, ia_clave=ia_clave)
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        client = crear_cliente(config, self.db)
        client.set_userId(UID_BOT)
        #las comunidades de la cuenta (para el check-in en todas): ninguna más, sin ir a la red
        client.get_joined_communities = mock.AsyncMock(return_value=[])
        #estas pruebas son las de Minecraft ES: su tema, para todas las comunidades
        Ajustes(self.db).poner("tema", "minecraft")
        sub = SubClientFalso()
        client.get_community_client = lambda comId=None, aminoId=None: sub
        return client, sub

    async def test_responde_comando_citando_el_mensaje(self):
        client, sub = self.preparar()
        await client.call(evento("!ayuda", message_id="msg-1"))
        self.assertEqual(len(sub.enviados), 1)
        self.assertEqual(sub.enviados[0]["mensaje"], v(textos.AYUDA))
        self.assertEqual(sub.enviados[0]["replyId"], "msg-1")
        self.assertEqual(sub.enviados[0]["chatId"], "chat-1")

    async def test_sin_formato_quita_los_codigos(self):
        client, sub = self.preparar(formato=False)
        await client.call(evento("!ayuda"))
        mensaje = sub.enviados[0]["mensaje"]
        self.assertNotIn("[C", mensaje)
        self.assertIn("!ayuda-juegos", mensaje)

    async def test_ignora_texto_normal(self):
        client, sub = self.preparar()
        await client.call(evento("hola a todos"))
        self.assertEqual(sub.enviados, [])

    async def test_imagen_sin_configuracion_no_activa_moderacion(self):
        client, sub = self.preparar()
        with mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                        new=mock.AsyncMock()) as clasificar:
            await client.call(evento(autor="u1", message_id="img-1", media_type=100))
            await client.call(evento(autor="u2", message_id="img-2", media_type=100))
        clasificar.assert_not_awaited()
        self.assertEqual(sub.enviados, [])

    async def test_clasificador_de_imagenes_solo_alarma_y_guarda_metadatos(self):
        client, sub = self.preparar()
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-clasificar", "si")
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-borrar", "si")
        self.db.guardar_ajuste("config:123:anti-raid-silencio", "si")
        self.db.guardar_ajuste("modlog_chat:123", "staff")
        resultado = ResultadoImagen("NSFW", 0.93)
        with (
            mock.patch("bot.amino.eventos.moderacion.fotos.descargar_imagen_moderacion",
                       new=mock.AsyncMock(return_value=b"imagen")) as descargar,
            mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                       new=mock.AsyncMock(return_value=resultado)) as clasificar,
            mock.patch("bot.amino.eventos.moderacion.Moderacion.titulo_de_chat",
                       new=mock.AsyncMock(return_value="General")),
        ):
            await client.call(evento(autor="u1", message_id="img-1", media_type=100,
                                     media_value="https://cdn.altamino.top/img-1"))
            await esperar_imagenes(client)
        descargar.assert_awaited_once_with("https://cdn.altamino.top/img-1")
        clasificar.assert_awaited_once_with(b"imagen")
        self.assertEqual(len(sub.enviados), 1)
        self.assertIn("NSFW", sub.enviados[0]["mensaje"])
        self.assertIn("img-1", sub.enviados[0]["mensaje"])
        filas = self.db.filas("SELECT tipo, motivo, texto FROM moderacion WHERE user_id = ?", ("u1",))
        self.assertEqual(filas[0]["tipo"], "imagen")
        self.assertIn("NSFW (93%)", filas[0]["motivo"])
        self.assertIsNone(filas[0]["texto"])

    async def test_acciones_automaticas_de_imagen_usan_las_acciones_nativas_de_altamino(self):
        casos = (
            ("advertir", 0.93, "/s/notice", "warning"),
            ("strike", 0.98, "/s/notice", "strike"),
            ("expulsar", 0.996, "/s/chat/thread/chat-1/member/u1", None),
        )
        for accion, confianza, ruta_esperada, tipo_aviso in casos:
            with self.subTest(accion=accion):
                client, sub = self.preparar()
                self.db.guardar_ajuste("config:123:anti-raid-imagenes-clasificar", "si")
                self.db.guardar_ajuste("config:123:anti-raid-imagenes-accion", accion)
                self.db.guardar_ajuste("modlog_chat:123", "staff")
                with (
                    mock.patch("bot.amino.eventos.moderacion.fotos.descargar_imagen_moderacion",
                               new=mock.AsyncMock(return_value=b"imagen")),
                    mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                               new=mock.AsyncMock(return_value=ResultadoImagen("NSFW", confianza))),
                    mock.patch("bot.amino.eventos.moderacion.Moderacion.titulo_de_chat",
                               new=mock.AsyncMock(return_value="General")),
                ):
                    await client.call(evento(autor="u1", message_id=f"{accion}-img", media_type=100))
                    await esperar_imagenes(client)
                peticion = next((p for p in sub.peticiones if ruta_esperada in p[1]), None)
                self.assertIsNotNone(peticion, (accion, sub.peticiones))
                if tipo_aviso:
                    self.assertEqual(peticion[2]["noticeType"], 7 if tipo_aviso == "warning" else 4)

    async def test_borrar_imagen_informa_si_falla_sin_mentir_al_staff(self):
        client, sub = self.preparar()
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-clasificar", "si")
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-accion", "borrar")
        self.db.guardar_ajuste("modlog_chat:123", "staff")
        with (
            mock.patch("bot.amino.eventos.moderacion.fotos.descargar_imagen_moderacion",
                       new=mock.AsyncMock(return_value=b"imagen")),
            mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                       new=mock.AsyncMock(return_value=ResultadoImagen("NSFW", 0.88))),
            mock.patch("bot.amino.eventos.moderacion.api.borrar_mensaje",
                       new=mock.AsyncMock(side_effect=RuntimeError("ActionNotAllowed"))),
            mock.patch("bot.amino.eventos.moderacion.Moderacion.titulo_de_chat",
                       new=mock.AsyncMock(return_value="General")),
        ):
            await client.call(evento(autor="u1", message_id="del-fail", media_type=100))
            await esperar_imagenes(client)
        self.assertEqual(len(sub.enviados), 1)
        aviso = sub.enviados[0]["mensaje"]
        self.assertIn("no pude borrar el mensaje", aviso)
        self.assertNotIn("Acción automática: mensaje borrado", aviso)

    async def test_ban_automatico_exige_dos_imagenes_de_confianza_muy_alta(self):
        client, sub = self.preparar()
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-clasificar", "si")
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-accion", "banear")
        self.db.guardar_ajuste("modlog_chat:123", "staff")
        with (
            mock.patch("bot.amino.eventos.moderacion.fotos.descargar_imagen_moderacion",
                       new=mock.AsyncMock(side_effect=[b"imagen-1", b"imagen-1", b"imagen-2"])),
            mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                       new=mock.AsyncMock(return_value=ResultadoImagen("NSFW", 0.9995))),
            mock.patch("bot.amino.eventos.moderacion.Moderacion.titulo_de_chat",
                       new=mock.AsyncMock(return_value="General")),
        ):
            await client.call(evento(autor="u1", message_id="nsfw-1", media_type=100))
            await esperar_imagenes(client)
            #la 1ª imagen ya se borra del chat aunque falte la 2ª para banear
            self.assertTrue(any(ruta.endswith("/message/nsfw-1/admin") for _, ruta, _ in sub.peticiones))
            self.assertFalse(any("/ban" in ruta for _, ruta, _ in sub.peticiones))
            await client.call(evento(autor="u1", message_id="nsfw-2", media_type=100))
            await esperar_imagenes(client)
            self.assertFalse(any("/ban" in ruta for _, ruta, _ in sub.peticiones))
            await client.call(evento(autor="u1", message_id="nsfw-3", media_type=100))
            await esperar_imagenes(client)
        self.assertTrue(any(ruta.endswith("/user-profile/u1/ban") for _, ruta, _ in sub.peticiones))

    async def test_no_hay_castigo_ni_aviso_a_staff_aunque_falte_el_rol_en_el_evento(self):
        for accion in ("avisar", "banear"):
            with self.subTest(accion=accion):
                client, sub = self.preparar()
                self.db.guardar_ajuste("config:123:anti-raid-imagenes-clasificar", "si")
                self.db.guardar_ajuste("config:123:anti-raid-imagenes-accion", accion)
                self.db.guardar_ajuste("modlog_chat:123", "staff")
                sub.roles["u1"] = 100
                with (
                    mock.patch("bot.amino.eventos.moderacion.fotos.descargar_imagen_moderacion",
                               new=mock.AsyncMock(return_value=b"imagen")),
                    mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                               new=mock.AsyncMock(return_value=ResultadoImagen("NSFW", 1.0))),
                    mock.patch("bot.amino.eventos.moderacion.Moderacion.titulo_de_chat",
                               new=mock.AsyncMock(return_value="General")),
                ):
                    await client.call(evento(autor="u1", message_id="staff-nsfw-1", media_type=100))
                    await client.call(evento(autor="u1", message_id="staff-nsfw-2", media_type=100))
                    await esperar_imagenes(client)
                self.assertEqual(sub.enviados, [])
                self.assertFalse(any("/ban" in ruta or "/admin" in ruta for _, ruta, _ in sub.peticiones))
                self.assertEqual(self.db.filas("SELECT * FROM moderacion WHERE user_id = ?", ("u1",)), [])

    async def test_no_banea_ni_borra_si_altamino_no_deja_verificar_el_rol(self):
        client, sub = self.preparar()
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-clasificar", "si")
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-accion", "banear")
        self.db.guardar_ajuste("modlog_chat:123", "staff")
        sub.get_user_info = mock.AsyncMock(side_effect=ConnectionError("502"))
        with (
            mock.patch("bot.amino.eventos.moderacion.fotos.descargar_imagen_moderacion",
                       new=mock.AsyncMock(side_effect=[b"imagen-1", b"imagen-2"])),
            mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                       new=mock.AsyncMock(return_value=ResultadoImagen("NSFW", 1.0))),
            mock.patch("bot.amino.eventos.moderacion.Moderacion.titulo_de_chat",
                       new=mock.AsyncMock(return_value="General")),
        ):
            await client.call(evento(autor="u1", message_id="unknown-role-1", media_type=100))
            await client.call(evento(autor="u1", message_id="unknown-role-2", media_type=100))
            await esperar_imagenes(client)
        self.assertFalse(any("/ban" in ruta or "/admin" in ruta for _, ruta, _ in sub.peticiones))
        self.assertIn("no pude verificar el rol", sub.enviados[-1]["mensaje"])

    async def test_clasificador_no_bloquea_el_websocket_ni_la_deteccion_de_rafagas(self):
        client, sub = self.preparar()
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-clasificar", "si")
        self.db.guardar_ajuste("config:123:anti-raid-imagenes", "si")
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-limite", "2")
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-segundos", "30")
        self.db.guardar_ajuste("config:123:anti-raid-imagenes-autores", "2")
        self.db.guardar_ajuste("modlog_chat:123", "staff")
        listo = asyncio.Event()

        async def clasificador_lento(_contenido):
            await listo.wait()
            return None

        with (
            mock.patch("bot.amino.eventos.moderacion.fotos.descargar_imagen_moderacion",
                       new=mock.AsyncMock(return_value=b"imagen")),
            mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                       side_effect=clasificador_lento),
            mock.patch("bot.amino.eventos.moderacion.api.datos_chat",
                       new=mock.AsyncMock(return_value={"type": 2, "title": "General"})),
        ):
            #el handler vuelve enseguida aunque el clasificador siga esperando
            await asyncio.wait_for(
                client.call(evento(autor="u1", message_id="slow-1", media_type=100, rol=0)),
                timeout=0.5,
            )
            await asyncio.wait_for(
                client.call(evento(autor="u2", message_id="slow-2", media_type=100, rol=0)),
                timeout=0.5,
            )
            listo.set()
            await esperar_imagenes(client)
        self.assertEqual(len(sub.enviados), 1)
        self.assertIn("ráfaga", sub.enviados[0]["mensaje"].lower())

    async def test_rafaga_de_imagenes_avisa_borra_y_pausa_si_se_configura(self):
        client, sub = self.preparar()
        for clave, valor in {
            "anti-raid-imagenes": "si",
            "anti-raid-imagenes-limite": "3",
            "anti-raid-imagenes-segundos": "30",
            "anti-raid-imagenes-autores": "2",
            "anti-raid-imagenes-borrar": "si",
            "anti-raid-silencio": "si",
            "modlog_chat:123": "staff",
        }.items():
            self.db.guardar_ajuste(f"config:123:{clave}" if clave != "modlog_chat:123" else clave, valor)
        chat = {"type": 2, "title": "General", "author": {"uid": UID_BOT}, "extensions": {}}
        with (
            mock.patch("bot.amino.eventos.moderacion.api.datos_chat", new=mock.AsyncMock(return_value=chat)),
            mock.patch("bot.amino.eventos.moderacion.api.solo_lectura", new=mock.AsyncMock()) as solo_lectura,
            mock.patch("bot.amino.eventos.moderacion.api.borrar_mensaje", new=mock.AsyncMock()) as borrar,
        ):
            for uid, message_id in (("u1", "img-1"), ("u2", "img-2"), ("u1", "img-3")):
                await client.call(evento(autor=uid, message_id=message_id, media_type=100))
            await client.call(evento(autor="u3", message_id="img-4", media_type=100))
            await esperar_imagenes(client)

        self.assertEqual(borrar.await_count, 3)
        solo_lectura.assert_awaited_once_with(sub, "123", "chat-1", True)
        self.assertEqual(len(sub.enviados), 2)
        self.assertIn("ráfaga", sub.enviados[-1]["mensaje"].lower())
        self.assertIn("u1", sub.enviados[-1]["mensaje"])
        self.assertIn("u2", sub.enviados[-1]["mensaje"])

    async def test_rafaga_ignora_staff_sin_rol_en_el_evento_y_corta_si_falta_permiso(self):
        client, sub = self.preparar()
        for clave, valor in {
            "anti-raid-imagenes": "si",
            "anti-raid-imagenes-limite": "3",
            "anti-raid-imagenes-segundos": "30",
            "anti-raid-imagenes-autores": "2",
            "anti-raid-imagenes-borrar": "si",
            "modlog_chat:123": "staff",
        }.items():
            self.db.guardar_ajuste(f"config:123:{clave}" if clave != "modlog_chat:123" else clave, valor)
        sub.roles["staff1"] = 100
        with mock.patch("bot.amino.eventos.moderacion.api.borrar_mensaje", new=mock.AsyncMock()) as borrar:
            for uid, mid in (("staff1", "s1"), ("staff1", "s2"), ("u1", "m1")):
                await client.call(evento(autor=uid, message_id=mid, media_type=100))
            await esperar_imagenes(client)
        borrar.assert_not_awaited()
        self.assertEqual(sub.enviados, [])

        #si Bigotes no tiene permiso de curador, no repite 50 borrados fallidos
        with (
            mock.patch("bot.amino.eventos.moderacion.api.datos_chat",
                       new=mock.AsyncMock(return_value={"type": 2, "title": "General"})),
            mock.patch("bot.amino.eventos.moderacion.api.borrar_mensaje",
                       new=mock.AsyncMock(side_effect=RuntimeError("ActionNotAllowed"))) as borrar_fallo,
        ):
            for uid, mid in (("u2", "m2"), ("u3", "m3")):
                await client.call(evento(autor=uid, message_id=mid, media_type=100, rol=0))
            await esperar_imagenes(client)
        self.assertEqual(borrar_fallo.await_count, 1)

    async def test_ignora_sus_propios_mensajes(self):
        client, sub = self.preparar()
        await client.call(evento("!ayuda", autor=UID_BOT))
        self.assertEqual(sub.enviados, [])
        #y tampoco se cuenta a sí mismo
        self.assertIsNone(self.db.usuario("123", UID_BOT))

    async def test_la_ia_contesta_si_la_mencionan(self):
        recibidas = []

        async def falso(url, cabeceras, cuerpo):
            recibidas.append(cuerpo)
            return 200, {"choices": [{"message": {"content": "Miau, hola."}}]}

        with mock.patch("bot.funciones.utilidades.ia._pedir_http", falso):
            client, sub = self.preparar()
        #apagada: no contesta a la mención
        await client.call(evento("‎‏@Bigotes ‌‬‭ hola", menciones=[UID_BOT]))
        self.assertEqual(sub.enviados, [])
        self.db.guardar_ajuste("config:ia", "si")
        await client.call(evento("‎‏@Bigotes ‌‬‭ hola", menciones=[UID_BOT]))
        #sin clave avisa de que falta
        self.assertIn("Mi IA está encendida", sub.enviados[-1]["mensaje"])
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-usuario"])
        #el nombre escrito como texto también activa la IA, aunque Amino no mande una etiqueta
        await client.call(evento("@Bigotes Bot hola"))
        self.assertIn("Mi IA está encendida", sub.enviados[-1]["mensaje"])
        with mock.patch("bot.funciones.utilidades.ia._pedir_http", falso):
            client, sub = self.preparar(ia_clave="clave")
        self.db.guardar_ajuste("config:ia", "si")
        await client.call(evento("‎‏@Bigotes ‌‬‭ qué tal", menciones=[UID_BOT]))
        self.assertIn("Miau, hola.", sub.enviados[-1]["mensaje"])
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-usuario"])
        self.assertEqual(recibidas[-1]["messages"][-1]["content"], "Steve: qué tal")
        await client.call(evento("@Bigotes Bot ¿qué tal?"))
        self.assertIn("Miau, hola.", sub.enviados[-1]["mensaje"])
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-usuario"])
        self.assertEqual(recibidas[-1]["messages"][-1]["content"], "Steve: qué tal")
        #si mencionan a otra persona, nada
        antes = len(sub.enviados)
        await client.call(evento("@Alex hola", menciones=["uid-alex"], autor="uid-otro"))
        self.assertEqual(len(sub.enviados), antes)

    async def test_bienvenida(self):
        client, sub = self.preparar()
        await client.call(evento(tipo=101, nick="Alex"))
        #quien entra queda etiquetado de verdad (le llega el aviso)
        self.assertEqual(sub.enviados[0]["mensaje"],
                         v(textos.bienvenida(mencion("Alex"))))
        self.assertEqual(sub.enviados[0]["menciones"], ["uid-usuario"])

    def test_la_comunidad_de_siempre_sigue_con_minecraft(self):
        import zarpa

        from bot.amino import eventos
        from bot.nucleo import temas
        db = BaseDeDatos()
        self.addCleanup(db.cerrar)
        db.registrar_mensaje("302", "uid-steve", "Steve")
        config = Config(email="", password="", device_id="0" * 82, comunidad_id="302,150")
        bigotes = eventos.registrar(zarpa.AsyncClient(deviceId="0" * 82), config, db)
        self.assertEqual(temas.de(bigotes.ajustes.de("302")).clave, "minecraft")
        #la nueva empieza con el genérico
        self.assertEqual(temas.de(bigotes.ajustes.de("150")).clave, "generico")

    def test_una_instalacion_nueva_empieza_con_el_generico(self):
        import zarpa

        from bot.amino import eventos
        from bot.nucleo import temas
        db = BaseDeDatos()
        self.addCleanup(db.cerrar)
        config = Config(email="", password="", device_id="0" * 82, comunidad_id="777")
        bigotes = eventos.registrar(zarpa.AsyncClient(deviceId="0" * 82), config, db)
        self.assertEqual(temas.de(bigotes.ajustes.de("777")).clave, "generico")

    async def test_filtra_por_comunidad(self):
        client, sub = self.preparar(comunidad_id="999")
        await client.call(evento("!ayuda", comId=123))
        self.assertEqual(sub.enviados, [])
        await client.call(evento("!ayuda", comId=999))
        self.assertEqual(len(sub.enviados), 1)

    async def test_en_una_comunidad_de_sonic_habla_de_anillos(self):
        client, sub = self.preparar(espera=0)
        await client.call(evento("!config tema sonic", rol=100))
        await client.call(evento("!diario"))
        mensaje = sub.enviados[-1]["mensaje"]
        self.assertIn("anillos", mensaje)
        self.assertNotIn("esmeralda", mensaje.lower())
        await client.call(evento("!nether 800 64 -240"))
        self.assertIn("no está en esta comunidad", sub.enviados[-1]["mensaje"])

    async def test_otro_prefijo_si_hay_otro_bot(self):
        client, sub = self.preparar(espera=0)
        await client.call(evento("!config prefijo .", rol=100))
        self.assertIn(".ayuda", sub.enviados[-1]["mensaje"])
        #«!» ya es del otro bot: Bigotes no contesta
        antes = len(sub.enviados)
        await client.call(evento("!ayuda"))
        self.assertEqual(len(sub.enviados), antes)
        #con su prefijo sí, y sus textos ya lo usan
        await client.call(evento(".ayuda"))
        ayuda = sub.enviados[-1]["mensaje"]
        self.assertIn(".𝗲𝗺𝗽𝗲𝘇𝗮𝗿", ayuda)
        self.assertNotIn("!𝗲𝗺𝗽𝗲𝘇𝗮𝗿", ayuda)
        #si alguien lo olvida, se lo pregunta mencionándole
        await client.call(evento("@Bigotes ¿cuál era tu prefijo?", menciones=[UID_BOT]))
        self.assertIn("«.»", sub.enviados[-1]["mensaje"])
        #y se puede volver al de siempre
        await client.call(evento(".config prefijo quitar", rol=100))
        await client.call(evento("!dado"))
        self.assertNotIn("No conozco", sub.enviados[-1]["mensaje"])

    async def test_bienvenida_del_chat_y_avisos_apagados(self):
        client, sub = self.preparar(espera=0)
        await client.call(evento("!config bienvenida-chat no", rol=100))
        antes = len(sub.enviados)
        await client.call(evento(tipo=101, nick="Alex"))
        self.assertEqual(len(sub.enviados), antes)
        #con texto propio
        await client.call(evento("!config bienvenida-chat si", rol=100))
        await client.call(evento("!bienvenida chat ¡Bienvenido, {usuario}!", rol=100))
        await client.call(evento(tipo=101, nick="Alex"))
        self.assertIn("¡Bienvenido,", sub.enviados[-1]["mensaje"])
        self.assertIn("Alex", sub.enviados[-1]["mensaje"])
        #sin aviso al subir de nivel
        await client.call(evento("!config avisos-nivel no", rol=100))
        await client.call(evento("hola", nivel=3))
        antes = len(sub.enviados)
        await client.call(evento("hola", nivel=4))
        self.assertEqual(len(sub.enviados), antes)

    async def test_varias_comunidades_cada_una_con_sus_ajustes(self):
        client, sub = self.preparar(comunidad_id="123,456", espera=0)

        #como el de verdad: el cliente de cada comunidad lleva su comId
        def cliente_de(comId=None, aminoId=None):
            sub.comId = comId
            return sub
        client.get_community_client = cliente_de
        await client.call(evento("!ayuda", comId=789))
        self.assertEqual(sub.enviados, [])
        #el staff de la 456 apaga el formato allí; en la 123 sigue igual
        await client.call(evento("!config formato no", comId=456, rol=100))
        await client.call(evento("!ayuda", comId=456))
        self.assertNotIn("[C", sub.enviados[-1]["mensaje"])
        await client.call(evento("!ayuda", comId=123))
        self.assertEqual(sub.enviados[-1]["mensaje"], v(textos.AYUDA))

        #el prefijo se guarda y se responde por comunidad
        await client.call(evento("!config prefijo .", comId=456, rol=100))
        self.assertIn(".ayuda", sub.enviados[-1]["mensaje"])
        antes = len(sub.enviados)
        await client.call(evento("!ayuda", comId=456))
        self.assertEqual(len(sub.enviados), antes)
        await client.call(evento(".ayuda", comId=456))
        self.assertIn(".ayuda", sub.enviados[-1]["mensaje"])
        await client.call(evento("!ayuda", comId=123))
        self.assertEqual(sub.enviados[-1]["mensaje"], v(textos.AYUDA))

        #el detector heurístico no pisa un prefijo elegido manualmente
        await client.call(evento(".ayuda", comId=456, autor="uid-a", message_id="cmd-a"))
        await client.call(evento(".ayuda", comId=456, autor="uid-b", message_id="cmd-b"))
        await client.call(evento("respuesta", comId=456, autor="uid-otro-bot", message_id="r-a",
                                 reply={"messageId": "cmd-a"}))
        await client.call(evento("respuesta", comId=456, autor="uid-otro-bot", message_id="r-b",
                                 reply={"messageId": "cmd-b"}))
        self.assertEqual(Ajustes(self.db).de("456").valor("prefijo"), ".")

    async def test_antispam_comandos(self):
        client, sub = self.preparar()
        for _ in range(5):
            await client.call(evento("!dado"))
        #5 comandos seguidos del mismo usuario, solo contesta al primero
        self.assertEqual(len(sub.enviados), 1)
        #otro usuario sí puede usarlo
        await client.call(evento("!dado", autor="uid-otro"))
        self.assertEqual(len(sub.enviados), 2)

    async def test_antispam_deja_pasar_tras_esperar(self):
        ahora = [100.0]
        with mock.patch("bot.nucleo.antispam.time.monotonic", lambda: ahora[0]):
            client, sub = self.preparar()
            await client.call(evento("!dado"))
            ahora[0] += 4
            await client.call(evento("!dado"))
        self.assertEqual(len(sub.enviados), 2)

    async def test_texto_normal_y_comandos_inventados_no_gastan_el_limite(self):
        client, sub = self.preparar()
        await client.call(evento("hola"))
        await client.call(evento("!noexiste"))
        await client.call(evento("!ayuda"))
        self.assertEqual(len(sub.enviados), 1)

    async def test_no_repite_bienvenida_si_entra_y_sale(self):
        client, sub = self.preparar()
        await client.call(evento(tipo=101, nick="Alex"))
        await client.call(evento(tipo=101, nick="Alex"))
        self.assertEqual(len(sub.enviados), 1)

    async def test_cuenta_los_mensajes(self):
        client, sub = self.preparar()
        await client.call(evento("hola"))
        await client.call(evento("¿qué tal?"))
        self.assertEqual(self.db.usuario("123", "uid-usuario").mensajes, 2)

    async def test_perfil_con_mencion(self):
        client, sub = self.preparar()
        await client.call(evento("buenas", autor="uid-alex", nick="Alex"))
        await client.call(evento("!perfil @Alex", menciones=["uid-alex"]))
        self.assertIn("Alex", sub.enviados[0]["mensaje"])

    async def test_perfil_del_propio_bot(self):
        client, sub = self.preparar()
        await client.call(evento("!perfil @Bigotes", menciones=[UID_BOT]))
        self.assertEqual(sub.enviados[0]["mensaje"], v(textos.PERFIL_YO))

    async def test_anuncia_cuando_sube_de_nivel(self):
        client, sub = self.preparar()
        await client.call(evento("hola", nick="Alex", nivel=5))
        #la primera vez solo apunta el nivel
        self.assertEqual(sub.enviados, [])
        await client.call(evento("hola otra vez", nick="Alex", nivel=5))
        self.assertEqual(sub.enviados, [])
        await client.call(evento("¡subí!", nick="Alex", nivel=6))
        self.assertEqual(sub.enviados[0]["mensaje"], v(textos.SUBIDA_NIVEL.format(nombre=mencion("Alex"), nivel=6)))
        self.assertEqual(sub.enviados[0]["menciones"], ["uid-usuario"])

    async def test_sin_nivel_en_el_mensaje_lo_consulta_con_limite(self):
        client, sub = self.preparar()
        sub.perfiles["uid-usuario"] = {"level": 3}
        await client.call(evento("uno"))
        await client.call(evento("dos"))
        #la consulta de nivel ya no bloquea el procesamiento del mensaje
        await asyncio.sleep(0.05)
        #solo una consulta aunque haya dos mensajes
        self.assertEqual(sub.consultas.count("uid-usuario"), 1)
        self.assertEqual(self.db.usuario("123", "uid-usuario").nivel, 3)

    async def test_perfil_muestra_nivel_y_reputacion_nativos(self):
        client, sub = self.preparar()
        sub.perfiles["uid-alex"] = {"level": 12, "reputation": 4380, "nickname": "Alex"}
        await client.call(evento("!perfil @Alex", menciones=["uid-alex"]))
        mensaje = sub.enviados[0]["mensaje"]
        self.assertIn("ɴɪᴠᴇʟ — 𝟭𝟮", mensaje)
        self.assertIn("ʀᴇᴘᴜᴛᴀᴄɪᴏɴ — 𝟰.𝟯𝟴𝟬", mensaje)

    async def test_borrados_para_el_staff(self):
        client, sub = self.preparar()
        await client.call(evento("algo feo", nick="Alex", message_id="m-1"))
        await client.call(evento(tipo=100, message_id="m-1"))
        await client.call(evento("spam", nick="Steve", message_id="m-2"))
        await client.call(evento(tipo=119, message_id="m-2"))
        await client.call(evento("!borrados", autor="uid-lider", rol=100, message_id="m-3"))
        mensaje = sub.enviados[-1]["mensaje"]
        self.assertIn("Alex — algo feo", mensaje)
        self.assertIn("Steve" + textos.MARCA_MODERACION + " — spam", mensaje)

    async def test_borrados_desde_el_historial(self):
        #como en AltAmino: no llega ningún aviso, el borrado solo se ve en el historial
        client, sub = self.preparar()
        await client.call(evento("algo feo", nick="Alex", message_id="m-1", chat="chat-sonic"))
        sub.historial = [{"messageId": "m-1", "type": 100, "content": None}]
        await client.call(evento("!borrados", autor="uid-lider", rol=100, message_id="m-2",
                                 chat="chat-sonic"))
        self.assertIn("Alex — algo feo", sub.enviados[-1]["mensaje"])

    async def test_trivia_gana_el_primero_que_acierta(self):
        from bot.funciones.juegos.trivia import PREGUNTAS
        #sin barajar, la respuesta correcta queda en la a
        with mock.patch("bot.funciones.juegos.trivia.random.Random.choice", lambda self, s: PREGUNTAS[0]), \
             mock.patch("bot.funciones.juegos.trivia.random.Random.shuffle", lambda self, s: None):
            client, sub = self.preparar()
            await client.call(evento("!trivia"))
        self.assertIn(PREGUNTAS[0][0], sub.enviados[0]["mensaje"])
        await client.call(evento("c", autor="uid-1", nick="Steve"))
        #el fallo se avisa
        self.assertEqual(sub.enviados[-1]["mensaje"], v(textos.TRIVIA_FALLO.format(nombre=mencion("Steve"))))
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-1"])
        #y su segundo intento ya no cuenta, aunque sea el bueno
        enviados_antes = len(sub.enviados)
        await client.call(evento("a", autor="uid-1", nick="Steve"))
        self.assertEqual(len(sub.enviados), enviados_antes)
        await client.call(evento("a", autor="uid-2", nick="Alex"))
        self.assertIn(f"¡{mencion('Alex')} ha acertado!", sub.enviados[-1]["mensaje"])
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-2"])
        self.assertEqual(self.db.usuario("123", "uid-2").aciertos_trivia, 1)
        self.assertEqual(self.db.usuario("123", "uid-1").aciertos_trivia, 0)

    async def test_trivia_se_acaba_el_tiempo(self):
        with mock.patch("bot.amino.eventos.constantes.TIEMPO_TRIVIA", 0.01):
            client, sub = self.preparar()
            await client.call(evento("!trivia"))
            await asyncio.sleep(0.05)
        self.assertIn("¡Se acabó el tiempo!", sub.enviados[-1]["mensaje"])

    async def test_top_en_el_chat(self):
        client, sub = self.preparar()
        sub.ranking = [{"nickname": "Annn", "reputation": 11.98, "level": 3}]
        await client.call(evento("!top"))
        self.assertIn("𝟭. Annn — 𝟭𝟮 de reputación · nivel 𝟯", sub.enviados[-1]["mensaje"])

    async def test_encuesta_se_cierra_sola(self):
        with mock.patch("bot.amino.eventos.constantes.DURACION_ENCUESTA", 0.01):
            client, sub = self.preparar()
            await client.call(evento("!encuesta ¿Mejor bioma? / Jungla / Desierto"))
            await client.call(evento("!votar 2", autor="uid-2", message_id="m-2"))
            await asyncio.sleep(0.05)
        self.assertIn("ʀᴇꜱᴜʟᴛᴀᴅᴏ ꜰɪɴᴀʟ", sub.enviados[-1]["mensaje"])
        self.assertIn("[CB]▰▰▰▰▰▰▰▰ Desierto · 𝟭 (𝟭𝟬𝟬 %)", sub.enviados[-1]["mensaje"])

    async def test_cerrar_a_mano_cancela_el_cierre_automatico(self):
        with mock.patch("bot.amino.eventos.constantes.DURACION_ENCUESTA", 0.02):
            client, sub = self.preparar(espera=0)
            await client.call(evento("!encuesta P / a / b"))
            await client.call(evento("!cerrar", message_id="m-2"))
            enviados = len(sub.enviados)
            await asyncio.sleep(0.05)
        #no sale un segundo resultado final
        self.assertEqual(len(sub.enviados), enviados)

    async def test_un_lider_puede_cerrar_aunque_el_mensaje_no_traiga_el_rol(self):
        client, sub = self.preparar()
        sub.roles["uid-lider"] = 100
        await client.call(evento("!encuesta P / a / b"))
        await client.call(evento("!cerrar", autor="uid-lider", message_id="m-2"))
        self.assertIn("ʀᴇꜱᴜʟᴛᴀᴅᴏ ꜰɪɴᴀʟ", sub.enviados[-1]["mensaje"])

    async def test_sorteo_termina_solo_y_menciona_al_ganador(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar()
            #un sorteo que ya ha vencido, como si el bot se hubiera reiniciado entre medias
            sorteo = self.db.crear_sorteo("123", "chat-1", "Un rango", "uid-lider", 1, 0)
            self.db.participar(sorteo.id, "uid-alex", "Alex")
            await asyncio.sleep(0.05)
        ultimo = sub.enviados[-1]
        self.assertIn("@Alex", ultimo["mensaje"])
        self.assertEqual(ultimo["menciones"], ["uid-alex"])
        self.assertEqual(ultimo["chatId"], "chat-1")
        #y solo se anuncia una vez
        self.assertEqual(sum("@Alex" in e["mensaje"] for e in sub.enviados), 1)

    async def test_el_jefe_aparece_solo_y_cuenta_los_golpes(self):
        from bot.funciones.jefes import jefes
        #con el chat animado, que aparezca en la primera revisión
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01),                 mock.patch("bot.funciones.jefes.jefes.ESPERA_MEDIA", 0.0001):
            client, sub = self.preparar(espera=0)
            jefes.poner_chat(self.db, "123", "chat-1")
            await client.call(evento("hola", autor="uid-alex", nick="Alex"))
            await client.call(evento("¿qué tal?", autor="uid-bob", nick="Bob"))
            await asyncio.sleep(0.05)
            avisos = [e for e in sub.enviados if "ᴊᴇꜰᴇ ᴀ ʟᴀ ᴠɪꜱᴛᴀ" in e["mensaje"]]
            self.assertEqual(len(avisos), 1)
            self.assertEqual(avisos[0]["chatId"], "chat-1")
            #el golpe no se contesta en el momento, sino en el resumen
            antes = len(sub.enviados)
            await client.call(evento("!atacar", autor="uid-alex", nick="Alex"))
            self.assertEqual(len(sub.enviados), antes)
            await asyncio.sleep(0.05)
        self.assertTrue(any(e["mensaje"].startswith("[C]⚔ Alex") for e in sub.enviados[antes:]))

    def preparar_chats(self, sub, tipo=2, mis_chats=()):
        """El chat al que invitan a Bigotes ("chat-nuevo") y los chats donde ya está."""
        sub.unidos = []

        async def get_chat(chat_id):
            return mock.Mock(type=tipo, title="Construcciones", membershipStatus=None)

        async def join_chat(chat_id):
            sub.unidos.append(chat_id)

        sub.get_chat, sub.join_chat = get_chat, join_chat
        original = sub.make_async_request

        async def peticion(metodo, ruta, datos=None, **opciones):
            if "type=joined-me" in ruta:
                sub.peticiones.append((metodo, ruta, datos))
                return RespuestaJson({"threadList": [{"threadId": c, "type": 2} for c in mis_chats]})
            return await original(metodo, ruta, datos)

        sub.make_async_request = peticion

    def invitacion(self, com_id=123, nick="Alex", rol=None):
        payload = {"notifType": 21, "ndcId": com_id, "tid": "chat-nuevo"}
        if nick:
            payload["nickname"] = nick
        if rol is not None:
            payload["uid"] = "uid-invita"
            payload["userProfile"] = {"uid": "uid-invita", "nickname": nick, "role": rol}
        return {"t": 10, "o": {"ndcId": com_id, "payload": payload}}

    async def test_invitaciones_solo_del_staff_o_de_nadie(self):
        client, sub = self.preparar()
        self.preparar_chats(sub)
        Ajustes(self.db).de("123").poner("invitaciones", "staff")
        #un miembro normal no puede meterle en un chat
        await client.call(self.invitacion(rol=0))
        await client.call(self.invitacion())
        self.assertEqual(sub.unidos, [])
        #un curador sí
        await client.call(self.invitacion(rol=101))
        self.assertEqual(sub.unidos, ["chat-nuevo"])
        #con nadie, ni el staff
        sub.unidos.clear()
        Ajustes(self.db).de("123").poner("invitaciones", "nadie")
        await client.call(self.invitacion(rol=100))
        self.assertEqual(sub.unidos, [])

    async def test_entra_al_ser_invitado(self):
        client, sub = self.preparar()
        self.preparar_chats(sub)
        await client.call(self.invitacion())
        self.assertEqual(sub.unidos, ["chat-nuevo"])
        self.assertEqual(sub.enviados[-1]["chatId"], "chat-nuevo")
        self.assertIn("Gracias por invitarme, Alex", sub.enviados[-1]["mensaje"])

    async def test_acepta_la_invitacion_pendiente(self):
        #AltAmino ya pone el chat en su lista, pero sin ser miembro todavía
        client, sub = self.preparar()
        self.preparar_chats(sub, tipo=0, mis_chats=["chat-nuevo"])
        chat = mock.Mock(type=0, title=None, membershipStatus=0)
        sub.get_chat = mock.AsyncMock(return_value=chat)
        await client.call(self.invitacion())
        self.assertEqual(sub.unidos, ["chat-nuevo"])
        #si ya es miembro, no
        sub.unidos.clear()
        chat.membershipStatus = 1
        await client.call(self.invitacion())
        self.assertEqual(sub.unidos, [])

    async def test_invitacion_sin_saber_quien(self):
        client, sub = self.preparar()
        self.preparar_chats(sub, tipo=1)
        await client.call(self.invitacion(nick=None))
        self.assertEqual(sub.unidos, ["chat-nuevo"])
        self.assertNotIn("invitarme", sub.enviados[-1]["mensaje"])
        #un grupo privado lleva su propio saludo
        self.assertIn("pandilla", sub.enviados[-1]["mensaje"])

    async def test_acepta_privados_aunque_este_lleno(self):
        client, sub = self.preparar()
        self.preparar_chats(sub, tipo=0, mis_chats=[f"chat-{i}" for i in range(100)])
        await client.call(self.invitacion())
        self.assertEqual(sub.unidos, ["chat-nuevo"])
        self.assertIn("solo para ti", sub.enviados[-1]["mensaje"])
        self.assertIn("Hola, Alex", sub.enviados[-1]["mensaje"])

    async def test_invitaciones_que_no_acepta(self):
        #ya está en el máximo de chats públicos y de grupo
        client2, sub2 = self.preparar()
        self.preparar_chats(sub2, mis_chats=[f"chat-{i}" for i in range(100)])
        await client2.call(self.invitacion())
        #de otra comunidad
        client3, sub3 = self.preparar(comunidad_id="302")
        self.preparar_chats(sub3)
        await client3.call(self.invitacion(com_id=150))
        for s in (sub2, sub3):
            self.assertEqual(s.unidos, [])
            self.assertEqual(s.enviados, [])

    async def test_apunta_los_avisos_que_manda_altamino(self):
        client, sub = self.preparar()
        aviso = {"t": 10, "o": {"ndcId": 123, "payload": {"notifType": 3, "ndcId": 123}}}
        with self.assertLogs("bot", level="INFO") as registro:
            await client.call(aviso)
            await client.call(aviso)
        apuntes = [r for r in registro.output if "on_comment" in r]
        self.assertEqual(len(apuntes), 1)

    async def test_nick_sin_mencion(self):
        client, sub = self.preparar(espera=0)
        await client.call(evento("hola", autor="uid-alex", nick="Alex"))
        self.db.pagar_esmeraldas("123", "uid-usuario", "Steve", 100)
        await client.call(evento("!dar alex 10"))
        self.assertEqual(self.db.esmeraldas("123", "uid-alex"), 10)
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-alex"])

    async def test_escribiendo_en_lo_que_tarda(self):
        client, sub = self.preparar(espera=0, tarjetas=True)
        client.typing = mock.AsyncMock()
        with mock.patch("bot.amino.fotos.descargar_varias", mock.AsyncMock(side_effect=lambda e: [None] * len(e))):
            await client.call(evento("!dado"))
            client.typing.assert_not_awaited()
            await client.call(evento("!perfil"))
        client.typing.assert_awaited_once_with("chat-1", 123)

    async def test_da_like_a_los_blogs_nuevos_si_esta_encendido(self):
        blogs = [[{"blogId": "viejo", "author": {"uid": "uid-alex"}, "votedValue": 0}]]
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01), \
                mock.patch("bot.amino.eventos.constantes.INTERVALO_LIKES", 0), \
                mock.patch("bot.amino.eventos.constantes.PAUSA_LIKES", 0):
            client, sub = self.preparar(comunidad_id="123")
            client.online = mock.AsyncMock()
            original = sub.make_async_request

            async def peticion(metodo, ruta, datos=None, **opciones):
                if "/feed/blog-all" in ruta:
                    return RespuestaJson({"blogList": blogs[0]})
                if ruta.endswith("/vote?cv=1.2"):
                    sub.peticiones.append((metodo, ruta, datos))
                    return RespuestaJson({"api:statuscode": 0})
                return await original(metodo, ruta, datos)

            sub.make_async_request = peticion
            #apagado: nada
            await asyncio.sleep(0.03)
            self.assertFalse([p for p in sub.peticiones if "/vote" in p[1]])
            #encendido: la primera vuelta solo apunta lo que hay; luego, like al nuevo
            self.db.guardar_ajuste("config:likes-blogs", "si")
            await asyncio.sleep(0.03)
            blogs[0] = [{"blogId": "nuevo", "author": {"uid": "uid-alex"}, "votedValue": 0}, *blogs[0]]
            await asyncio.sleep(0.05)
        votos = [p for p in sub.peticiones if "/vote" in p[1]]
        self.assertEqual([p[1] for p in votos], ["/x123/s/blog/nuevo/vote?cv=1.2"])
        self.assertEqual(votos[0][2]["value"], 4)

    async def test_acepta_ascenso_a_curador_pero_no_a_agente(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar(comunidad_id="123")
            client.online = mock.AsyncMock()
            original = sub.make_async_request

            async def peticion(metodo, ruta, datos=None, headers=None, **opciones):
                if "/s/notice?" in ruta:
                    sub.peticiones.append((metodo, ruta, datos))
                    return RespuestaJson({"noticeList": [
                        {"noticeId": "n-cur", "type": 2, "title": "Curator invitation"},
                        {"noticeId": "n-agente", "type": 2, "title": "Agent transfer"}]})
                if ruta.endswith("/accept"):
                    sub.peticiones.append((metodo, ruta, headers))
                    return RespuestaJson({"api:statuscode": 0})
                return await original(metodo, ruta, datos)

            sub.make_async_request = peticion
            await asyncio.sleep(0.05)
        aceptados = [p for p in sub.peticiones if p[1].endswith("/accept")]
        self.assertEqual([p[1] for p in aceptados], ["/x123/s/notice/n-cur/accept"])
        self.assertEqual(aceptados[0][2], {"Content-Type": "application/x-www-form-urlencoded"})

    def preparar_automod(self, recordar=False):
        client, sub = self.preparar(espera=0)
        sub.get_chat = mock.AsyncMock(return_value=mock.Mock(title="General"))
        self.db.guardar_ajuste("config:automod", "si")
        self.db.guardar_ajuste("config:automod-recordar", "si" if recordar else "no")
        self.db.guardar_ajuste("modlog_chat:123", "chat-staff")
        self.db.ejecutar("INSERT INTO filtro_palabras (com_id, palabra) VALUES ('123', 'tonto')")
        return client, sub

    async def test_automod_apagado_por_defecto(self):
        client, sub = self.preparar(espera=0)
        self.db.guardar_ajuste("modlog_chat:123", "chat-staff")
        self.db.ejecutar("INSERT INTO filtro_palabras (com_id, palabra) VALUES ('123', 'tonto')")
        await client.call(evento("eres un tonto", rol=0))
        self.assertEqual([e for e in sub.enviados if e["chatId"] == "chat-staff"], [])

    async def test_automod_avisa_al_staff(self):
        client, sub = self.preparar_automod()
        await client.call(evento("eres un t0nt0", rol=0, nick="Alex", autor="uid-alex"))
        avisos = [e for e in sub.enviados if e["chatId"] == "chat-staff"]
        self.assertEqual(len(avisos), 1)
        for parte in ("ᴀᴜᴛᴏᴍᴏᴅ", "Alex", "En: General", "Palabra prohibida: tonto", "eres un t0nt0"):
            self.assertIn(parte, avisos[0]["mensaje"])
        #queda en el historial, y no se repite el aviso enseguida
        self.assertEqual(self.db.fila("SELECT COUNT(*) AS n FROM moderacion WHERE user_id = 'uid-alex'")["n"], 1)
        await client.call(evento("tonto otra vez", rol=0, nick="Alex", autor="uid-alex"))
        self.assertEqual(len([e for e in sub.enviados if e["chatId"] == "chat-staff"]), 1)
        #sin recordar la norma en el chat (está apagado)
        self.assertEqual([e for e in sub.enviados if e["chatId"] == "chat-1"], [])

    async def test_automod_recuerda_la_norma(self):
        client, sub = self.preparar_automod(recordar=True)
        await client.call(evento("tonto", rol=0, nick="Alex", message_id="m-1"))
        recordatorio = [e for e in sub.enviados if e["chatId"] == "chat-1"]
        self.assertEqual(len(recordatorio), 1)
        self.assertEqual(recordatorio[0]["replyId"], "m-1")
        self.assertIn("Alex, cuida el vocabulario", recordatorio[0]["mensaje"])

    async def test_automod_borra_el_mensaje(self):
        client, sub = self.preparar_automod()
        self.db.guardar_ajuste("config:automod-borrar", "si")
        await client.call(evento("eres un tonto", rol=0, nick="Alex", message_id="m-malo"))
        borrados = [p for p in sub.peticiones if p[1].endswith("/message/m-malo/admin")]
        self.assertEqual(len(borrados), 1)
        self.assertEqual(borrados[0][2]["adminOpName"], 102)
        self.assertIn("palabra prohibida", borrados[0][2]["adminOpNote"]["content"])
        aviso = [e for e in sub.enviados if e["chatId"] == "chat-staff"][0]["mensaje"]
        self.assertIn("Hecho: mensaje borrado", aviso)
        #las mayúsculas solo avisan, no se borran
        self.db.guardar_ajuste("config:automod-mayusculas", "si")
        await client.call(evento("ESTO ES UN MENSAJE GRITANDO MUCHO", rol=0, autor="uid-otro", message_id="m-grito"))
        self.assertFalse([p for p in sub.peticiones if p[1].endswith("/message/m-grito/admin")])

    async def test_automod_saca_del_chat_a_cuentas_nuevas_que_hacen_spam(self):
        client, sub = self.preparar_automod()
        self.db.guardar_ajuste("config:automod-expulsar", "si")
        self.db.guardar_ajuste("config:automod-enlaces", "si")
        sub.kick = mock.AsyncMock()
        recien = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 3600))
        antigua = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 30 * 86400))
        sub.perfiles["uid-bot-spam"] = {"createdTime": recien}
        sub.perfiles["uid-veterano"] = {"createdTime": antigua}
        await client.call(evento("entra a raro.com/gratis", autor="uid-veterano"))
        sub.kick.assert_not_awaited()
        await client.call(evento("entra a raro.com/gratis", autor="uid-bot-spam"))
        sub.kick.assert_awaited_once_with("uid-bot-spam", "chat-1", True)

    async def test_abre_los_chats_cerrados_por_un_raid(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar(comunidad_id="123")
            client.online = mock.AsyncMock()
            self.db.guardar_ajuste("silencio:123:chat-cerrado", "0")
            await asyncio.sleep(0.05)
        abiertos = [p for p in sub.peticiones if p[1].endswith("/view-only/disable")]
        self.assertEqual([p[1] for p in abiertos], ["/x123/s/chat/thread/chat-cerrado/view-only/disable"])
        self.assertIsNone(self.db.ajuste("silencio:123:chat-cerrado"))

    async def test_automod_no_mira_al_staff(self):
        client, sub = self.preparar_automod()
        #con el rol en el mensaje
        await client.call(evento("tonto", rol=101))
        #sin rol en el mensaje: se mira en su perfil antes de avisar
        sub.roles["uid-lider"] = 100
        await client.call(evento("tonto", autor="uid-lider"))
        self.assertEqual([e for e in sub.enviados if e["chatId"] == "chat-staff"], [])

    async def test_deja_de_escribir_al_contestar(self):
        client, sub = self.preparar(espera=0, tarjetas=True)
        client.typing = mock.AsyncMock()
        client.ws_send = mock.AsyncMock()
        with mock.patch("bot.amino.fotos.descargar_varias", mock.AsyncMock(side_effect=lambda e: [None] * len(e))):
            await client.call(evento("!perfil"))
        #tras la respuesta, el aviso de fin, una sola vez
        client.ws_send.assert_awaited_once()
        llamada = client.ws_send.await_args
        self.assertEqual(llamada.kwargs["req_t"], 306)
        self.assertEqual(llamada.kwargs["o"]["threadId"], "chat-1")
        #un mensaje normal sin "escribiendo..." no manda nada
        await client.call(evento("!dado"))
        client.ws_send.assert_awaited_once()

    async def test_deja_de_escribir_aunque_no_conteste(self):
        with mock.patch("bot.amino.eventos.constantes.MAXIMO_ESCRIBIENDO", 0.01):
            client, sub = self.preparar(espera=0, tarjetas=True)
            client.typing = mock.AsyncMock()
            client.ws_send = mock.AsyncMock()
            sub.send_message = mock.AsyncMock(side_effect=ConnectionError("caído"))
            sub.make_async_request = mock.AsyncMock(side_effect=ConnectionError("caído"))
            with mock.patch("bot.amino.fotos.descargar_varias", mock.AsyncMock(side_effect=lambda e: [None] * len(e))):
                await client.call(evento("!perfil"))
            await asyncio.sleep(0.05)
        self.assertTrue(any(c.kwargs["req_t"] == 306 for c in client.ws_send.await_args_list))

    async def test_check_in_una_vez_al_dia(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar(comunidad_id="123")
            client.online = mock.AsyncMock()
            await asyncio.sleep(0.05)
        check_ins = [p for p in sub.peticiones if p[1] == "/x123/s/check-in"]
        self.assertEqual(len(check_ins), 1)
        self.assertEqual(check_ins[0][0], "POST")
        self.assertIn("timezone", check_ins[0][2])
        #y después, una vez, la lotería del check-in
        loterias = [p for p in sub.peticiones if p[1] == "/x123/s/check-in/lottery"]
        self.assertEqual(len(loterias), 1)

    async def test_check_in_tambien_en_las_comunidades_que_no_estan_en_el_env(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar(comunidad_id="123")
            client.online = mock.AsyncMock()
            client.get_joined_communities = mock.AsyncMock(return_value=[mock.Mock(comId=456)])
            await asyncio.sleep(0.05)
        hechos = {p[1] for p in sub.peticiones if p[1].endswith("/s/check-in")}
        self.assertEqual(hechos, {"/x123/s/check-in", "/x456/s/check-in"})

    async def test_si_no_sabe_sus_comunidades_sigue_con_las_del_env(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar(comunidad_id="123")
            client.online = mock.AsyncMock()
            client.get_joined_communities = mock.AsyncMock(side_effect=ConnectionError("caído"))
            with self.assertLogs("bot", "WARNING"):
                await asyncio.sleep(0.05)
        self.assertTrue(any(p[1] == "/x123/s/check-in" for p in sub.peticiones))

    async def test_sigue_a_los_miembros(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01),                 mock.patch("bot.amino.eventos.constantes.PAUSA_SEGUIR", 0):
            client, sub = self.preparar(comunidad_id="123")
            #seguir a todos viene apagado: aquí lo enciende el staff
            Ajustes(self.db).poner("seguir", "si")
            client.online = mock.AsyncMock()
            sub.recientes = [{"uid": UID_BOT}, {"uid": "uid-a"}, {"uid": "uid-b", "followingStatus": 1}, {"uid": "uid-c"}]
            await asyncio.sleep(0.05)
        seguidos = [p[1] for p in sub.peticiones if p[0] == "POST" and p[1].endswith("/member")]
        #uno por uno, sin Bigotes ni a quien ya seguía, y una sola vez
        self.assertEqual(seguidos, ["/x123/s/user-profile/uid-a/member", "/x123/s/user-profile/uid-c/member"])

    async def test_si_altamino_no_deja_seguir_espera(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01),                 mock.patch("bot.amino.eventos.constantes.PAUSA_SEGUIR", 0):
            client, sub = self.preparar(comunidad_id="123")
            #seguir a todos viene apagado: aquí lo enciende el staff
            Ajustes(self.db).poner("seguir", "si")
            client.online = mock.AsyncMock()
            sub.recientes = [{"uid": "uid-a"}, {"uid": "uid-c"}]
            original = sub.make_async_request

            async def peticion(metodo, ruta, datos=None, **opciones):
                if ruta.endswith("/member"):
                    sub.peticiones.append((metodo, ruta, datos))
                    raise RuntimeError("Function does not exists. It will be implemented later.")
                return await original(metodo, ruta, datos)

            sub.make_async_request = peticion
            await asyncio.sleep(0.05)
        #al ver que no existe, deja de probar con los demás, no apunta a nadie y no insiste enseguida
        self.assertEqual(len([p for p in sub.peticiones if p[1].endswith("/member")]), 1)
        self.assertEqual(self.db.fila("SELECT COUNT(*) AS n FROM seguidos")["n"], 0)

    async def test_seguir_se_puede_apagar(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar(comunidad_id="123")
            client.online = mock.AsyncMock()
            self.db.guardar_ajuste("config:seguir", "no")
            sub.recientes = [{"uid": "uid-a"}]
            await asyncio.sleep(0.05)
        self.assertFalse([p for p in sub.peticiones if p[1].endswith("/member")])

    async def test_se_marca_en_linea(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar(comunidad_id="123")
            client.online = mock.AsyncMock()
            await asyncio.sleep(0.05)
        #la presencia por el websocket, y el interruptor del perfil (este, una sola vez)
        client.online.assert_any_await(123)
        en_linea = [p for p in sub.peticiones if p[1].endswith("/online-status")]
        self.assertEqual(len(en_linea), 1)
        self.assertEqual(en_linea[0][0], "POST")
        self.assertEqual(en_linea[0][2]["onlineStatus"], 1)

    async def test_no_se_marca_en_linea_si_el_staff_lo_apaga(self):
        from bot.nucleo.ajustes import Ajustes
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar(comunidad_id="123")
            Ajustes(self.db).poner("en-linea", "no")
            client.online = mock.AsyncMock()
            await asyncio.sleep(0.05)
        client.online.assert_not_awaited()

    async def test_sortear_desde_el_chat_menciona(self):
        client, sub = self.preparar(espera=0)
        await client.call(evento("!sorteo 30m Un rango", autor="uid-lider", rol=100))
        await client.call(evento("!participar", autor="uid-alex", nick="Alex", message_id="m-2"))
        await client.call(evento("!sortear", autor="uid-lider", rol=100, message_id="m-3"))
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-alex"])

    async def test_el_recordatorio_llega_solo(self):
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01):
            client, sub = self.preparar()
            #uno que ya toca, como si el bot hubiera estado apagado cuando vencía
            self.db.crear_recordatorio("123", "chat-1", "uid-alex", "Alex", "regar el trigo", 0)
            await asyncio.sleep(0.05)
        avisos = [e for e in sub.enviados if "regar el trigo" in e["mensaje"]]
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0]["menciones"], ["uid-alex"])
        self.assertEqual(avisos[0]["chatId"], "chat-1")

    async def test_felicita_el_cumpleaños_una_sola_vez(self):
        from bot.nucleo import tiempo
        hoy = tiempo.hoy()
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01),              mock.patch("bot.amino.eventos.constantes.HORA_CUMPLEANOS", 0):
            client, sub = self.preparar()
            self.db.guardar_cumple("123", "uid-alex", "Alex", hoy.day, hoy.month, "chat-1")
            self.db.guardar_cumple("123", "uid-steve", "Steve", 1, 1 if hoy.month != 1 else 2, "chat-1")
            await asyncio.sleep(0.08)
        avisos = [e for e in sub.enviados if "ꜰᴇʟɪᴢ" in e["mensaje"] or "Feliz" in e["mensaje"]]
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0]["menciones"], ["uid-alex"])
        self.assertEqual(avisos[0]["chatId"], "chat-1")

    async def test_no_felicita_antes_de_hora(self):
        from bot.nucleo import tiempo
        hoy = tiempo.hoy()
        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01),              mock.patch("bot.amino.eventos.constantes.HORA_CUMPLEANOS", 24):
            client, sub = self.preparar()
            self.db.guardar_cumple("123", "uid-alex", "Alex", hoy.day, hoy.month, "chat-1")
            await asyncio.sleep(0.05)
        self.assertEqual(sub.enviados, [])

    async def test_no_responde_dos_veces_al_mismo_mensaje(self):
        client, sub = self.preparar()
        await client.call(evento("!dado", message_id="repetido"))
        await client.call(evento("!reglas", message_id="repetido"))
        self.assertEqual(len(sub.enviados), 1)

    async def test_ignora_mensajes_de_antes_de_encender(self):
        client, sub = self.preparar()
        viejo = evento("!reglas")
        viejo["o"]["chatMessage"]["createdTime"] = "2020-01-01T10:00:00Z"
        await client.call(viejo)
        self.assertEqual(sub.enviados, [])
        nuevo = evento("!reglas")
        nuevo["o"]["chatMessage"]["createdTime"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        await client.call(nuevo)
        self.assertEqual(len(sub.enviados), 1)

    async def test_responder_a_un_mensaje_cuenta_como_mencion(self):
        client, sub = self.preparar(espera=0)

        def respondiendo(texto, a_quien):
            datos = evento(texto)
            datos["o"]["chatMessage"]["extensions"] = {
                "replyMessage": {"messageId": "m-0", "author": {"uid": a_quien}}}
            return datos

        await client.call(respondiendo("!abrazar", "uid-alex"))
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-alex"])
        #responder a un mensaje de Bigotes no cuenta: pide que menciones a alguien
        await client.call(respondiendo("!bola", UID_BOT))
        self.assertEqual(sub.enviados[-1]["mensaje"], v(textos.ROLEPLAY_FORMATO.format(comando="bola")))

    async def test_aviso_de_version_nueva(self):
        versiones = [("26.3", "26.4-pre-2")]

        async def falso():
            return versiones[0]

        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01), \
             mock.patch("bot.amino.eventos.constantes.INTERVALO_VERSIONES", 0), \
             mock.patch("bot.funciones.juegos.externo.ultimas_versiones", falso):
            client, sub = self.preparar()
            self.db.guardar_ajuste("novedades_chat:123", "chat-avisos")
            #la primera vuelta solo apunta las versiones que ya hay
            await asyncio.sleep(0.05)
            self.assertEqual(sub.enviados, [])
            versiones[0] = ("26.3", "26.4-pre-3")
            await asyncio.sleep(0.05)
        avisos = [e for e in sub.enviados if "26.4-pre-3" in e["mensaje"]]
        self.assertEqual(len(avisos), 1)
        self.assertEqual(avisos[0]["chatId"], "chat-avisos")

    async def test_despedida_solo_si_esta_activada(self):
        client, sub = self.preparar()
        await client.call(evento(tipo=102, autor="uid-alex", nick="Alex"))
        self.assertEqual(sub.enviados, [])
        client, sub = self.preparar(despedida=True)
        await client.call(evento(tipo=102, autor="uid-alex", nick="Alex"))
        self.assertEqual(sub.enviados[-1]["mensaje"], v(textos.DESPEDIDA.format(nombre="Alex")))

    async def test_fondo_del_chat_con_la_imagen_respondida(self):
        client, sub = self.preparar(staff_ids=frozenset({"uid-staff"}), espera=0)
        datos = evento("!fondo-chat", autor="uid-staff", nick="Staff")
        imagen = "https://media.altamino.top/user-uploads/images/fondo.jpg"
        datos["o"]["chatMessage"]["extensions"] = {"replyMessage": {
            "messageId": "m-img", "mediaType": 100, "mediaValue": imagen, "author": {"uid": "uid-alex"}}}
        await client.call(datos)
        fondo = [d for m, r, d in sub.peticiones if r.endswith("/background")]
        self.assertEqual(fondo[0]["media"], [100, imagen, None])
        self.assertIn(v(textos.FONDO_CHAT_PUESTO), sub.enviados[-1]["mensaje"])
        #respondiendo a un texto, no hay imagen
        datos = evento("!fondo-chat", autor="uid-staff", nick="Staff")
        datos["o"]["chatMessage"]["extensions"] = {"replyMessage": {"messageId": "m-txt", "content": "hola",
                                                                    "author": {"uid": "uid-alex"}}}
        await client.call(datos)
        self.assertIn(v(textos.FONDO_CHAT_FORMATO), sub.enviados[-1]["mensaje"])

    async def test_gracias_por_las_monedas(self):
        client, sub = self.preparar()

        def propina(autor, nick, monedas):
            datos = evento(tipo=120, autor=autor, nick=nick)
            datos["o"]["chatMessage"]["extensions"] = {"tippingCoins": monedas}
            return datos
        await client.call(propina("uid-alex", "Alex", 5))
        self.assertIn("Alex", sub.enviados[-1]["mensaje"])
        #los números salen en negrita: se normalizan para buscarlos
        self.assertIn("5 monedas", unicodedata.normalize("NFKC", sub.enviados[-1]["mensaje"]))
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-alex"])
        #la misma persona otra vez enseguida: no se repite
        await client.call(propina("uid-alex", "Alex", 1))
        self.assertEqual(len(sub.enviados), 1)
        await client.call(propina("uid-steve", "Steve", 1))
        self.assertRegex(unicodedata.normalize("NFKC", sub.enviados[-1]["mensaje"]), r"1 moneda(?!s)")
        #apagado con !config gracias-propinas no
        Ajustes(self.db).de("123").poner("gracias-propinas", "no")
        await client.call(propina("uid-notch", "Notch", 3))
        self.assertEqual(len(sub.enviados), 2)

    async def test_afk(self):
        client, sub = self.preparar(espera=0)
        await client.call(evento("hola", autor="uid-alex", nick="Alex"))
        await client.call(evento("!afk comiendo", autor="uid-alex", nick="Alex"))
        self.assertIn("si alguien te menciona", sub.enviados[-1]["mensaje"])
        #alguien le menciona: Bigotes avisa
        await client.call(evento("@Alex ven", menciones=["uid-alex"]))
        self.assertIn("Alex está AFK", sub.enviados[-1]["mensaje"])
        self.assertIn("comiendo", sub.enviados[-1]["mensaje"])
        #al volver a escribir, le dice quién le buscó
        await client.call(evento("ya estoy", autor="uid-alex", nick="Alex"))
        self.assertIn("Te buscaron: Steve", sub.enviados[-1]["mensaje"])

    async def test_un_tag_responde_como_un_comando(self):
        client, sub = self.preparar(espera=0)
        from bot.funciones.utilidades import tags
        tags.crear(self.db, "123", "ip-server", "mc.ejemplo.com", "uid-lider")
        await client.call(evento("!ip-server"))
        self.assertEqual(sub.enviados[-1]["mensaje"], "[C]mc.ejemplo.com")
        #algo que no es comando ni tag no responde
        enviados = len(sub.enviados)
        await client.call(evento("!nada-de-nada"))
        self.assertEqual(len(sub.enviados), enviados)

    async def test_contesta_en_su_muro(self):
        def comentario(cid, uid, nick):
            return {"commentId": cid, "content": "¡hola Bigotes!", "author": {"uid": uid, "nickname": nick}}

        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01),              mock.patch("bot.amino.eventos.constantes.INTERVALO_MIEMBROS", 0):
            client, sub = self.preparar()
            sub.muro = [comentario("c-viejo", "uid-steve", "Steve")]
            await client.call(evento("hola"))
            await asyncio.sleep(0.05)
            #el comentario viejo no se contesta
            self.assertEqual([c for c in sub.comentarios if c.get("respondTo")], [])
            sub.muro = [comentario("c-mio", UID_BOT, "Bigotes"), comentario("c-nuevo", "uid-alex", "Alex"),
                        comentario("c-viejo", "uid-steve", "Steve")]
            await asyncio.sleep(0.05)
        respuestas = [c for c in sub.comentarios if c.get("respondTo")]
        self.assertEqual([r["respondTo"] for r in respuestas], ["c-nuevo"])
        self.assertIn("Alex", respuestas[0]["content"])

    async def test_anuncia_un_logro(self):
        client, sub = self.preparar()
        for _ in range(99):
            self.db.registrar_mensaje(123, "uid-usuario", "Steve")
        await client.call(evento("mi mensaje número cien"))
        self.assertIn("Charlatán", sub.enviados[-1]["mensaje"])

    async def test_partida_por_mensajes(self):
        client, sub = self.preparar(espera=0)
        await client.call(evento("!reto 3raya @Alex", menciones=["uid-alex"]))
        await client.call(evento("!acepto", autor="uid-alex", nick="Alex"))
        #los movimientos se escriben tal cual
        for autor, nick, casilla in [("uid-usuario", "Steve", "1"), ("uid-alex", "Alex", "4"),
                                     ("uid-usuario", "Steve", "2"), ("uid-alex", "Alex", "5")]:
            await client.call(evento(casilla, autor=autor, nick=nick))
            self.assertIn("Te toca", sub.enviados[-1]["mensaje"])
        await client.call(evento("3", autor="uid-usuario", nick="Steve"))
        self.assertIn("Gana Steve", sub.enviados[-1]["mensaje"])
        #ya no hay partida: un número suelto no responde
        enviados = len(sub.enviados)
        await client.call(evento("7", autor="uid-alex", nick="Alex"))
        self.assertEqual(len(sub.enviados), enviados)

    async def test_ajedrez_con_tablero_como_imagen(self):
        client, sub = self.preparar(espera=0, tarjetas=True)
        await client.call(evento("!reto ajedrez @Alex", menciones=["uid-alex"]))
        await client.call(evento("!acepto", autor="uid-alex", nick="Alex"))
        #el tablero va como imagen y menciona a quien le toca
        self.assertEqual(sub.imagenes[-1]["extensions"]["mentionedArray"], [{"uid": "uid-usuario"}])
        await client.call(evento("e2e4", autor="uid-usuario", nick="Steve"))
        self.assertEqual(sub.imagenes[-1]["extensions"]["mentionedArray"], [{"uid": "uid-alex"}])
        self.assertEqual(len(sub.imagenes), 2)

    async def test_domino_con_fichas_por_privado(self):
        client, sub = self.preparar(espera=0)
        await client.call(evento("!reto domino @Alex", menciones=["uid-alex"]))
        await client.call(evento("!acepto", autor="uid-alex", nick="Alex"))
        #cada uno recibe sus fichas en un chat privado nuevo
        self.assertEqual(sorted(p["para"] for p in sub.privados), ["uid-alex", "uid-usuario"])
        self.assertTrue(all(p["mensaje"].startswith("[C]Tus fichas de dominó") for p in sub.privados))
        #y las fichas no salen en el chat
        self.assertNotIn("Tus fichas de dominó", sub.enviados[-1]["mensaje"])
        #la siguiente vez se usa el mismo chat privado, sin abrir otro
        await client.call(evento("!tablero", autor="uid-usuario"))
        self.assertEqual(len(sub.privados), 2)
        self.assertTrue(any(e["chatId"] == "privado-uid-usuario" for e in sub.enviados))

    async def test_boda_entre_dos_mensajes(self):
        client, sub = self.preparar()
        await client.call(evento("!casarse @Alex", menciones=["uid-alex"], message_id="m-1"))
        self.assertEqual(sub.enviados[-1]["menciones"], ["uid-alex"])
        await client.call(evento("!aceptar", autor="uid-alex", nick="Alex", message_id="m-2"))
        self.assertEqual(self.db.pareja("123", "uid-alex").pareja_id, "uid-usuario")

    async def test_perfil_como_tarjeta(self):
        client, sub = self.preparar(tarjetas=True)
        sub.perfiles["uid-usuario"] = {"level": 3, "reputation": 12, "icon": "https://ejemplo/foto.png"}
        sub.perfiles[UID_BOT] = {"icon": "https://ejemplo/bigotes.png"}
        with mock.patch("bot.amino.fotos.descargar_varias", sin_fotos), mock.patch("bot.amino.fotos.precargar"):
            await client.call(evento("!perfil", message_id="msg-1"))
        self.assertEqual(sub.enviados, [])
        mensaje = sub.imagenes[0]
        self.assertTrue(mensaje["ruta"].endswith("/s/chat/thread/chat-1/message"))
        self.assertEqual(mensaje["mediaType"], 100)
        self.assertEqual(mensaje["replyMessageId"], "msg-1")
        self.assertIn(f"ꜰɪᴄʜᴀ ᴅᴇ {mencion('Steve')}", mensaje["content"])
        self.assertTrue(base64.b64decode(mensaje["mediaUploadValue"]).startswith(b"\xff\xd8"))

    async def test_si_falla_la_tarjeta_manda_el_texto(self):
        client, sub = self.preparar(tarjetas=True)
        sub.falla_imagen = True
        with mock.patch("bot.amino.fotos.descargar_varias", sin_fotos), mock.patch("bot.amino.fotos.precargar"):
            await client.call(evento("!perfil"))
        self.assertIn(f"ꜰɪᴄʜᴀ ᴅᴇ {mencion('Steve')}", sub.enviados[0]["mensaje"])
        self.assertIn("ᴍᴇɴꜱᴀᴊᴇꜱ", sub.enviados[0]["mensaje"])

    async def test_voz_como_nota_de_voz(self):
        client, sub = self.preparar()
        Ajustes(self.db).poner("voz", "si")
        voz_comandos.olvidar()
        with mock.patch("bot.funciones.voz.sintesis.nota_de_voz", mock.AsyncMock(return_value=b"\xff\xf1aac")):
            await client.call(evento("!voz hola a todos", message_id="msg-1"))
        self.assertEqual(sub.enviados, [])
        nota = sub.imagenes[0]
        self.assertTrue(nota["ruta"].endswith("/s/chat/thread/chat-1/message"))
        self.assertEqual((nota["type"], nota["mediaType"]), (2, 110))
        self.assertEqual(nota["mediaUploadValueContentType"], "audio/aac")
        self.assertEqual(nota["replyMessageId"], "msg-1")
        self.assertEqual(base64.b64decode(nota["mediaUploadValue"]), b"\xff\xf1aac")

    async def test_si_falla_la_nota_de_voz_manda_lo_que_decia(self):
        client, sub = self.preparar()
        Ajustes(self.db).poner("voz", "si")
        voz_comandos.olvidar()
        sub.falla_imagen = True
        with mock.patch("bot.funciones.voz.sintesis.nota_de_voz", mock.AsyncMock(return_value=b"\xff\xf1aac")):
            await client.call(evento("!voz hola a todos"))
        self.assertIn("hola a todos", sub.enviados[0]["mensaje"])

    async def test_top_como_tarjeta(self):
        client, sub = self.preparar(tarjetas=True)
        sub.ranking = [{"nickname": "Annn", "reputation": 11.98, "level": 3, "icon": "https://ejemplo/a.png"}]
        with mock.patch("bot.amino.fotos.descargar_varias", sin_fotos), mock.patch("bot.amino.fotos.precargar"):
            await client.call(evento("!top"))
        self.assertEqual(len(sub.imagenes), 1)
        self.assertIn("ᴛᴏᴘ ᴅᴇ ʟᴀ ᴄᴏᴍᴜɴɪᴅᴀᴅ", sub.imagenes[0]["content"])

    async def test_bienvenida_en_el_muro_a_quien_entra(self):
        from datetime import datetime

        def miembro(uid, nick):
            ahora = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            return {"uid": uid, "nickname": nick, "createdTime": ahora}

        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01), \
             mock.patch("bot.amino.eventos.constantes.INTERVALO_BIENVENIDAS", 0):
            client, sub = self.preparar()
            sub.recientes = [miembro("uid-viejo", "Viejo")]
            #un mensaje cualquiera: así el bot sabe en qué comunidad está
            await client.call(evento("hola"))
            await asyncio.sleep(0.05)
            #la primera vuelta solo apunta a los que ya estaban
            self.assertEqual(sub.comentarios, [])
            sub.recientes = [miembro("uid-alex", "Alex"), miembro("uid-viejo", "Viejo")]
            await asyncio.sleep(0.05)
        self.assertEqual(len(sub.comentarios), 1)
        self.assertTrue(sub.comentarios[0]["ruta"].endswith("/s/user-profile/uid-alex/comment"))
        self.assertIn("ʙɪᴇɴᴠᴇɴɪᴅᴏ/ᴀ, Alex", sub.comentarios[0]["content"])
        self.assertIn("Todas las normas", sub.comentarios[0]["content"])

    async def test_no_repite_la_bienvenida_del_muro_tras_perder_lo_apuntado(self):
        #Bigotes ya comentó en el muro de Alex, pero arrancó sin tenerlo apuntado (#60)
        def miembro(uid, nick):
            ahora = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            return {"uid": uid, "nickname": nick, "createdTime": ahora}

        with mock.patch("bot.amino.eventos.constantes.INTERVALO_VIGILANCIA", 0.01),              mock.patch("bot.amino.eventos.constantes.INTERVALO_BIENVENIDAS", 0):
            client, sub = self.preparar()
            sub.recientes = [miembro("uid-viejo", "Viejo")]
            await client.call(evento("hola"))
            await asyncio.sleep(0.05)
            sub.muros["uid-alex"] = [{"commentId": "c1", "author": {"uid": UID_BOT}, "content": "Bienvenido"}]
            sub.recientes = [miembro("uid-luna", "Luna"), miembro("uid-alex", "Alex"), miembro("uid-viejo", "Viejo")]
            await asyncio.sleep(0.05)
        #a Alex no se le repite; a Luna, que no tenía nada de Bigotes, sí
        rutas = [c["ruta"] for c in sub.comentarios]
        self.assertEqual(len(rutas), 1)
        self.assertTrue(rutas[0].endswith("/s/user-profile/uid-luna/comment"))

    async def test_staff_por_rol(self):
        client, sub = self.preparar()
        await client.call(evento("!estado", rol=0))
        await client.call(evento("!estado", autor="uid-lider", rol=100))
        self.assertEqual(sub.enviados[0]["mensaje"], v(textos.SOLO_STAFF))
        self.assertIn(INFORME, sub.enviados[1]["mensaje"])

    async def test_staff_sin_rol_en_el_mensaje_lo_consulta(self):
        client, sub = self.preparar()
        sub.roles["uid-curador"] = 101
        await client.call(evento("!estado", autor="uid-curador"))
        await client.call(evento("!estado", autor="uid-miembro"))
        self.assertIn(INFORME, sub.enviados[0]["mensaje"])
        self.assertEqual(sub.enviados[1]["mensaje"], v(textos.SOLO_STAFF))

    async def test_staff_por_lista(self):
        client, sub = self.preparar(staff_ids=frozenset({"uid-amigo"}))
        await client.call(evento("!estado", autor="uid-amigo"))
        self.assertIn(INFORME, sub.enviados[0]["mensaje"])


def aviso_mensaje(texto, chat="chat-1", autor="uid-usuario", comId=123):
    """La notificación push de un mensaje de chat (lo único que llega de los que llevan enlace)."""
    return {"t": 10, "o": {"payload": {"notifType": 18, "ndcId": comId, "tid": chat, "uid": autor,
                                       "aps": {"message": texto, "title": "Steve"}, "msgType": 0}}}


def del_historial(texto, message_id, autor="uid-usuario", hace=5):
    """Un mensaje tal como lo devuelve el historial del chat, escrito hace unos segundos."""
    escrito = datetime.fromtimestamp(time.time() - hace, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"type": 0, "mediaType": 0, "content": texto, "messageId": message_id,
            "createdTime": escrito, "author": {"uid": autor, "nickname": "Steve"}}


@mock.patch("bot.amino.eventos.constantes.ESPERA_MENSAJE_PERDIDO", 0)
class TestMensajesConEnlace(unittest.IsolatedAsyncioTestCase):
    """Los mensajes con enlace no llegan por el websocket: se recuperan con su notificación."""

    setUp = TestEventos.setUp
    preparar = TestEventos.preparar

    async def test_recupera_del_historial_un_comando_con_enlace(self):
        client, sub = self.preparar()
        texto = "!config normas https://altamino.top/p/NqKtYLXx"
        sub.roles["uid-usuario"] = 101
        sub.historial = [del_historial(texto, "msg-enlace"), del_historial("hola", "msg-viejo", hace=600)]

        await client.call(aviso_mensaje(texto))

        self.assertEqual(len(sub.enviados), 1)
        self.assertEqual(sub.enviados[0]["replyId"], "msg-enlace")
        self.assertEqual(Ajustes(self.db).de(123).valor("normas"), "https://altamino.top/p/NqKtYLXx")
        #si al final también llega por el websocket, no se contesta dos veces
        await client.call(evento(texto, message_id="msg-enlace"))
        self.assertEqual(len(sub.enviados), 1)

    async def test_no_repite_lo_que_ya_llego_por_el_websocket(self):
        client, sub = self.preparar()
        texto = "!ayuda https://altamino.top/p/x"
        await client.call(evento(texto, message_id="msg-1"))
        sub.historial = [del_historial(texto, "msg-1")]

        await client.call(aviso_mensaje(texto))

        self.assertEqual(len(sub.enviados), 1)

    async def test_tras_reconectar_recupera_lo_perdido_en_los_chats_activos(self):
        from zarpa.objects.args import wsEvent
        client, sub = self.preparar()
        bigotes = client.handlers[wsEvent.on_text_message][0].__self__
        sub.roles["uid-usuario"] = 101
        #se estaba hablando en chat-1; el mensaje con enlace no llegó (AltAmino cortó)
        await client.call(evento("hola", chat="chat-1"))
        texto = "!config normas https://altamino.top/p/NqKtYLXx"
        sub.historial = [del_historial(texto, "msg-perdido")]

        client.connection = object()
        self.assertFalse(bigotes.revisar_conexion())  #la primera conexión no es una reconexión
        self.assertFalse(bigotes.revisar_conexion())  #la misma, tampoco
        client.connection = None
        self.assertFalse(bigotes.revisar_conexion())  #cortada, aún sin la nueva
        client.connection = object()
        self.assertTrue(bigotes.revisar_conexion())
        await bigotes.recuperar_tras_reconectar()

        self.assertEqual(Ajustes(self.db).de(123).valor("normas"), "https://altamino.top/p/NqKtYLXx")
        self.assertEqual([e["replyId"] for e in sub.enviados], ["msg-perdido"])
        #una segunda reconexión no lo atiende otra vez
        client.connection = object()
        self.assertTrue(bigotes.revisar_conexion())
        await bigotes.recuperar_tras_reconectar()
        self.assertEqual(len(sub.enviados), 1)

    async def test_tras_reiniciar_usa_los_chats_recientes_de_altamino(self):
        from zarpa.objects.args import wsEvent
        client, sub = self.preparar(comunidad_id="123")
        bigotes = client.handlers[wsEvent.on_text_message][0].__self__
        sub.roles["uid-usuario"] = 101
        texto = "!config normas https://altamino.top/p/NqKtYLXx"
        sub.historial = [del_historial(texto, "msg-primero", hace=3)]
        hace_poco = datetime.fromtimestamp(time.time() - 3, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        hace_mucho = datetime.fromtimestamp(time.time() - 3600, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        chats = [{"threadId": "chat-staff", "latestActivityTime": hace_poco},
                 {"threadId": "chat-dormido", "latestActivityTime": hace_mucho}]
        mirados = []
        historial_real = bigotes.recuperar_del_historial

        async def recuperar(sub_client, com_id, chat_id):
            mirados.append(chat_id)
            return await historial_real(sub_client, com_id, chat_id)

        #recién encendido: Bigotes no ha visto ningún mensaje todavía
        with mock.patch("bot.amino.eventos.mensajes.api.chats_recientes", mock.AsyncMock(return_value=chats)), \
                mock.patch.object(bigotes, "recuperar_del_historial", recuperar):
            await bigotes.recuperar_tras_reconectar()

        self.assertEqual(mirados, ["chat-staff"])
        self.assertEqual(Ajustes(self.db).de(123).valor("normas"), "https://altamino.top/p/NqKtYLXx")

    async def test_sin_enlace_no_mira_el_historial(self):
        client, sub = self.preparar()
        sub.historial = [del_historial("!ayuda", "msg-1")]

        await client.call(aviso_mensaje("!ayuda"))

        self.assertEqual(sub.enviados, [])
        self.assertFalse([p for p in sub.peticiones if "/message" in p[1]])


class TestLogin(unittest.IsolatedAsyncioTestCase):
    async def test_contrasena_mal_da_un_mensaje_claro(self):
        class ClienteFalso:
            async def login(self, email, password):
                raise exceptions.InvalidAccountOrPassword({})

        config = Config(email="a@b.c", password="mal", device_id=None, comunidad_id="")
        with self.assertRaises(SystemExit) as error:
            await iniciar_sesion(ClienteFalso(), config)
        self.assertIn("Correo o contraseña incorrectos", str(error.exception))


if __name__ == "__main__":
    unittest.main()
