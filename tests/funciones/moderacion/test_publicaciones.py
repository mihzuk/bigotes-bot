"""Pruebas de la lógica del automod de publicaciones (sin red)."""

import unittest

from bot.funciones.moderacion import moderacion
from bot.funciones.moderacion import publicaciones as pub
from bot.nucleo.db import BaseDeDatos

AUTOR = {"uid": "u1", "nickname": "Steve", "role": 0, "createdTime": "2026-12-01T00:00:00Z"}


def blog(blog_id: str, uid: str = "u1", **datos) -> dict:
    return {"blogId": blog_id, "title": "Título", "content": "Hola", "author": {**AUTOR, "uid": uid}, **datos}


class Reloj:
    def __init__(self) -> None:
        self.ahora = 1000.0

    def __call__(self) -> float:
        return self.ahora


class TestLeerPublicaciones(unittest.TestCase):
    def test_blog_encuesta_y_quiz(self):
        normal = pub.desde_blog(blog("b1", mediaList=[[100, "https://i/1.jpg", None], [103, "yt", None]]))
        self.assertEqual((normal.tipo, normal.objeto_id, normal.autor_id, normal.autor), (pub.BLOG, "b1", "u1", "Steve"))
        self.assertEqual(normal.imagenes, ("https://i/1.jpg",))
        self.assertEqual((normal.autor_rol, normal.autor_entro), (0, "2026-12-01T00:00:00Z"))
        self.assertEqual(normal.todo_el_texto, "Título\nHola")

        encuesta = pub.desde_blog(blog("b2", polloptList=[{"title": "Sí", "mediaList": [[100, "https://i/2.jpg"]]},
                                                          {"title": "No"}]))
        self.assertEqual(encuesta.tipo, pub.ENCUESTA)
        self.assertEqual(encuesta.texto, "Hola\nSí\nNo")
        self.assertEqual(encuesta.imagenes, ("https://i/2.jpg",))

        quiz = pub.desde_blog(blog("b3", quizQuestionList=[{"title": "¿Qué mob explota?"}]))
        self.assertEqual(quiz.tipo, pub.QUIZ)
        self.assertIn("¿Qué mob explota?", quiz.texto)
        self.assertIsNone(pub.desde_blog({"title": "sin ID"}))

    def test_como_mucho_unas_pocas_imagenes(self):
        muchas = [[100, f"https://i/{n}.jpg"] for n in range(10)]
        self.assertEqual(len(pub.desde_blog(blog("b1", mediaList=muchas)).imagenes), pub.MAX_IMAGENES)

    def test_wiki_y_chat(self):
        wiki = pub.desde_wiki({"itemId": "w1", "label": "Creeper", "content": "Explota",
                               "mediaList": [[100, "https://i/w.jpg"]], "author": AUTOR})
        self.assertEqual((wiki.tipo, wiki.titulo, wiki.imagenes), (pub.WIKI, "Creeper", ("https://i/w.jpg",)))
        self.assertIsNone(pub.desde_wiki({}))

        chat = pub.desde_chat({"threadId": "c1", "title": "Charla", "content": "Normas", "icon": "https://i/c.jpg",
                               "extensions": {"bm": [100, "https://i/fondo.jpg", None], "announcement": "Aviso",
                                              "creatorUid": "u9"}})
        self.assertEqual((chat.tipo, chat.autor_id, chat.autor_rol), (pub.CHAT, "u9", None))
        self.assertEqual(chat.imagenes, ("https://i/c.jpg", "https://i/fondo.jpg"))
        self.assertEqual(chat.texto, "Normas\nAviso")
        self.assertIsNone(pub.desde_chat({}))


class TestNuevas(unittest.TestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)

    def test_la_primera_vez_solo_apunta_y_despues_da_las_nuevas(self):
        viejas = [pub.desde_blog(blog("b2")), pub.desde_blog(blog("b1"))]
        self.assertEqual(pub.nuevas(self.db, "123", viejas, "bot"), [])
        recientes = [pub.desde_blog(blog("b4")), pub.desde_blog(blog("b3", uid="bot")), *viejas,
                     pub.desde_wiki({"itemId": "b2", "author": AUTOR})]
        nuevas = pub.nuevas(self.db, "123", recientes, "bot")
        #de la más antigua a la más nueva; sin las del bot; una wiki con el mismo ID es otra cosa
        self.assertEqual([p.clave for p in nuevas], [(pub.WIKI, "b2"), (pub.BLOG, "b4")])
        self.assertEqual(pub.nuevas(self.db, "123", recientes, "bot"), [])
        #cada comunidad lleva su cuenta
        self.assertEqual(pub.nuevas(self.db, "150", recientes, "bot"), [])
        self.assertEqual(pub.nuevas(self.db, "123", [], "bot"), [])


class TestAcciones(unittest.TestCase):
    def test_texto(self):
        publicacion = pub.desde_blog(blog("b1", content="eres un tonto, mira www.spam.com"))
        faltas = pub.revisar_texto(publicacion, {moderacion.PALABRAS, moderacion.ENLACES, moderacion.FLOOD},
                                   ["tonto"], [])
        self.assertEqual({f.filtro for f in faltas}, {moderacion.PALABRAS, moderacion.ENLACES})

    def test_tope_y_la_mas_dura(self):
        self.assertEqual(pub.tope(pub.BANEAR, pub.STRIKE), pub.STRIKE)
        self.assertEqual(pub.tope(pub.OCULTAR, pub.STRIKE), pub.OCULTAR)
        self.assertEqual(pub.tope("otra", pub.STRIKE), pub.AVISAR)
        self.assertEqual(pub.mas_dura(pub.OCULTAR, pub.ADVERTIR), pub.ADVERTIR)
        self.assertEqual(pub.mas_dura(pub.AVISAR, "otra"), pub.AVISAR)

    def test_accion_por_imagen(self):
        self.assertEqual(pub.accion_por_imagen(pub.STRIKE, 0.98, 0), pub.STRIKE)
        #si no llega al umbral de lo elegido, lo más duro a lo que sí llega
        self.assertEqual(pub.accion_por_imagen(pub.STRIKE, 0.92, 0), pub.ADVERTIR)
        self.assertEqual(pub.accion_por_imagen(pub.STRIKE, 0.5, 0), pub.AVISAR)
        #el ban pide dos imágenes distintas
        self.assertEqual(pub.accion_por_imagen(pub.BANEAR, 0.9995, 1), pub.STRIKE)
        self.assertEqual(pub.accion_por_imagen(pub.BANEAR, 0.9995, 2), pub.BANEAR)
        self.assertEqual(pub.accion_por_imagen("otra", 1.0, 2), pub.AVISAR)


class TestOleadas(unittest.TestCase):
    def setUp(self):
        self.reloj = Reloj()
        self.oleadas = pub.Oleadas(self.reloj)

    def apuntar(self, objeto_id: str, autor: str, nueva: bool = False, limite: int = 3):
        return self.oleadas.apuntar("123", pub.Publicacion(pub.BLOG, objeto_id, autor, None, "", ""), nueva, limite)

    def test_flood_de_una_cuenta(self):
        self.assertIsNone(self.apuntar("b1", "u1"))
        self.assertIsNone(self.apuntar("b2", "u1"))
        self.assertFalse(self.oleadas.marcado("123", "u1"))
        oleada = self.apuntar("b3", "u1")
        self.assertEqual((oleada.raid, oleada.cuantas, oleada.autores), (False, 3, ("u1",)))
        self.assertEqual(oleada.publicaciones, ((pub.BLOG, "b1"), (pub.BLOG, "b2"), (pub.BLOG, "b3")))
        self.assertTrue(self.oleadas.marcado("123", "u1"))
        #no se avisa otra vez de lo mismo enseguida, pero sigue marcada
        self.assertIsNone(self.apuntar("b4", "u1"))
        self.assertTrue(self.oleadas.marcado("123", "u1"))
        #pasada la ventana, se olvida
        self.reloj.ahora += pub.VENTANA + 1
        self.assertFalse(self.oleadas.marcado("123", "u1"))
        self.assertIsNone(self.apuntar("b5", "u1"))

    def test_sin_limite_no_hay_flood(self):
        for numero in range(5):
            self.assertIsNone(self.apuntar(f"b{numero}", "u1", limite=0))

    def test_raid_de_cuentas_nuevas(self):
        oleada = None
        for numero in range(pub.RAID_PUBLICACIONES):
            #una cuenta vieja en medio no cuenta para el raid
            self.apuntar(f"v{numero}", "veterano", limite=0)
            oleada = self.apuntar(f"b{numero}", f"nuevo{numero % pub.RAID_CUENTAS}", nueva=True, limite=0)
        self.assertTrue(oleada.raid)
        self.assertEqual(oleada.cuantas, pub.RAID_PUBLICACIONES)
        self.assertEqual(set(oleada.autores), {f"nuevo{n}" for n in range(pub.RAID_CUENTAS)})
        self.assertNotIn((pub.BLOG, "v0"), oleada.publicaciones)
        self.assertTrue(self.oleadas.marcado("123", "nuevo0"))
        self.assertFalse(self.oleadas.marcado("123", "veterano"))


if __name__ == "__main__":
    unittest.main()
