"""Pruebas: NormasYStaff."""

import asyncio
import unittest

from bot import comandos, textos
from bot.funciones.comunidad import normas
from tests.ayudantes import (
    SubClientDeMentira,
    contexto,
    nueva_db,
    responder,
    tearDownModule,  # noqa: F401
)


class TestNormasYStaff(unittest.TestCase):
    def setUp(self):
        from bot.funciones.comunidad import equipo
        equipo.olvidar()
        self.db = nueva_db()

    def test_editar_y_mover(self):
        originales = normas.lista(self.db, "123")
        self.assertIn("ahora dice: Sé amable con todos",
                      responder("!regla editar 2 Sé   amable con todos", db=self.db, es_staff=True))
        self.assertEqual(normas.lista(self.db, "123")[1], "Sé amable con todos")
        self.assertEqual(normas.lista(self.db, "123")[0], originales[0])
        self.assertEqual(responder("!regla editar 99 algo", db=self.db, es_staff=True), textos.REGLA_NO_EDITADA)
        self.assertEqual(responder("!regla editar 1 " + "x" * 201, db=self.db, es_staff=True),
                         textos.REGLA_NO_EDITADA)
        #la segunda pasa a ser la primera, y la primera baja a la segunda
        self.assertEqual(responder("!regla mover 2 1", db=self.db, es_staff=True),
                         textos.REGLA_MOVIDA.format(desde="2", hasta="1"))
        self.assertEqual(normas.lista(self.db, "123")[:2], ["Sé amable con todos", originales[0]])
        self.assertEqual(len(normas.lista(self.db, "123")), len(originales))
        self.assertEqual(responder("!regla mover 1 99", db=self.db, es_staff=True), textos.REGLA_NO_EXISTE)
        self.assertEqual(responder("!regla mover uno dos", db=self.db, es_staff=True), textos.REGLA_FORMATO)
        self.assertEqual(responder("!regla editar 1 x", db=self.db), textos.SOLO_STAFF)
        self.assertIn("!regla mover 3 1", responder("!regla", db=self.db, es_staff=True))

    def test_normas_editables(self):
        originales = normas.lista(self.db, "123")
        self.assertEqual(responder("!regla añadir No pidas rangos", db=self.db), textos.SOLO_STAFF)
        self.assertEqual(responder("!regla añadir No pidas rangos", db=self.db, es_staff=True),
                         textos.REGLA_ANADIDA.format(total=len(originales) + 1))
        self.assertIn("No pidas rangos", responder("!reglas", db=self.db))
        self.assertEqual(responder("!regla quitar 1", db=self.db, es_staff=True),
                         textos.REGLA_QUITADA.format(texto=originales[0]))
        self.assertEqual(responder("!regla quitar 99", db=self.db, es_staff=True), textos.REGLA_NO_EXISTE)
        self.assertEqual(responder("!regla añadir " + "x" * 201, db=self.db, es_staff=True),
                         textos.REGLA_NO_ANADIDA)
        responder("!regla restaurar", db=self.db, es_staff=True)
        self.assertEqual(normas.lista(self.db, "123"), originales)

    def test_reglas_con_enlace(self):
        from bot.nucleo.ajustes import Ajustes
        ajustes = Ajustes(self.db)
        ajustes.poner("normas", "https://altamino.top/blog/normas")
        self.assertIn("Todas las normas: https://altamino.top/blog/normas",
                      responder("!reglas", db=self.db, ajustes=ajustes))

    def test_staff(self):
        class Staff(SubClientDeMentira):
            async def make_async_request(self, metodo, ruta, datos=None, **opciones):
                lista = {"leaders": [{"nickname": "Mihzuk"}], "curators": [{"nickname": "Steve"}]}
                tipo = ruta.split("type=")[1].split("&")[0]

                class Json:
                    async def json(self):
                        return {"userProfileList": lista.get(tipo, [])}

                return Json()

        texto = asyncio.run(comandos.responder("!staff", contexto(sub_client=Staff())))
        #cada grupo con su título y un nombre por línea
        self.assertIn("LÍDERES:\n◆ Mihzuk", texto)
        self.assertIn("CURADORES:\n◆ Steve", texto)

    def test_bienvenida_del_chat_corta(self):
        texto = textos.bienvenida("Alex")
        for comando in ("!reglas", "!staff", "!empezar"):
            self.assertIn(comando, texto)
        self.assertLessEqual(len(texto.splitlines()), 8)

    def test_bienvenida_del_muro_completa(self):
        texto = textos.bienvenida_muro("Alex", ["Respeta", "Sin spam", "Minecraft", "Cuarta"],
                                       "https://ejemplo/normas", ["Mihzuk"], [])
        self.assertIn("1. Respeta", texto)
        self.assertNotIn("Cuarta", texto)
        self.assertIn("Todas las normas: https://ejemplo/normas", texto)
        self.assertIn("LÍDERES:\n◆ Mihzuk", texto)
        self.assertNotIn("CURADORES", texto)

    def test_variables_de_la_lista_del_staff(self):
        from bot.funciones.comunidad import bienvenidas
        texto = bienvenidas.rellenar("Líderes:\n{lideres}\nCuradores:\n{curadores}", "Alex",
                                     lideres=["★彡 Ｎａｒｕ 彡★", "Mihzuk"], curadores=["Steve"])
        self.assertEqual(texto, "Líderes:\n◆ ★彡 Ｎａｒｕ 彡★\n◆ Mihzuk\nCuradores:\n◆ Steve")
        self.assertIsNone(bienvenidas.fallo_del_texto("chat", "Hola {usuario}. Staff: {lideres} {curadores}"))


if __name__ == "__main__":
    unittest.main()
