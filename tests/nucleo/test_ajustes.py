"""Pruebas: Ajustes, Config."""

import os
import tempfile
import unittest
import unittest.mock as mock

from bot import textos
from bot.nucleo import tiempo
from bot.nucleo.config import cargar_env
from tests.ayudantes import (
    nueva_db,
    responder,
    tearDownModule,  # noqa: F401
)


class TestAjustes(unittest.TestCase):
    def setUp(self):
        from bot.nucleo.ajustes import Ajustes
        from bot.nucleo.config import Config
        self.db = nueva_db()
        #un .env antiguo con las tarjetas apagadas
        self.config = Config(email="", password="", device_id=None, comunidad_id="", tarjetas=False)
        self.ajustes = Ajustes(self.db, self.config)

    def tearDown(self):
        tiempo.usar_zona("America/Bogota")

    def c(self, texto, staff=True):
        return responder(texto, db=self.db, es_staff=staff, ajustes=self.ajustes)

    def test_por_defecto_vale_el_env_y_si_no_el_de_siempre(self):
        self.assertFalse(self.ajustes.si("tarjetas"))
        self.assertTrue(self.ajustes.si("formato"))
        self.assertEqual(self.ajustes.numero("espera"), 3)
        self.assertEqual(self.ajustes.valor("normas"), "")
        from bot.nucleo.ajustes import Ajustes
        self.assertEqual(Ajustes(self.db).valor("tarjetas"), "si")

    def test_cambiar_y_quitar(self):
        self.assertEqual(self.c("!config tarjetas sí"), textos.config_ok("tarjetas", "si", True))
        self.assertIn("✅ sí", self.c("!config tarjetas sí"))
        self.assertTrue(self.ajustes.si("tarjetas"))
        #quitar vuelve a lo del .env
        self.c("!config tarjetas quitar")
        self.assertFalse(self.ajustes.si("tarjetas"))
        self.assertEqual(self.c("!config espera 5"), textos.config_ok("espera", "5", False))
        self.c("!config normas https://altamino.top/blog/normas")
        self.assertEqual(self.ajustes.valor("normas"), "https://altamino.top/blog/normas")
        enlace = "https://altamino.top/c/MinecraftES/tag/presentacion"
        self.c(f"!config tag-presentacion {enlace}")
        self.assertEqual(self.ajustes.valor("tag-presentacion"), enlace)
        self.c("!config tag-presentacion quitar")
        self.assertEqual(self.ajustes.valor("tag-presentacion"), "")

    def test_avisos_de_novedades_de_bigotes_apagados_por_defecto(self):
        self.assertFalse(self.ajustes.si("novedades-bigotes"))
        self.assertEqual(self.c("!config novedades-bigotes si"),
                         textos.config_ok("novedades-bigotes", "si", True))
        self.assertTrue(self.ajustes.si("novedades-bigotes"))

    def test_valores_malos(self):
        for texto in ["!config tarjetas quizas", "!config espera mucho", "!config espera 9999",
                      "!config normas no-es-enlace", "!config tag-presentacion no/es/enlace",
                      "!config zona-horaria Marte/Base"]:
            self.assertTrue(self.c(texto).startswith("Ese valor no sirve"), texto)
        self.assertEqual(self.c("!config nada si"), textos.CONFIG_NO_EXISTE.format(clave="nada"))

    def test_la_zona_se_aplica_al_momento(self):
        self.c("!config zona-horaria Europe/Madrid")
        self.assertEqual(tiempo.ahora().tzinfo.key, "Europe/Madrid")

    def test_menu_y_submenus(self):
        from bot.nucleo.ajustes import AJUSTES, GRUPOS, OCULTOS, grupo_de
        #!config: solo los apartados, para que quepa en una pantalla
        menu = self.c("!config")
        for clave in GRUPOS:
            self.assertIn(f" {clave} ──", menu)
        self.assertNotIn("✅", menu)
        self.assertLessEqual(len(menu.splitlines()), 29)
        #cada submenú, con sus ajustes y nada más
        vistos = set()
        for clave, titulo in GRUPOS.items():
            sub = self.c(f"!config {clave}")
            self.assertLessEqual(len(sub.splitlines()), 29, clave)
            for ajuste in AJUSTES:
                if ajuste in OCULTOS:
                    continue
                if grupo_de(ajuste) == titulo:
                    self.assertIn(ajuste, sub)
                    vistos.add(ajuste)
        #todos los ajustes salen en algún submenú
        self.assertEqual(vistos, set(AJUSTES) - OCULTOS)
        #con tilde también, y los si/no con ✅ y ❌
        moderacion = self.c("!config moderación")
        self.assertIn("❌ automod", moderacion)
        self.assertIn("✅ formato", self.c("!config bigotes"))
        for oculto in ("ia-modelo", ".env", "BOT_"):
            self.assertNotIn(oculto, self.c("!config bigotes") + self.c("!config ia"))
        #!config ia con valor cambia el ajuste, no abre el submenú
        self.assertIn("✅ sí", self.c("!config ia si"))
        #uno solo: para qué sirve y cómo cambiarlo
        uno = self.c("!config despedida")
        self.assertIn("despedida: ❌ no", uno)
        self.assertIn("!config despedida si", uno)
        self.assertEqual(self.c("!config tarjetas si", staff=False), textos.SOLO_STAFF)

    def test_cada_ajuste_tiene_su_frase_corta(self):
        from bot.nucleo.ajustes import AJUSTES, CORTAS
        self.assertEqual(set(CORTAS), set(AJUSTES))
        for clave, corta in CORTAS.items():
            self.assertTrue(0 < len(corta) <= 26, clave)
        self.assertIn("❌ despedida · despedida al salir", self.c("!config bienvenidas"))

    def test_ajuste_de_accion_nsfw_muestra_opciones_y_es_conservador_por_defecto(self):
        self.assertEqual(self.ajustes.valor("anti-raid-imagenes-accion"), "avisar")
        menu = self.c("!config anti-raid-imagenes-accion")
        for opcion in ("avisar", "borrar", "advertir", "strike", "expulsar", "banear"):
            self.assertIn(opcion, menu)
        self.assertIn("dos imágenes distintas", menu)
        self.assertEqual(self.c("!config anti-raid-imagenes-accion banear"),
                         textos.config_ok("anti-raid-imagenes-accion", "banear", False))
        self.assertEqual(self.ajustes.valor("anti-raid-imagenes-accion"), "banear")

    def test_buscar(self):
        muro = self.c("!config buscar MURO")
        self.assertIn("bienvenida-muro", muro)
        self.assertIn("responder-muro", muro)
        self.assertNotIn("automod", muro)
        #sin tildes también, y busca en la explicación
        self.assertIn("anti-raid-silencio", self.c("!config buscar lectura"))
        self.assertEqual(self.c("!config buscar"), textos.CONFIG_BUSCAR_USO)
        self.assertEqual(self.c("!config buscar xyzzy"), textos.CONFIG_BUSCAR_NADA.format(texto="xyzzy"))

    def test_restaurar_un_apartado(self):
        self.c("!config despedida si")
        self.c("!config bienvenida-chat no")
        self.c("!config tema sonic")
        self.c("!config automod si")
        restaurado = self.c("!config restaurar bienvenidas")
        self.assertIn("despedida", restaurado)
        self.assertIn("bienvenida-chat", restaurado)
        self.assertFalse(self.ajustes.si("despedida"))
        self.assertTrue(self.ajustes.si("bienvenida-chat"))
        #los demás apartados no se tocan
        self.assertTrue(self.ajustes.si("automod"))
        self.assertEqual(self.c("!config restaurar bienvenidas"),
                         textos.CONFIG_RESTAURAR_NADA.format(apartado="Bienvenidas"))
        #el tema se queda: se cambia a mano
        self.assertEqual(self.c("!config restaurar comunidad"),
                         textos.CONFIG_RESTAURAR_NADA.format(apartado="Comunidad"))
        self.assertEqual(self.ajustes.valor("tema"), "sonic")
        self.assertTrue(self.c("!config restaurar").startswith("Así:"))
        self.assertTrue(self.c("!config restaurar nada").startswith("Así:"))

    def test_historial(self):
        self.assertEqual(self.c("!config historial"), textos.CONFIG_HISTORIAL_VACIO)
        self.c("!config despedida si")
        #un valor malo o el mismo valor no se apuntan
        self.c("!config espera mucho")
        self.c("!config despedida si")
        self.c("!config espera 5")
        historial = self.c("!config historial")
        self.assertIn("despedida: de ❌ no a ✅ sí", historial)
        self.assertIn("espera: de 3 a 5", historial)
        self.assertEqual(historial.count("Steve"), 2)
        #el más reciente, primero
        self.assertLess(historial.index("espera"), historial.index("despedida"))
        from bot.funciones.staff import historial_config
        for numero in range(historial_config.MAXIMO + 5):
            historial_config.apuntar(self.db, "123", "uid", "Alex", "espera", str(numero), str(numero + 1))
        self.assertEqual(len(historial_config.ultimos(self.db, "123", 100)), historial_config.MAXIMO)


class TestConfig(unittest.TestCase):
    def test_quita_comillas(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, ".env")
            with open(ruta, "w", encoding="utf-8") as archivo:
                archivo.write('#comentario\nPRUEBA_A="con comillas"\nPRUEBA_B=sin comillas\n')
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("PRUEBA_A", None)
                os.environ.pop("PRUEBA_B", None)
                cargar_env(ruta)
                self.assertEqual(os.environ["PRUEBA_A"], "con comillas")
                self.assertEqual(os.environ["PRUEBA_B"], "sin comillas")


if __name__ == "__main__":
    unittest.main()
