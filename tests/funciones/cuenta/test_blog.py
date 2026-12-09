import unittest

import zarpa
from zarpa.utils import exceptions

from bot.amino import eventos
from bot.funciones.ayuda import textos as textos_ayuda
from bot.funciones.cuenta import blog
from bot.nucleo import temas
from bot.nucleo.config import Config
from bot.nucleo.db import BaseDeDatos
from tests.ayudantes import RespuestaFalsa, SubClientDeMentira

NORMAS = "ndc://x123/blog/normas-1"

CHANGELOG = """# Novedades

Todo lo que cambia en Bigotes, versión a versión.

## [1.2.0](https://github.com/x/y/compare/v1.1.0...v1.2.0) (2026-12-10)


### Novedades

* el blog de Bigotes ([abc1234](https://github.com/x/y/commit/abc1234))
* `!ship` con tarjeta nueva ([def5678](https://github.com/x/y/commit/def5678))

### Arreglos

* el ahorcado acepta tildes ([0a1b2c3](https://github.com/x/y/commit/0a1b2c3))

## 1.1.0 (2026-12-05)

### Novedades

* esto es de la versión anterior
"""


class PruebasTexto(unittest.TestCase):
    def test_novedades_de_la_ultima_version_limpias(self):
        version, lineas = blog.novedades(CHANGELOG)
        self.assertEqual(version, "1.2.0")
        self.assertEqual(lineas, ["El blog de Bigotes", "!ship con tarjeta nueva", "El ahorcado acepta tildes"])

    def test_novedades_filtradas_por_categoria(self):
        changelog = CHANGELOG.replace(
            "### Arreglos",
            "### Rendimiento\n\n* reducir la espera\n\n### Arreglos",
        )
        version, lineas = blog.novedades(changelog, frozenset({"novedades", "arreglos"}))
        self.assertEqual(version, "1.2.0")
        self.assertEqual(lineas, ["El blog de Bigotes", "!ship con tarjeta nueva", "El ahorcado acepta tildes"])

    def test_novedades_sin_changelog(self):
        self.assertEqual(blog.novedades(""), (None, []))

    def test_el_blog_tiene_los_enlaces_de_texto(self):
        texto = blog.contenido(NORMAS, "1.2.0", CHANGELOG)
        self.assertIn(f"[C][NORMAS|{NORMAS}]", texto)
        self.assertIn(f"[C][GITHUB|{blog.REPOSITORIO}]", texto)
        self.assertIn(f"[C][NOVEDADES|{blog.NOVEDADES}]", texto)

    def test_sin_normas_no_pone_ese_enlace(self):
        self.assertNotIn("[NORMAS|", blog.contenido(None, "1.2.0", CHANGELOG))

    def test_sin_tag_configurado_no_pone_el_enlace(self):
        self.assertNotIn("[TAG DE PRESENTACIÓN|", blog.contenido(None, "1.2.0", CHANGELOG))

    def test_pone_el_enlace_del_tag_de_presentacion_configurado(self):
        enlace = "https://altamino.top/c/MinecraftES/tag/presentacion"
        texto = blog.contenido(None, "1.2.0", CHANGELOG, tag_presentacion=enlace)
        self.assertIn(f"[C][TAG DE PRESENTACIÓN|{enlace}]", texto)

    def test_tiene_todas_las_secciones_de_la_ayuda_y_las_novedades(self):
        texto = blog.contenido(NORMAS, "1.2.0", CHANGELOG)
        for titulo, _, _filas in textos_ayuda.SECCIONES_AYUDA.values():
            self.assertIn(blog.estilo.titulo_seccion(titulo), texto)
        self.assertIn("El ahorcado acepta tildes", texto)
        self.assertNotIn("versión anterior", texto)

    def test_explica_cada_comando_y_el_staff(self):
        texto = blog.contenido(NORMAS, "1.2.0", CHANGELOG)
        self.assertIn(blog.estilo.titulo_seccion(textos_ayuda.SECCION_STAFF[0]), texto)
        #la explicación larga de !ayuda filtro, con el formato de siempre
        detalle = blog.estilo.vestir(textos_ayuda.DETALLES_AYUDA["filtro"])
        self.assertIn(detalle, texto)
        for titulo in ("Moderación automática", "Lo que hago solo", "Tus datos", "Código abierto"):
            self.assertIn(blog.estilo.titulo_seccion(titulo), texto)

    def test_cabe_en_un_blog(self):
        #comprobado en vivo: AltAmino guarda entero un blog de 26.797 caracteres
        self.assertLess(len(blog.contenido(NORMAS, "1.2.0", CHANGELOG)), 40000)

    def test_todo_centrado(self):
        for linea in blog.contenido(NORMAS, "1.2.0", CHANGELOG).split("\n"):
            self.assertRegex(linea, r"^\[C[BIUS]*\]")

    def test_si_hay_muchas_novedades_enlaza_al_resto(self):
        muchas = "## 2.0.0\n" + "".join(f"* novedad {chr(97 + i)}\n" for i in range(blog.MAX_NOVEDADES + 3))
        texto = blog.contenido(None, "2.0.0", muchas)
        self.assertIn("Novedad a", texto)
        self.assertNotIn(f"Novedad {chr(97 + blog.MAX_NOVEDADES)}", texto)
        self.assertEqual(texto.count("[NOVEDADES|"), 2)


class PruebasNormas(unittest.TestCase):
    DESTACADOS = [{"blogId": "b1", "title": "¡Bienvenidos!"}, {"blogId": "b2", "title": "REGLAS OFICIALES"}]

    def test_manda_el_enlace_del_staff(self):
        self.assertEqual(blog.enlace_normas("https://altamino.top/x", self.DESTACADOS, 302), "https://altamino.top/x")

    def test_si_no_busca_el_destacado(self):
        self.assertEqual(blog.enlace_normas("", self.DESTACADOS, 302), "ndc://x302/blog/b2")

    def test_sin_nada_no_hay_enlace(self):
        self.assertIsNone(blog.enlace_normas(None, [{"blogId": "b1", "title": "Hola"}], 302))


class PruebasCuandoToca(unittest.TestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)

    def test_publicar_editar_o_nada(self):
        self.assertEqual(blog.que_toca(self.db, 302, "texto"), "publicar")
        blog.apuntar(self.db, 302, "b1", "texto")
        self.assertIsNone(blog.que_toca(self.db, 302, "texto"))
        self.assertEqual(blog.que_toca(self.db, 302, "texto nuevo"), "editar")
        #cada comunidad tiene el suyo
        self.assertEqual(blog.que_toca(self.db, 150, "texto"), "publicar")

    def test_olvidar(self):
        blog.apuntar(self.db, 302, "b1", "texto")
        blog.apuntar(self.db, 302, None)
        self.assertEqual(blog.guardado(self.db, 302), (None, None))


class SubClientBlog(SubClientDeMentira):
    """AltAmino de mentira con blogs: publicar, editar (o que ya no exista) y destacados."""

    def __init__(self):
        super().__init__()
        self.peticiones = []
        self.borrado = False
        #los blogs que AltAmino dice que tiene Bigotes
        self.mios = []

    async def make_async_request(self, metodo, ruta, datos=None, **opciones):
        self.peticiones.append((metodo, ruta, datos))
        if metodo == "GET" and "/s/blog?type=user" in ruta:
            return RespuestaFalsa({"blogList": self.mios})
        if "/feed/featured" in ruta:
            return RespuestaFalsa({"featuredList": [{"refObject": {"blogId": "normas-1", "title": "Normas"}}]})
        if metodo == "POST" and ruta.endswith("/s/blog"):
            return RespuestaFalsa({"blog": {"blogId": f"blog-{len(self.peticiones)}"}})
        if metodo == "POST" and "/s/blog/" in ruta:
            if self.borrado:
                raise exceptions.UnexistentData({"api:message": "The requested data does not exist."})
            return RespuestaFalsa({"api:message": "OK"})
        raise AssertionError(f"petición inesperada {metodo} {ruta}")

    def de_blog(self):
        return [(m, r) for m, r, _ in self.peticiones if "/feed/" not in r and m != "GET"]


class PruebasTenerAlDia(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = BaseDeDatos()
        self.addCleanup(self.db.cerrar)
        config = Config(email="", password="", device_id="0" * 82, comunidad_id="123")
        client = zarpa.AsyncClient(deviceId="0" * 82)
        self.sub = SubClientBlog()
        client.get_community_client = lambda comId=None, aminoId=None: self.sub
        self.bigotes = eventos.registrar(client, config, self.db)
        self.bigotes.ajustes.poner("blog-bigotes", "si")

    async def vuelta(self):
        self.bigotes.turnos.olvidar("blog")
        await self.bigotes.tener_blog_al_dia()

    async def test_apagado_no_hace_nada(self):
        self.bigotes.ajustes.poner("blog-bigotes", "no")
        await self.vuelta()
        self.assertEqual(self.sub.peticiones, [])

    async def test_publica_una_vez_y_luego_solo_edita_si_cambia(self):
        await self.vuelta()
        self.assertEqual(self.sub.de_blog(), [("POST", "/x123/s/blog")])
        _, _, datos = self.sub.peticiones[-1]
        self.assertEqual(datos["title"], blog.TITULO)
        self.assertIn("[NORMAS|ndc://x123/blog/normas-1]", datos["content"])
        blog_id, _ = blog.guardado(self.db, "123")
        self.assertTrue(blog_id)

        await self.vuelta()
        self.assertEqual(len(self.sub.de_blog()), 1)

        self.bigotes.ajustes.poner("normas", "https://altamino.top/normas")
        await self.vuelta()
        self.assertEqual(self.sub.de_blog()[-1], ("POST", f"/x123/s/blog/{blog_id}"))

    async def test_incluye_el_tag_de_presentacion_configurado(self):
        enlace = "https://altamino.top/c/MinecraftES/tag/presentacion"
        self.bigotes.ajustes.poner("tag-presentacion", enlace)
        await self.vuelta()
        _, _, datos = self.sub.peticiones[-1]
        self.assertIn(f"[C][TAG DE PRESENTACIÓN|{enlace}]", datos["content"])

    async def test_si_lo_borraron_lo_vuelve_a_publicar(self):
        await self.vuelta()
        primero, _ = blog.guardado(self.db, "123")
        self.sub.borrado = True
        self.bigotes.ajustes.poner("normas", "https://altamino.top/normas")
        await self.vuelta()
        segundo, _ = blog.guardado(self.db, "123")
        self.assertNotEqual(primero, segundo)
        self.assertEqual(self.sub.de_blog()[-1], ("POST", "/x123/s/blog"))

    async def test_si_ya_lo_tenia_lo_recupera_en_vez_de_repetirlo(self):
        #se perdió el ID guardado, pero el blog sigue en AltAmino: se edita ese
        self.bigotes.client.set_userId("uid-bot")
        self.sub.mios = [{"blogId": "viejo", "title": blog.TITULO, "content": "otro texto",
                          "author": {"uid": "uid-bot"}}]
        await self.vuelta()
        self.assertEqual(self.sub.de_blog(), [("POST", "/x123/s/blog/viejo")])
        self.assertEqual(blog.guardado(self.db, "123")[0], "viejo")

    async def test_si_altamino_no_da_sus_blogs_publica_igual(self):
        self.bigotes.client.set_userId("uid-bot")
        self.sub.mios = None
        await self.vuelta()
        self.assertEqual(self.sub.de_blog(), [("POST", "/x123/s/blog")])

    def test_el_blog_lleva_el_separador_del_tema_entre_parrafos(self):
        tema = temas.leer("prueba", {"nombre": "Prueba", "separador": "[C]~ ✿ ~"})
        #vestir() deja las líneas en blanco como [C]
        self.assertIn("\n[C]\n[C]~ ✿ ~\n[C]\n", blog.contenido(None, tema=tema))


if __name__ == "__main__":
    unittest.main()
