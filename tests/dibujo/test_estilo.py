"""Pruebas: Estilo, EstiloMinecraft, Legibilidad."""

import unicodedata
import unittest

from bot import textos
from bot.dibujo import estilo
from tests.ayudantes import tearDownModule  # noqa: F401


class TestEstilo(unittest.TestCase):
    def test_quitar_formato_solo_al_principio_de_linea(self):
        texto = "[CB]Título\n[I]cursiva\ntexto con [B] en medio"
        self.assertEqual(estilo.quitar_formato(texto), "Título\ncursiva\ntexto con [B] en medio")

    def test_versalitas_respeta_los_huecos_y_quita_tildes(self):
        self.assertEqual(estilo.versalitas("Ficha de {nombre}"), "ꜰɪᴄʜᴀ ᴅᴇ {nombre}")
        self.assertEqual(estilo.versalitas("Día"), "ᴅɪᴀ")

    def test_los_comandos_de_la_ayuda_se_pueden_escribir(self):
        #en la ayuda van en negrita para que se vean (!𝗽𝗲𝗿𝗳𝗶𝗹), y vuelven a ser el comando al
        #normalizarlos: así Bigotes los entiende aunque alguien los copie tal cual
        seccion = textos.AYUDA_SECCIONES["comunidad"]
        self.assertIn("!𝗽𝗲𝗿𝗳𝗶𝗹", seccion)
        self.assertIn("!perfil", unicodedata.normalize("NFKC", seccion))

    def test_los_mensajes_largos_usan_formato(self):
        for texto in (textos.AYUDA, textos.reglas(["Respeta"]), textos.bienvenida("Alex")):
            #empiezan con el título entre picos y llevan la barra de bloques
            self.assertTrue(texto.startswith(f"[CB]{estilo.ABRE} "))
            self.assertIn(estilo.SEPARADOR, texto)


class TestEstiloMinecraft(unittest.TestCase):
    def test_vestir_lo_centra_todo(self):
        self.assertEqual(estilo.vestir("hola"), "[C]hola")
        self.assertEqual(estilo.vestir("[B]negrita\n[CI]ya centrada\n\nlibre"),
                         "[CB]negrita\n[CI]ya centrada\n[C]\n[C]libre")
        #los corchetes que no son códigos se quedan como texto
        self.assertEqual(estilo.vestir("[Perfil|enlace]"), "[C][Perfil|enlace]")

    def test_barra_de_progreso(self):
        self.assertEqual(estilo.barra(5, 7), "▰▰▰▰▰▱▱")
        self.assertEqual(estilo.barra(0, 7), "▱▱▱▱▱▱▱")
        self.assertEqual(estilo.barra(99, 7), "▰▰▰▰▰▰▰")
        self.assertEqual(estilo.barra(1, 0), "▱▱▱▱▱▱▱")


class TestLegibilidad(unittest.TestCase):
    def test_destaca_comandos_y_numeros(self):
        self.assertEqual(estilo.destacar("Escribe !diario y gana 120 esmeraldas"),
                         "Escribe !𝗱𝗶𝗮𝗿𝗶𝗼 y gana 𝟭𝟮𝟬 esmeraldas")
        self.assertEqual(estilo.destacar("Tienes 1.000 (50 %)"), "Tienes 𝟭.𝟬𝟬𝟬 (𝟱𝟬 %)")
        #los números de un comando no se tocan
        self.assertEqual(estilo.destacar("!votar 2"), "!𝘃𝗼𝘁𝗮𝗿 𝟮")
        self.assertEqual(estilo.destacar("!8ball pregunta"), "!𝟴𝗯𝗮𝗹𝗹 pregunta")

    def test_lo_que_no_se_toca(self):
        for texto in ("¡Hola!", "a las 18:00", "el 5/12", "mc.ejemplo.com:25565", "https://a.com/x?id=12",
                      "Steve123", "v1.20"):
            self.assertEqual(estilo.destacar(texto), texto)

    def test_compacta_los_huecos(self):
        lineas = ["", "[CB]Título", "[C]", "", estilo.SEPARADOR, "[C]", "texto", "", ""]
        self.assertEqual(estilo.compactar(lineas), ["[CB]Título", estilo.SEPARADOR, "texto"])

    def test_parte_los_mensajes_largos(self):
        corto = "\n".join(f"[C]línea {i}" for i in range(5))
        self.assertEqual(estilo.partir(corto, 18), [corto])
        largo = "\n".join([*(f"[C]línea {i}" for i in range(12)), estilo.SEPARADOR,
                           *(f"[C]otra {i}" for i in range(12))])
        trozos = estilo.partir(largo, 18)
        self.assertEqual(len(trozos), 2)
        #corta por la sección y no deja el separador colgando al final
        self.assertTrue(trozos[1].startswith("[C]otra 0"))
        self.assertFalse(estilo.es_separador(trozos[0].split("\n")[-1]))
        #nada se pierde
        self.assertEqual(sum(t.count("línea") + t.count("otra") for t in trozos), 24)
        #las líneas largas cuentan como varias en el móvil
        self.assertEqual(estilo.lineas_en_pantalla("[C]" + "x" * 70), 3)
        self.assertEqual(estilo.partir(largo, 0), [largo])


if __name__ == "__main__":
    unittest.main()


class TestEtiquetar(unittest.TestCase):
    def test_etiqueta_la_primera_vez_al_principio(self):
        texto = estilo.etiquetar("¡Alex ha acertado!\nAlex suma 3", "Alex")
        self.assertEqual(texto, f"¡{estilo.mencion('Alex')} ha acertado!\nAlex suma 3")

    def test_solo_el_nombre_entero_y_al_principio(self):
        self.assertIsNone(estilo.etiquetar("Alexandra ha venido", "Alex"))
        self.assertIsNone(estilo.etiquetar("nadie", "Alex"))
        #en una lista larga (como un ranking), más abajo no se etiqueta
        self.assertIsNone(estilo.etiquetar("a\nb\nc\nd\nAlex", "Alex"))
        #si ya estaba mencionado, no se repite
        self.assertIsNone(estilo.etiquetar(f"Hola {estilo.mencion('Alex')}", "Alex"))
        #nicks con símbolos raros también
        self.assertIsNotNone(estilo.etiquetar("Hola ★Neo★ y bienvenido", "★Neo★"))
