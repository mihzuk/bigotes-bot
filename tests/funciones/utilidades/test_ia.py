"""Pruebas de la IA de Bigotes, sin llamar a ningún servicio de verdad."""

import unittest

from bot import comandos, textos
from bot.funciones.utilidades import ia
from bot.nucleo.ajustes import Ajustes
from bot.nucleo.db import BaseDeDatos


class PeticionesFalsas:
    """Hace de servicio de IA: guarda lo que se le manda y contesta lo que se le diga."""

    def __init__(self, estado=200, texto="¡Miau! Usa obsidiana."):
        self.estado = estado
        self.texto = texto
        self.recibidas = []

    async def __call__(self, url, cabeceras, cuerpo):
        self.recibidas.append((url, cabeceras, cuerpo))
        if self.estado != 200:
            return self.estado, {"error": {"message": "algo"}}
        return 200, {"choices": [{"message": {"content": self.texto}}]}


class TestIA(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        self.ajustes = Ajustes(self.db)
        self.peticiones = PeticionesFalsas()
        self.cerebro = ia.IA("clave-de-prueba", "https://ia.ejemplo/chat", "Eres Bigotes.", self.peticiones)

    def contexto(self, texto_args, **datos):
        valores = {"args": texto_args.split(), "autor_id": "uid-steve", "autor_nick": "Steve",
                   "com_id": "123", "db": self.db, "chat_id": "chat-1", "ajustes": self.ajustes,
                   "ia": self.cerebro}
        valores.update(datos)
        return comandos.Contexto(**valores)

    async def preguntar(self, texto, **datos):
        return await comandos.responder("!bigotes " + texto, self.contexto(texto, **datos))

    async def test_apagada_por_defecto(self):
        self.assertEqual(await self.preguntar("hola"), textos.IA_APAGADA)
        self.assertEqual(self.peticiones.recibidas, [])

    async def test_sin_clave(self):
        self.ajustes.poner("ia", "si")
        self.cerebro = ia.IA("", "https://ia.ejemplo/chat", "Eres Bigotes.", self.peticiones)
        self.assertEqual(await self.preguntar("hola"), textos.IA_SIN_CLAVE)

    async def test_contesta_y_manda_lo_justo(self):
        self.ajustes.poner("ia", "si")
        self.assertEqual(await self.preguntar("cómo hago un portal"), "¡Miau! Usa obsidiana.")
        url, cabeceras, cuerpo = self.peticiones.recibidas[0]
        self.assertEqual(url, "https://ia.ejemplo/chat")
        self.assertEqual(cabeceras["Authorization"], "Bearer clave-de-prueba")
        self.assertEqual(cuerpo["model"], "openai/gpt-oss-120b")
        self.assertEqual(cuerpo["reasoning_effort"], "low")
        self.assertEqual(cuerpo["messages"], [{"role": "system", "content": "Eres Bigotes."},
                                              {"role": "user", "content": "Steve: cómo hago un portal"}])

    async def test_recuerda_la_charla_y_olvida(self):
        self.ajustes.poner("ia", "si")
        await self.preguntar("hola")
        await self.preguntar("y ahora?")
        mensajes = self.peticiones.recibidas[1][2]["messages"]
        self.assertEqual([m["role"] for m in mensajes], ["system", "user", "assistant", "user"])
        self.assertEqual(await self.preguntar("olvidar"), textos.IA_OLVIDADA)
        await self.preguntar("otra")
        self.assertEqual(len(self.peticiones.recibidas[2][2]["messages"]), 2)

    async def test_otros_modelos_sin_razonamiento(self):
        self.ajustes.poner("ia", "si")
        self.ajustes.poner("ia-modelo", "llama-3.1-8b-instant")
        await self.preguntar("hola")
        self.assertNotIn("reasoning_effort", self.peticiones.recibidas[0][2])

    async def test_limite_por_persona(self):
        self.ajustes.poner("ia", "si")
        self.ajustes.poner("ia-limite", "2")
        await self.preguntar("una")
        await self.preguntar("dos")
        self.assertEqual(await self.preguntar("tres"),
                         textos.IA_LIMITE_PERSONA.format(limite=2, nombre=textos.nombre("Steve")))
        self.assertEqual(len(self.peticiones.recibidas), 2)
        #otra persona sí puede
        self.assertEqual(await self.preguntar("hola", autor_id="uid-alex"), "¡Miau! Usa obsidiana.")

    async def test_limite_de_la_comunidad(self):
        self.ajustes.poner("ia", "si")
        self.db.ejecutar("INSERT INTO ia_uso (com_id, user_id, dia, usos) VALUES (?, ?, ?, ?)",
                         ("123", "uid-otro", ia.tiempo.hoy().isoformat(), ia.LIMITE_GLOBAL))
        self.assertEqual(await self.preguntar("hola"), textos.IA_LIMITE_GLOBAL)

    async def test_errores_del_servicio(self):
        self.ajustes.poner("ia", "si")
        self.peticiones.estado = 429
        self.assertEqual(await self.preguntar("hola"), textos.IA_SATURADA)
        self.peticiones.estado = 500
        self.assertEqual(await self.preguntar("hola"), textos.IA_FALLO)
        #los fallos no gastan preguntas
        self.assertEqual(ia.usos_hoy(self.db, "123", "uid-steve"), 0)

    async def test_quita_el_razonamiento(self):
        self.ajustes.poner("ia", "si")
        self.peticiones.texto = "<think>pienso</think> Hola, miau."
        self.assertEqual(await self.preguntar("hola"), "Hola, miau.")

    async def test_sin_pregunta(self):
        self.assertEqual(await self.preguntar(""), textos.IA_USO)

    def test_limpiar_pregunta(self):
        texto = "‎‏@Bigotes ‌‬‭ qué comen   los ajolotes?"
        self.assertEqual(ia.limpiar_pregunta(texto, "Bigotes"), "qué comen los ajolotes?")
        self.assertEqual(ia.limpiar_pregunta("@Bigotes Bot, ¿qué tal?"), ", ¿qué tal?")
        self.assertTrue(ia.menciona_a_bigotes("oye @Bigotes Bot, ven"))
        self.assertFalse(ia.menciona_a_bigotes("oye @Alex, ven"))

    def test_la_personalidad_existe(self):
        personalidad = ia.IA("x", "y").personalidad
        self.assertIn("Bigotes", personalidad)

    def test_validar_modelo(self):
        self.assertIsNone(self.ajustes.poner("ia-modelo", "con espacios"))
        self.assertEqual(self.ajustes.poner("ia-modelo", "qwen/qwen3.6-27b"), "qwen/qwen3.6-27b")


if __name__ == "__main__":
    unittest.main()
