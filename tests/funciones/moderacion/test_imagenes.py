"""Pruebas del clasificador local sin descargar imágenes ni el modelo."""

import asyncio
import hashlib
import io
import shutil
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

import aiohttp
from PIL import Image

from bot.funciones.moderacion import imagenes
from bot.funciones.moderacion.imagenes import ResultadoImagen


def imagen_prueba(color="red", tamano=(20, 10)) -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", tamano, color).save(salida, format="PNG")
    return salida.getvalue()


class CuerpoFalso:
    def __init__(self, partes):
        self.partes = partes

    async def iter_chunked(self, _tamano):
        for parte in self.partes:
            yield parte


class RespuestaFalsa:
    def __init__(self, estado=200, cabeceras=None, partes=(), content_length=None):
        self.status = estado
        self.headers = cabeceras or {}
        self.content_length = sum(map(len, partes)) if content_length is None else content_length
        self.content = CuerpoFalso(partes)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None


class SesionHttpFalsa:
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


#un proceso de análisis de verdad, pero con una sesión falsa en vez del modelo: la imagen roja
#sale NSFW, la verde tarda en contestar, la magenta lo tumba y el resto sale SFW
TRABAJADOR_FALSO = """
import io, os, sys, time
import numpy as np
from PIL import Image
from bot.funciones.moderacion import trabajador_imagenes as t

class Sesion:
    def run(self, _salidas, entradas):
        r, g, b = entradas["image"][0, :, 0, 0]
        if r > 200 and b > 200:
            os._exit(1)
        if g > 200:
            time.sleep(5)
        return [np.asarray([[0.01, 0.97, 0.02] if r > 200 else [0.01, 0.02, 0.97]], dtype=np.float32)]

t.atender(sys.stdin.buffer, sys.stdout.buffer, Sesion())
"""


def descarga_falsa(datos: bytes):
    async def descargar(_url, _limite, _espera, _dominios, crear_sesion=None, escribir=None):
        escribir(datos)
        return b""
    return mock.AsyncMock(side_effect=descargar)


class TestDescarga(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.carpeta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.carpeta, True)

    def test_modelo_de_produccion_esta_fijado_a_l_con_tamano_y_huella(self):
        self.assertEqual(imagenes.MODELO_REVISION, "a45ace3b3c9ab19aa8c777377c00c3c8a88fc92a")
        self.assertIn("image-safety-classifier-l.onnx", imagenes.MODELO_URL)
        self.assertEqual(imagenes.MODELO_TAMANO, 111_121_598)
        self.assertEqual(imagenes.MODELO_SHA256,
                         "1430a5ec72b5f81165b19f352c7183765177b91723c4073df302231de3d91ff3")

    def test_url_permitida_exige_https_sin_credenciales_ni_puerto_raro(self):
        self.assertTrue(imagenes.url_permitida("https://us.aws.cdn.hf.co/modelo.onnx", imagenes.DOMINIOS_MODELO))
        for mala in (
            "http://huggingface.co/modelo.onnx",
            "https://huggingface.co:8443/modelo.onnx",
            "https://user:pass@huggingface.co/modelo.onnx",
            "https://huggingface.co.evil.org/modelo.onnx",
            "https://[no-es-url",
        ):
            self.assertFalse(imagenes.url_permitida(mala, imagenes.DOMINIOS_MODELO), mala)

    async def test_descargar_acotado_valida_redirecciones_estado_y_tamano(self):
        sesion = SesionHttpFalsa([
            RespuestaFalsa(302, {"Location": "https://cdn.hf.co/modelo.onnx"}),
            RespuestaFalsa(partes=(b"ok", b"-bin")),
        ])
        datos = await imagenes.descargar_acotado(
            "https://huggingface.co/m.onnx", 10, 5, imagenes.DOMINIOS_MODELO, crear_sesion=lambda **_: sesion)
        self.assertEqual(datos, b"ok-bin")

        for respuestas in (
            [RespuestaFalsa(302, {})],
            [RespuestaFalsa(302, {"Location": "https://otro-sitio.com/m.onnx"})],
            [RespuestaFalsa(404)],
            [RespuestaFalsa(partes=(b"x",), content_length=100)],
            [RespuestaFalsa(partes=(b"12345", b"67890"))],
            [RespuestaFalsa(302, {"Location": "https://hf.co/1"})] * (imagenes.MAX_REDIRECCIONES + 1),
        ):
            sesion_mala = SesionHttpFalsa(respuestas)
            with self.assertRaises(imagenes.ErrorDescarga):
                await imagenes.descargar_acotado(
                    "https://huggingface.co/m.onnx", 6, 5, imagenes.DOMINIOS_MODELO,
                    crear_sesion=lambda s=sesion_mala, **_: s)

    async def test_descargar_acotado_puede_pasar_los_trozos_sin_juntarlos(self):
        sesion = SesionHttpFalsa([RespuestaFalsa(partes=(b"ok", b"-bin"))])
        trozos = []
        datos = await imagenes.descargar_acotado(
            "https://huggingface.co/m.onnx", 10, 5, imagenes.DOMINIOS_MODELO,
            crear_sesion=lambda **_: sesion, escribir=trozos.append)
        self.assertEqual(datos, b"")
        self.assertEqual(trozos, [b"ok", b"-bin"])

    async def test_el_modelo_se_guarda_en_disco_una_vez_y_se_reutiliza(self):
        datos = b"modelo de prueba"
        with (
            mock.patch.object(imagenes, "MODELO_TAMANO", len(datos)),
            mock.patch.object(imagenes, "MODELO_SHA256", hashlib.sha256(datos).hexdigest()),
            mock.patch.object(imagenes, "_descargar", new=descarga_falsa(datos)) as descargar,
        ):
            clasificador = imagenes.ClasificadorImagenes(self.carpeta)
            await asyncio.gather(clasificador._asegurar_modelo(), clasificador._asegurar_modelo())
            self.assertEqual(clasificador.ruta_modelo.read_bytes(), datos)
            descargar.assert_awaited_once()
            #tras un reinicio, el archivo ya está: solo se comprueba su huella
            await imagenes.ClasificadorImagenes(self.carpeta)._asegurar_modelo()
            descargar.assert_awaited_once()
            #un archivo dañado se vuelve a descargar
            clasificador.ruta_modelo.write_bytes(b"modelo de prueBA")
            await imagenes.ClasificadorImagenes(self.carpeta)._asegurar_modelo()
            self.assertEqual(descargar.await_count, 2)
            self.assertEqual(clasificador.ruta_modelo.read_bytes(), datos)
        self.assertEqual([p.name for p in Path(self.carpeta).iterdir()], [imagenes.MODELO_ARCHIVO])

    async def test_no_guarda_un_modelo_con_huella_incorrecta(self):
        clasificador = imagenes.ClasificadorImagenes(self.carpeta)
        with (
            mock.patch.object(imagenes, "MODELO_TAMANO", 3),
            mock.patch.object(imagenes, "MODELO_SHA256", "0" * 64),
            mock.patch.object(imagenes, "_descargar", new=descarga_falsa(b"abc")),
            self.assertRaises(imagenes.ErrorDescarga),
        ):
            await clasificador._asegurar_modelo()
        self.assertEqual(list(Path(self.carpeta).iterdir()), [])


class TestClasificar(unittest.IsolatedAsyncioTestCase):
    def test_mejor_alerta_solo_cuenta_nsfl_o_nsfw_de_alta_confianza(self):
        r = ResultadoImagen
        self.assertEqual(imagenes.mejor_alerta([r("SFW", 0.99), r("NSFW", 0.85), r("NSFL", 0.93)]), r("NSFL", 0.93))
        self.assertIsNone(imagenes.mejor_alerta([r("NSFW", 0.78), r("SFW", 0.95)]))
        self.assertIsNone(imagenes.mejor_alerta([]))

    async def test_imagen_corrupta_no_activa_espera_de_reintento(self):
        clasificador = imagenes.ClasificadorImagenes()
        respuestas = [imagenes.ErrorImagen("la imagen está dañada"), [ResultadoImagen("NSFW", 0.95)]]
        with (
            mock.patch.object(clasificador, "analizar", new=mock.AsyncMock(side_effect=respuestas)),
            self.assertLogs("bot", level="WARNING"),
        ):
            self.assertIsNone(await clasificador.clasificar(b"basura"))
            self.assertEqual(await clasificador.clasificar(imagen_prueba()), ResultadoImagen("NSFW", 0.95))

    async def test_fallo_del_modelo_se_registra_y_no_reintenta_en_cada_imagen(self):
        clasificador = imagenes.ClasificadorImagenes()
        with (
            mock.patch.object(clasificador, "analizar", new=mock.AsyncMock(side_effect=aiohttp.ClientError())) as analizar,
            self.assertLogs("bot", level="WARNING") as avisos,
        ):
            self.assertIsNone(await clasificador.clasificar(imagen_prueba()))
            self.assertIsNone(await clasificador.clasificar(imagen_prueba()))
        analizar.assert_awaited_once()
        self.assertEqual(len(avisos.records), 1)
        self.assertIn("ClientError", avisos.output[0])

    async def test_error_inesperado_se_registra_y_no_rompe_la_tarea(self):
        clasificador = imagenes.ClasificadorImagenes()
        with (
            mock.patch.object(clasificador, "analizar", new=mock.AsyncMock(side_effect=RuntimeError("x"))),
            self.assertLogs("bot", level="WARNING") as avisos,
        ):
            self.assertIsNone(await clasificador.clasificar(imagen_prueba()))
        self.assertIn("RuntimeError", avisos.output[0])


class TestProcesoDeAnalisis(unittest.IsolatedAsyncioTestCase):
    """Con un proceso de verdad que habla el mismo protocolo que trabajador_imagenes."""

    async def asyncSetUp(self):
        self.clasificador = imagenes.ClasificadorImagenes()
        self.clasificador._modelo_listo = True
        self.clasificador._comando = lambda: [sys.executable, "-c", TRABAJADOR_FALSO]
        self.addAsyncCleanup(self.clasificador.cerrar)

    async def test_clasifica_en_otro_proceso_y_lo_reutiliza(self):
        self.assertFalse(self.clasificador.activo)
        resultado = await self.clasificador.clasificar(imagen_prueba("red"))
        self.assertEqual(resultado.etiqueta, "NSFW")
        self.assertAlmostEqual(resultado.confianza, 0.97, places=5)
        proceso = self.clasificador._proceso
        self.assertTrue(self.clasificador.activo)
        self.assertIsNone(await self.clasificador.clasificar(imagen_prueba("blue")))
        with self.assertRaises(imagenes.ErrorImagen):
            await self.clasificador.analizar(b"basura")
        self.assertIs(self.clasificador._proceso, proceso)
        await self.clasificador.cerrar()
        self.assertFalse(self.clasificador.activo)
        self.assertEqual(proceso.returncode, 0)

    async def test_si_tarda_demasiado_se_descarta_el_proceso_y_el_siguiente_arranca_limpio(self):
        with mock.patch.object(imagenes, "ESPERA_ANALISIS", 0.5), self.assertRaises(TimeoutError):
            await self.clasificador.analizar(imagen_prueba((0, 255, 0)))
        self.assertIsNone(self.clasificador._proceso)
        resultado = await self.clasificador.analizar(imagen_prueba("red"))
        self.assertEqual(resultado[0].etiqueta, "NSFW")

    async def test_si_el_proceso_muere_se_informa_y_se_vuelve_a_arrancar(self):
        with self.assertRaises(imagenes.ErrorAnalisis):
            await self.clasificador.analizar(imagen_prueba("magenta"))
        self.assertIsNone(self.clasificador._proceso)
        self.assertEqual((await self.clasificador.analizar(imagen_prueba("red")))[0].etiqueta, "NSFW")
        #si murió entre dos imágenes, la siguiente lo arranca sin más
        self.clasificador._proceso.kill()
        await self.clasificador._proceso.wait()
        self.assertEqual((await self.clasificador.analizar(imagen_prueba("red")))[0].etiqueta, "NSFW")

    async def test_se_cierra_solo_tras_un_rato_sin_imagenes(self):
        with mock.patch.object(imagenes, "INACTIVIDAD", 0.2), self.assertLogs("bot", level="INFO"):
            await self.clasificador.analizar(imagen_prueba())
            self.assertTrue(self.clasificador.activo)
            await asyncio.wait_for(self.clasificador._vigia, 10)
        self.assertFalse(self.clasificador.activo)


if __name__ == "__main__":
    unittest.main()
