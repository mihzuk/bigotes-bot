"""Pruebas del automod de publicaciones con el cliente de mentira: qué avisa, qué oculta y a
quién sanciona."""

import unittest
import unittest.mock as mock

from bot.funciones.moderacion import moderacion
from bot.funciones.moderacion import publicaciones as pub
from bot.funciones.moderacion.imagenes import ResultadoImagen
from bot.nucleo.ajustes import Ajustes
from bot.nucleo.config import Config
from bot.nucleo.db import BaseDeDatos
from main import crear_cliente
from tests.amino.test_eventos import UID_BOT, SubClientFalso

NUEVA = "2099-01-01T00:00:00Z"
VIEJA = "2020-01-01T00:00:00Z"


def publicacion(objeto_id="b1", autor="u1", texto="Hola", entro=VIEJA, rol=0, tipo=pub.BLOG, imagenes=()):
    return pub.Publicacion(tipo, objeto_id, autor, "Steve", "Mi blog", texto, tuple(imagenes), rol, entro)


class TestPublicaciones(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        config = Config(email="", password="", device_id="0" * 82, comunidad_id="123")
        self.client = crear_cliente(config, self.db)
        self.client.set_userId(UID_BOT)
        self.client.get_joined_communities = mock.AsyncMock(return_value=[])
        self.sub = SubClientFalso()
        self.client.get_community_client = lambda comId=None, aminoId=None: self.sub
        self.bigotes = self.client.handlers["on_image_message"][0].__self__
        self.ajustes = Ajustes(self.db)
        self.ajustes.poner("tema", "minecraft")
        self.db.guardar_ajuste("modlog_chat:123", "staff")
        moderacion.prohibir(self.db, "123", "tonto")

    def poner(self, clave: str, valor: str) -> None:
        self.db.guardar_ajuste(f"config:123:{clave}", valor)

    async def moderar(self, *publicaciones: pub.Publicacion) -> None:
        for una in publicaciones:
            await self.bigotes.moderar_publicacion(self.sub, "123", una)

    def rutas(self, contiene: str) -> list[str]:
        return [p[1] for p in self.sub.peticiones if contiene in p[1]]

    def avisos(self) -> list[str]:
        return [e["mensaje"] for e in self.sub.enviados if e["chatId"] == "staff"]

    async def test_texto_con_palabra_prohibida_solo_avisa(self):
        await self.moderar(publicacion(texto="eres un tonto"), publicacion("b2", texto="todo bien"))
        self.assertEqual(len(self.avisos()), 1)
        self.assertIn("palabra prohibida", self.avisos()[0].lower())
        self.assertIn("solo aviso", self.avisos()[0])
        self.assertEqual(self.rutas("/admin"), [])
        filas = self.db.filas("SELECT tipo, motivo, texto FROM moderacion WHERE user_id = 'u1'")
        self.assertEqual((filas[0]["tipo"], filas[0]["texto"]), (moderacion.PUBLICACION, "Mi blog"))
        self.assertIn("blog b1", filas[0]["motivo"])

    async def test_ocultar_cada_tipo_con_su_boton(self):
        self.poner("automod-publicaciones-accion", "ocultar")
        rutas = {pub.BLOG: "/x123/s/blog/b1/admin", pub.QUIZ: "/x123/s/blog/q1/admin",
                 pub.WIKI: "/x123/s/item/w1/admin", pub.CHAT: "/x123/s/chat/thread/c1/admin"}
        for tipo, ruta in rutas.items():
            with self.subTest(tipo=tipo):
                await self.moderar(publicacion(ruta.split("/")[-2], texto="tonto", tipo=tipo))
                self.assertIn(ruta, self.rutas("/admin"))
        #ocultar no sanciona
        self.assertEqual(self.rutas("/s/notice"), [])

    async def test_por_el_texto_como_mucho_strike(self):
        self.poner("automod-publicaciones-accion", "banear")
        await self.moderar(publicacion(texto="tonto"))
        self.assertEqual(self.rutas("/ban"), [])
        avisos = [p for p in self.sub.peticiones if p[1].endswith("/s/notice")]
        self.assertEqual(avisos[0][2]["noticeType"], 4)
        self.assertIn("strike", self.avisos()[0])

    async def test_nunca_toca_al_staff(self):
        self.poner("automod-publicaciones-accion", "strike")
        await self.moderar(publicacion(texto="tonto", rol=101))
        self.assertEqual((self.avisos(), self.sub.peticiones), ([], []))
        #si el rol de la publicación es viejo y ahora es staff, solo se avisa
        self.sub.roles["u1"] = 100
        await self.moderar(publicacion(texto="tonto"))
        self.assertEqual(self.rutas("/admin"), [])
        self.assertIn("solo aviso", self.avisos()[0])

    async def test_sin_perfil_no_hay_accion_automatica(self):
        self.poner("automod-publicaciones-accion", "ocultar")
        with mock.patch.object(self.sub, "get_user_info", mock.AsyncMock(side_effect=ConnectionError("caído"))):
            await self.moderar(publicacion(texto="tonto"))
        self.assertEqual(self.rutas("/admin"), [])
        self.assertIn("no pude verificar", self.avisos()[0])

    async def test_si_no_puede_ocultar_lo_dice(self):
        self.poner("automod-publicaciones-accion", "ocultar")
        with mock.patch("bot.amino.api.ocultar", mock.AsyncMock(side_effect=PermissionError("403"))):
            await self.moderar(publicacion(texto="tonto"))
        self.assertIn("no pude ocultarlo", self.avisos()[0])

    async def test_imagenes_con_el_clasificador(self):
        self.poner("anti-raid-imagenes-clasificar", "si")
        self.poner("automod-publicaciones-accion", "strike")
        resultados = [None, ResultadoImagen("NSFW", 0.98)]
        with (
            mock.patch("bot.amino.eventos.publicaciones.fotos.descargar_imagen_moderacion",
                       mock.AsyncMock(side_effect=[b"a", None, b"b"])) as descargar,
            mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                       mock.AsyncMock(side_effect=resultados)),
        ):
            await self.moderar(publicacion(imagenes=("https://i/1", "https://i/2", "https://i/3")))
        self.assertEqual(descargar.await_count, 3)
        self.assertIn("/x123/s/blog/b1/admin", self.rutas("/admin"))
        self.assertTrue(self.rutas("/s/notice"))
        self.assertIn("posible NSFW", self.avisos()[0])

    async def test_sin_el_clasificador_no_se_miran_las_imagenes(self):
        with mock.patch("bot.amino.eventos.publicaciones.fotos.descargar_imagen_moderacion",
                        mock.AsyncMock()) as descargar:
            await self.moderar(publicacion(imagenes=("https://i/1",)))
        descargar.assert_not_awaited()
        self.assertEqual(self.avisos(), [])

    async def test_ban_por_imagen_pide_dos_distintas(self):
        self.poner("anti-raid-imagenes-clasificar", "si")
        self.poner("automod-publicaciones-accion", "banear")
        with (
            mock.patch("bot.amino.eventos.publicaciones.fotos.descargar_imagen_moderacion",
                       mock.AsyncMock(side_effect=[b"uno", b"dos"])),
            mock.patch("bot.funciones.moderacion.imagenes.ClasificadorImagenes.clasificar",
                       mock.AsyncMock(return_value=ResultadoImagen("NSFW", 0.9995))),
        ):
            await self.moderar(publicacion("b1", imagenes=("https://i/1",)))
            self.assertEqual(self.rutas("/ban"), [])
            await self.moderar(publicacion("b2", imagenes=("https://i/2",)))
        self.assertEqual(self.rutas("/ban"), ["/x123/s/user-profile/u1/ban"])

    async def test_flood_de_publicaciones_oculta_tambien_las_anteriores(self):
        self.poner("automod-publicaciones-limite", "2")
        self.poner("automod-publicaciones-accion", "ocultar")
        await self.moderar(publicacion("b1"), publicacion("b2"))
        self.assertEqual(sorted(self.rutas("/admin")), ["/x123/s/blog/b1/admin", "/x123/s/blog/b2/admin"])
        self.assertTrue(any("ꜰʟᴏᴏᴅ" in a for a in self.avisos()))
        #mientras dura la oleada, lo siguiente de esa cuenta también se oculta
        await self.moderar(publicacion("b3"))
        self.assertIn("/x123/s/blog/b3/admin", self.rutas("/admin"))

    async def test_raid_de_cuentas_nuevas_puede_banear(self):
        self.poner("automod-publicaciones-accion", "banear")
        self.poner("automod-publicaciones-limite", "0")
        for numero in range(pub.RAID_PUBLICACIONES):
            await self.moderar(publicacion(f"b{numero}", autor=f"n{numero % pub.RAID_CUENTAS}", entro=NUEVA))
        self.assertTrue(any("ʀᴀɪᴅ" in a for a in self.avisos()))
        self.assertIn("/x123/s/user-profile/n2/ban", self.rutas("/ban"))
        self.assertEqual(len(self.rutas("/admin")), pub.RAID_PUBLICACIONES)

    async def test_solo_avisar_no_oculta_la_oleada(self):
        self.poner("automod-publicaciones-limite", "2")
        await self.moderar(publicacion("b1"), publicacion("b2"))
        self.assertEqual(self.rutas("/admin"), [])
        self.assertTrue(self.avisos())

    async def test_sin_modlog_solo_queda_en_el_registro(self):
        self.db.guardar_ajuste("modlog_chat:123", "")
        with self.assertLogs("bot", "WARNING"):
            await self.moderar(publicacion(texto="tonto"))
        self.assertEqual(self.avisos(), [])
        self.assertEqual(len(moderacion.historial(self.db, "123", "u1")), 1)

    async def test_el_vigilante_mira_blogs_wikis_y_chats_nuevos(self):
        self.poner("automod-publicaciones", "si")
        autor = {"uid": "u1", "nickname": "Steve", "role": 0}
        blogs = [[{"blogId": "b0", "title": "viejo", "author": autor}],
                 [{"blogId": "b1", "title": "tonto", "author": autor}, {"blogId": "b0", "author": autor}]]
        with (
            mock.patch("bot.amino.api.blogs_recientes", mock.AsyncMock(side_effect=blogs)),
            mock.patch("bot.amino.api.wikis_recientes", mock.AsyncMock(return_value=[{"itemId": "w1", "author": autor}])),
            mock.patch("bot.amino.api.chats_publicos", mock.AsyncMock(return_value=[{"threadId": "c1", "author": autor}])),
        ):
            await self.bigotes.revisar_publicaciones()
            self.assertEqual(self.avisos(), [])
            self.bigotes.turnos.olvidar()
            await self.bigotes.revisar_publicaciones()
            #sin volver a tocarle el turno, no mira nada
            await self.bigotes.revisar_publicaciones()
        self.assertEqual(len(self.avisos()), 1)
        self.assertIn("tonto", self.avisos()[0])

    async def test_apagado_no_mira_nada(self):
        with mock.patch("bot.amino.api.blogs_recientes", mock.AsyncMock()) as recientes:
            await self.bigotes.revisar_publicaciones()
        recientes.assert_not_awaited()

    async def test_un_fallo_en_una_publicacion_no_para_las_demas(self):
        self.poner("automod-publicaciones", "si")
        autor = {"uid": "u1", "nickname": "Steve", "role": 0}
        self.db.ejecutar("INSERT INTO publicaciones_vistas VALUES ('123', 'blog:viejo', 0)")
        with (
            mock.patch("bot.amino.api.blogs_recientes",
                       mock.AsyncMock(return_value=[{"blogId": "b2", "author": autor}, {"blogId": "b1", "author": autor}])),
            mock.patch("bot.amino.api.wikis_recientes", mock.AsyncMock(return_value=[])),
            mock.patch("bot.amino.api.chats_publicos", mock.AsyncMock(return_value=[])),
            mock.patch.object(self.bigotes, "moderar_publicacion",
                              mock.AsyncMock(side_effect=[RuntimeError("roto"), None])) as moderar,
            self.assertLogs("bot", "ERROR"),
        ):
            await self.bigotes.revisar_publicaciones()
        self.assertEqual(moderar.await_count, 2)


if __name__ == "__main__":
    unittest.main()
