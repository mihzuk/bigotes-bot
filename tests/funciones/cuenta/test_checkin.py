"""Pruebas del check-in diario de Bigotes."""

import asyncio
import unittest
import unittest.mock as mock
from datetime import date

from zarpa.api._async.users import GlobalUsersModule

from bot import comandos, textos
from bot.funciones.cuenta import checkin
from bot.funciones.staff import textos as textos_staff
from bot.nucleo import tiempo
from bot.nucleo.db import BaseDeDatos


class TestCheckIn(unittest.TestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)

    def test_una_vez_al_dia(self):
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 1)):
            self.assertTrue(checkin.toca(self.db, "123"))
            checkin.apuntar(self.db, "123")
            self.assertFalse(checkin.toca(self.db, "123"))
            #en otra comunidad, sí
            self.assertTrue(checkin.toca(self.db, "150"))
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 2)):
            self.assertTrue(checkin.toca(self.db, "123"))

    def test_zona_horaria(self):
        tiempo.usar_zona("America/Bogota")
        self.addCleanup(tiempo.usar_zona, None)
        self.assertEqual(checkin.minutos_zona(), -300)

    def test_resultado(self):
        self.assertEqual(checkin.resultado({"api:statuscode": 0, "consecutiveCheckInDays": 4}), (True, 4))
        self.assertEqual(checkin.resultado({"api:statuscode": 0}), (True, None))
        self.assertEqual(checkin.resultado({"api:statuscode": 3102, "api:message": "ya"}), (False, None))

    def test_premio_de_la_loteria(self):
        self.assertEqual(checkin.premio_loteria({"api:statuscode": 0, "lotteryLog": {"awardValue": 5}}), (True, 5.0))
        self.assertEqual(checkin.premio_loteria({"api:statuscode": 0, "lotteryLog": {"awardValue": 0}}), (True, 0.0))
        self.assertEqual(checkin.premio_loteria({"api:statuscode": 0}), (True, None))
        self.assertEqual(checkin.premio_loteria({"api:statuscode": 3102}), (False, None))

    def test_loteria_de_hoy(self):
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 1)):
            self.assertIsNone(checkin.loteria_de_hoy(self.db, "123"))
            self.assertIsNone(checkin.estado_loteria_de_hoy(self.db, "123"))
            checkin.apuntar_loteria(self.db, "123", 5.0)
            self.assertEqual(checkin.loteria_de_hoy(self.db, "123"), 5.0)
            self.assertEqual(checkin.estado_loteria_de_hoy(self.db, "123"), checkin.LOTERIA_JUGADA)
        #al día siguiente ya no es la de hoy
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 2)):
            self.assertIsNone(checkin.loteria_de_hoy(self.db, "123"))
            self.assertIsNone(checkin.estado_loteria_de_hoy(self.db, "123"))

    def test_estado_loteria_persistente(self):
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 1)):
            checkin.registrar_estado_loteria(self.db, "123", checkin.LOTERIA_FALLIDA)
            self.assertEqual(checkin.estado_loteria_de_hoy(self.db, "123"), checkin.LOTERIA_FALLIDA)

    def test_monedas_reconoce_resultados_anteriores_al_estado(self):
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 1)):
            self.db.guardar_ajuste(checkin.CLAVE_LOTERIA + "123", "2026-12-01:5")
            texto = textos_staff.monedas_bigotes(
                "42",
                checkin.loteria_de_hoy(self.db, "123"),
                checkin.estado_loteria_de_hoy(self.db, "123"),
            )
        self.assertIn("me dio 5 monedas", texto)

    def test_total_monedas(self):
        self.assertEqual(checkin.total_monedas({"totalCoins": 12, "totalCoinsFloat": 12.5}), 12.5)
        self.assertEqual(checkin.total_monedas({"totalCoins": 3}), 3.0)
        self.assertIsNone(checkin.total_monedas({}))

    def test_comando_monedas(self):
        #el cliente general de verdad (el monedero es de la cuenta, no de una comunidad), sin red.
        #AltAmino manda "newUserCoupon": null si no hay cupón: antes rompía la librería
        class Monedero(GlobalUsersModule):
            def __init__(self):
                self.req = self

            async def make_async_request(self, metodo, ruta, datos=None, **opciones):
                class Respuesta:
                    async def json(self):
                        return {"wallet": {"totalCoins": 42, "newUserCoupon": None}}
                return Respuesta()

        cliente = Monedero()

        def pedir(staff, cliente=cliente):
            ctx = comandos.Contexto(args=[], autor_id="uid-1", autor_nick="A", com_id="123", db=self.db,
                                    es_staff=staff, cliente=cliente)
            respuesta = comandos.responder("!monedas", ctx)
            return asyncio.run(respuesta) if asyncio.iscoroutine(respuesta) else respuesta

        self.assertEqual(pedir(False), textos.SOLO_STAFF)
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 1)):
            checkin.apuntar_loteria(self.db, "123", 2.0)
            texto = pedir(True)
        self.assertIn("Monedas: 42", texto)
        self.assertIn("me dio 2 monedas", texto)
        checkin.registrar_estado_loteria(self.db, "123", checkin.LOTERIA_FALLIDA)
        texto = pedir(True, cliente=None)
        self.assertIn("AltAmino dio un error", texto)
        self.assertIn(textos.MONEDAS_ERROR, texto)
        checkin.registrar_estado_loteria(self.db, "123", checkin.CHECKIN_FALLIDO)
        texto = pedir(True, cliente=None)
        self.assertIn("No pude jugar", texto)


    def test_si_falla_lo_reintenta_mas_tarde_el_mismo_dia(self):
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 1)):
            checkin.apuntar(self.db, "123")
            checkin.registrar_estado_loteria(self.db, "123", checkin.CHECKIN_FALLIDO)
            checkin.apuntar_intento(self.db, "123", ahora=1000)
            #justo después no; pasado el tiempo de reintento, sí
            self.assertFalse(checkin.toca(self.db, "123", ahora=1000 + checkin.REINTENTO - 1))
            self.assertTrue(checkin.toca(self.db, "123", ahora=1000 + checkin.REINTENTO))
            #también si lo que falló fue la lotería
            checkin.registrar_estado_loteria(self.db, "123", checkin.LOTERIA_FALLIDA)
            self.assertTrue(checkin.toca(self.db, "123", ahora=1000 + checkin.REINTENTO))
            #como mucho MAX_INTENTOS al día
            for _ in range(checkin.MAX_INTENTOS - 1):
                checkin.apuntar_intento(self.db, "123", ahora=1000)
            self.assertEqual(checkin.intentos_de_hoy(self.db, "123")[0], checkin.MAX_INTENTOS)
            self.assertFalse(checkin.toca(self.db, "123", ahora=10**9))
            #si salió bien, no se repite
            checkin.registrar_estado_loteria(self.db, "123", checkin.LOTERIA_JUGADA)
            self.assertFalse(checkin.toca(self.db, "123", ahora=10**9))
        #al día siguiente, los intentos empiezan de cero
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 2)):
            self.assertEqual(checkin.intentos_de_hoy(self.db, "123")[0], 0)
            self.assertTrue(checkin.toca(self.db, "123"))

    def test_intentos_estropeados_cuentan_como_ninguno(self):
        with mock.patch("bot.nucleo.tiempo.hoy", lambda: date(2026, 12, 1)):
            self.db.guardar_ajuste(checkin.CLAVE_INTENTOS + "123", "2026-12-01:x:y")
            self.assertEqual(checkin.intentos_de_hoy(self.db, "123"), (0, float("-inf")))

    def test_comunidades_unidas_pagina_a_pagina(self):
        from bot.amino import api
        paginas = [[mock.Mock(comId=i) for i in range(1, 3)], [mock.Mock(comId=None)]]
        cliente = mock.Mock(get_joined_communities=mock.AsyncMock(side_effect=paginas))
        self.assertEqual(asyncio.run(api.comunidades_unidas(cliente, por_pagina=2)), ["1", "2"])
        self.assertEqual([c.args for c in cliente.get_joined_communities.await_args_list], [(0, 2), (2, 2)])


if __name__ == "__main__":
    unittest.main()
