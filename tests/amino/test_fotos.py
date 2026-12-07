"""Pruebas de descarga acotada de imágenes para la moderación."""

import unittest
import unittest.mock as mock

from bot.amino import fotos


class Cuerpo:
    def __init__(self, partes):
        self.partes = partes

    async def iter_chunked(self, _tamano):
        for parte in self.partes:
            yield parte


class Respuesta:
    def __init__(self, estado=200, cabeceras=None, partes=()):
        self.status = estado
        self.headers = cabeceras or {}
        self.content_length = sum(map(len, partes))
        self.content = Cuerpo(partes)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None


class Sesion:
    def __init__(self, respuestas):
        self.respuestas = iter(respuestas)
        self.pedidas = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def get(self, url, **_):
        self.pedidas.append(url)
        return next(self.respuestas)


class TestDescargaModeracion(unittest.IsolatedAsyncioTestCase):
    def test_url_debe_ser_https_y_de_un_dominio_conocido(self):
        self.assertTrue(fotos._url_permitida("https://cdn.altamino.top/imagen.png"))
        for url in (
            "http://cdn.altamino.top/imagen.png",
            "https://altamino.top.ejemplo.org/imagen.png",
            "https://usuario@altamino.top/imagen.png",
        ):
            self.assertFalse(fotos._url_permitida(url), url)

    async def test_descarga_sin_cache_y_respeta_redireccion_segura(self):
        sesion = Sesion([
            Respuesta(302, {"Location": "https://media.altamino.top/imagen.png"}),
            Respuesta(partes=(b"imagen", b" temporal")),
        ])
        with mock.patch.object(fotos.aiohttp, "ClientSession", return_value=sesion):
            datos = await fotos.descargar_imagen_moderacion("https://cdn.altamino.top/imagen.png")
        self.assertEqual(datos, b"imagen temporal")
        self.assertEqual(len(sesion.pedidas), 2)

    async def test_no_sigue_redireccion_fuera_de_dominio_permitido(self):
        sesion = Sesion([Respuesta(302, {"Location": "https://ejemplo.org/imagen.png"})])
        with (
            mock.patch.object(fotos.aiohttp, "ClientSession", return_value=sesion),
            mock.patch.object(fotos, "_ultimo_aviso_moderacion", float("-inf")),
            self.assertLogs("bot", level="WARNING"),
        ):
            datos = await fotos.descargar_imagen_moderacion("https://cdn.altamino.top/imagen.png")
        self.assertIsNone(datos)
        self.assertEqual(len(sesion.pedidas), 1)

    async def test_rechaza_archivos_mas_grandes_que_el_limite(self):
        sesion = Sesion([Respuesta(partes=(b"demasiado grande",))])
        with (
            mock.patch.object(fotos, "MAX_BYTES", 3),
            mock.patch.object(fotos.aiohttp, "ClientSession", return_value=sesion),
            mock.patch.object(fotos, "_ultimo_aviso_moderacion", float("-inf")),
            self.assertLogs("bot", level="WARNING"),
        ):
            datos = await fotos.descargar_imagen_moderacion("https://cdn.altamino.top/imagen.png")
        self.assertIsNone(datos)


if __name__ == "__main__":
    unittest.main()
