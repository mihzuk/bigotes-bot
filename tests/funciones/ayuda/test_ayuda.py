"""Pruebas: Comandos."""

import re
import unicodedata
import unittest

from bot import comandos, datos, textos
from bot.dibujo import estilo
from bot.funciones.comunidad import normas
from tests.ayudantes import (
    nueva_db,
    responder,
    tearDownModule,  # noqa: F401
)


class TestComandos(unittest.TestCase):
    def test_comandos_conocidos(self):
        self.assertEqual(responder("!ayuda"), textos.AYUDA)
        self.assertEqual(responder("!reglas"), textos.reglas(normas.lista(nueva_db(), "123")))
        consejo = responder("!consejo")
        self.assertTrue(consejo.startswith(textos.TITULO_CONSEJO))
        self.assertIn(consejo.split("\n", 1)[1], datos.cargar("consejos")["consejos"])
        self.assertEqual(responder("!creeper"), textos.CREEPER)

    def test_dado_entre_1_y_6(self):
        for _ in range(50):
            numero = int(re.search(r"\d+", responder("!dado")).group())
            self.assertTrue(1 <= numero <= 6)

    def test_mayusculas_y_argumentos(self):
        self.assertEqual(responder("!AYUDA"), textos.AYUDA)
        self.assertEqual(responder("!ayuda por favor"), textos.AYUDA)

    def test_no_son_comandos(self):
        for texto in ["!r", "!", "hola", "", None, "ayuda", "!desconocido"]:
            self.assertIsNone(responder(texto), texto)

    def test_separa_nombre_y_argumentos(self):
        self.assertEqual(comandos.separar("!Perfil @Alex  hola"), ("perfil", ["@Alex", "hola"]))
        self.assertIsNone(comandos.separar("perfil"))

    def test_la_ayuda_lista_todos_los_comandos(self):
        #si añado un comando y me olvido de ponerlo en la ayuda, esta prueba falla.
        #Cada comando tiene que salir en el menú o en los detalles de !ayuda <comando>
        detalles = "\n".join(textos.DETALLES_AYUDA.values())
        #los comandos del menú van en negrita: se normalizan para buscarlos
        publica = unicodedata.normalize("NFKC", "\n".join([textos.AYUDA, *textos.AYUDA_SECCIONES.values(), detalles]))
        staff = unicodedata.normalize("NFKC", "\n".join([textos.AYUDA_CON_STAFF, textos.AYUDA_STAFF]))
        for nombre, cmd in comandos.COMANDOS.items():
            ayuda = staff if cmd.solo_staff else publica
            self.assertIn(textos.PREFIJO + nombre, ayuda, nombre)

    def test_los_comandos_copiados_en_negrita_funcionan(self):
        normal = responder("!ayuda dado")
        for escrito in ("!𝗮𝘆𝘂𝗱𝗮 dado", "！ayuda dado", "!AYUDA dado"):
            self.assertEqual(responder(escrito), normal, escrito)
        #lo que va detrás del comando no se toca (un nick con letras decoradas llega tal cual)
        from bot.comandos.base import separar
        self.assertEqual(separar("!𝗽𝗲𝗿𝗳𝗶𝗹 𝓐𝓵𝓮𝔁"), ("perfil", ["𝓐𝓵𝓮𝔁"]))
        self.assertIsNone(separar("hola"))

    def test_ayuda_de_un_comando(self):
        respuesta = responder("!ayuda trivia")
        self.assertIn("◆ !𝘁𝗿𝗶𝘃𝗶𝗮 ── preguntas del tema de la comunidad", respuesta)
        self.assertIn("primer intento", respuesta)
        #con el ! delante y en mayúsculas también
        self.assertEqual(responder("!ayuda !TRIVIA"), respuesta)
        #un comando sin detalles enseña solo su línea
        self.assertEqual(responder("!ayuda dado"), "[C]◆ !𝗱𝗮𝗱𝗼 ── tiro un dado con la patita")

    def test_ayuda_de_moderacion_explica_la_guardia_y_los_limites_del_clasificador(self):
        modlog = responder("!ayuda modlog", es_staff=True)
        for detalle in ("chat privado del staff", "!ayuda automod", "!ayuda imagenes"):
            self.assertIn(detalle, modlog)
        self.assertIn("flood", responder("!ayuda automod", es_staff=True))
        imagenes = responder("!ayuda imagenes", es_staff=True)
        for detalle in ("NSFW/NSFL", "dos imágenes distintas", "99,9%", "avisar", "strike", "banear",
                        "fiable al 100%", "omitir imágenes"):
            self.assertIn(detalle, imagenes)

    def test_la_ayuda_del_staff_solo_para_el_staff(self):
        self.assertEqual(responder("!ayuda sortear"), textos.AYUDA)
        self.assertIn("termina el sorteo ya", responder("!ayuda sortear", es_staff=True))

    def test_el_indice_lleva_a_cada_seccion(self):
        indice = responder("!ayuda")
        for clave in ("comunidad", "juegos", "eventos"):
            self.assertIn(clave, indice)
        self.assertIn("!ayuda-juegos", indice)
        #el staff ve además su sección
        self.assertNotIn("!ayuda-staff", indice)
        self.assertIn("!ayuda-staff", responder("!ayuda", es_staff=True))
        #y cabe en un solo mensaje del móvil
        self.assertEqual(len(estilo.partir(estilo.vestir(indice))), 1)

    def test_cada_seccion_con_su_comando(self):
        juegos = responder("!ayuda-juegos")
        self.assertIn("[CB]୨ ᴊᴜᴇɢᴏꜱ ୧", juegos)
        self.assertIn("[C]◆ !𝘁𝗿𝗶𝘃𝗶𝗮 ── preguntas del tema de la comunidad", juegos)
        self.assertNotIn("!reglas", unicodedata.normalize("NFKC", juegos))
        #también con espacio
        self.assertEqual(responder("!ayuda juegos"), juegos)
        self.assertIn("!top-rep", unicodedata.normalize("NFKC", responder("!ayuda-comunidad")))

    def test_la_seccion_del_staff_solo_para_el_staff(self):
        self.assertEqual(responder("!ayuda-staff"), textos.SOLO_STAFF)
        self.assertIn("!borrados", unicodedata.normalize("NFKC", responder("!ayuda-staff", es_staff=True)))
        #sin ser staff, "!ayuda staff" explica el comando !staff (quién es el staff)
        self.assertIn("quién es el staff", responder("!ayuda staff"))

    def test_ayuda_de_comandos_que_no_salen_en_el_menu(self):
        self.assertIn("!top-dia", responder("!ayuda top"))
        self.assertIn("Bigotes delante", responder("!ayuda top-mensajes"))

    def test_titulo_de_seccion_con_varias_palabras(self):
        self.assertEqual(estilo.titulo_seccion("Para todos"), "[CB]୨ ᴘᴀʀᴀ ᴛᴏᴅᴏꜱ ୧")


if __name__ == "__main__":
    unittest.main()
