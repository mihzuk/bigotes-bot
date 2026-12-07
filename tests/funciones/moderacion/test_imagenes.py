"""Pruebas del clasificador local sin descargar imágenes ni el modelo."""

import asyncio
import hashlib
import io
import unittest
import unittest.mock as mock

import aiohttp
import numpy as np
from PIL import Image

from bot.funciones.moderacion import imagenes


def imagen_prueba(color="red", tamano=(20, 10)) -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", tamano, color).save(salida, format="PNG")
    return salida.getvalue()


def gif_animado_prueba() -> bytes:
    salida = io.BytesIO()
    cuadros = [Image.new("RGB", (20, 10), color) for color in ("black", "white", "red", "blue", "green")]
    cuadros[0].save(salida, format="GIF", save_all=True, append_images=cuadros[1:], duration=40, loop=0)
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


class SesionFalsa:
    def __init__(self, probabilidades):
        self.probabilidades = probabilidades
        self.entrada = None

    def run(self, _salidas, entradas):
        self.entrada = entradas["image"]
        return [np.asarray([self.probabilidades], dtype=np.float32)]


class TestDescargaYPreprocesamiento(unittest.IsolatedAsyncioTestCase):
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

    def test_prepara_el_tensor_que_espera_el_modelo(self):
        pixeles = imagenes._preprocesar(imagen_prueba())
        self.assertEqual(pixeles.shape, (1, 3, 224, 224))
        self.assertEqual(pixeles.dtype, np.float32)
        self.assertGreater(float(pixeles.max()), 0)
        self.assertLessEqual(float(pixeles.max()), 255)

    def test_inferencia_mapea_clase_y_confianza_y_valida_salidas(self):
        sesion = SesionFalsa([0.03, 0.94, 0.03])
        resultado = imagenes._inferir(sesion, imagenes._preprocesar(imagen_prueba()))
        self.assertEqual(resultado.etiqueta, "NSFW")
        self.assertAlmostEqual(resultado.confianza, 0.94)
        self.assertEqual(sesion.entrada.shape, (1, 3, 224, 224))

        nsfl = imagenes._inferir(SesionFalsa([0.91, 0.05, 0.04]), imagenes._preprocesar(imagen_prueba()))
        self.assertEqual(nsfl.etiqueta, "NSFL")

        for salida_mala in ([0.5, 0.5], [float("nan"), 0.5, 0.5], [1.2, 0.0, 0.0]):
            with self.assertRaises(ValueError):
                imagenes._inferir(SesionFalsa(salida_mala), np.zeros((1, 3, 224, 224), dtype=np.float32))

    def test_rechaza_imagen_malformada_truncada_o_gigante(self):
        with self.assertRaises((OSError, ValueError)):
            imagenes._preprocesar(b"no es una imagen")
        truncada = imagen_prueba()[:20]
        with self.assertRaises((OSError, ValueError)):
            imagenes._preprocesar(truncada)
        with mock.patch("bot.funciones.moderacion.imagenes._tensor_desde_imagen",
                        side_effect=EOFError("truncada")):
            with self.assertRaises(ValueError):
                imagenes._preprocesar_fotogramas(imagen_prueba())
        with mock.patch.object(imagenes, "MAX_PIXELES", 50):
            with self.assertRaises(ValueError):
                imagenes._preprocesar(imagen_prueba(tamano=(20, 10)))

    def test_preprocesa_varios_fotogramas_acotados_en_gifs_animados(self):
        tensores = imagenes._preprocesar_fotogramas(gif_animado_prueba())
        self.assertEqual(len(tensores), imagenes.MAX_FOTOGRAMAS)
        for tensor in tensores:
            self.assertEqual(tensor.shape, (1, 3, 224, 224))


class TestClasificador(unittest.IsolatedAsyncioTestCase):
    async def test_carga_el_modelo_una_vez_y_verifica_su_huella(self):
        datos = b"modelo de prueba"
        huella = hashlib.sha256(datos).hexdigest()
        sesion = object()
        clasificador = imagenes.ClasificadorImagenes()
        with (
            mock.patch.object(imagenes, "MODELO_TAMANO", len(datos)),
            mock.patch.object(imagenes, "MODELO_SHA256", huella),
            mock.patch.object(imagenes, "_descargar", new=mock.AsyncMock(return_value=datos)) as descargar,
            mock.patch("onnxruntime.InferenceSession", return_value=sesion) as crear_sesion,
        ):
            primera, segunda = await asyncio.gather(
                clasificador._obtener_sesion(),
                clasificador._obtener_sesion(),
            )
            self.assertIs(primera, sesion)
            self.assertIs(segunda, sesion)
        descargar.assert_awaited_once()
        crear_sesion.assert_called_once()
        args, kwargs = crear_sesion.call_args
        self.assertEqual(args, (datos,))
        self.assertEqual(kwargs["providers"], ["CPUExecutionProvider"])
        self.assertEqual(kwargs["sess_options"].inter_op_num_threads, 1)
        self.assertGreaterEqual(kwargs["sess_options"].intra_op_num_threads, 1)
        self.assertLessEqual(kwargs["sess_options"].intra_op_num_threads, 2)

    async def test_no_usa_un_modelo_con_huella_incorrecta(self):
        clasificador = imagenes.ClasificadorImagenes()
        with (
            mock.patch.object(imagenes, "MODELO_TAMANO", 3),
            mock.patch.object(imagenes, "MODELO_SHA256", "0" * 64),
            mock.patch.object(imagenes, "_descargar", new=mock.AsyncMock(return_value=b"abc")),
            self.assertRaises(imagenes.ErrorDescarga),
        ):
            await clasificador._obtener_sesion()

    async def test_solo_devuelve_alertas_de_alta_confianza_para_nsfl_o_nsfw(self):
        clasificador = imagenes.ClasificadorImagenes()
        sesiones = [
            SesionFalsa([0.02, 0.93, 0.05]),
            SesionFalsa([0.10, 0.78, 0.12]),
            SesionFalsa([0.02, 0.03, 0.95]),
        ]
        resultados = []
        with mock.patch.object(clasificador, "_obtener_sesion", new=mock.AsyncMock(side_effect=sesiones)):
            for _ in sesiones:
                resultados.append(await clasificador.clasificar(imagen_prueba()))
        self.assertEqual(resultados[0].etiqueta, "NSFW")
        self.assertAlmostEqual(resultados[0].confianza, 0.93)
        self.assertEqual(resultados[1:], [None, None])

    async def test_detecta_nsfw_en_fotograma_posterior_de_gif_animado(self):
        clasificador = imagenes.ClasificadorImagenes()

        class SesionGif:
            def __init__(self):
                self.llamadas = 0

            def run(self, _salidas, _entradas):
                self.llamadas += 1
                if self.llamadas == 3:
                    return [np.asarray([[0.01, 0.96, 0.03]], dtype=np.float32)]
                return [np.asarray([[0.01, 0.02, 0.97]], dtype=np.float32)]

        sesion = SesionGif()
        with mock.patch.object(clasificador, "_obtener_sesion", new=mock.AsyncMock(return_value=sesion)):
            resultado = await clasificador.clasificar(gif_animado_prueba())
        self.assertIsNotNone(resultado)
        self.assertEqual(resultado.etiqueta, "NSFW")
        self.assertAlmostEqual(resultado.confianza, 0.96)

    async def test_imagen_corrupta_no_activa_espera_de_reintento(self):
        clasificador = imagenes.ClasificadorImagenes()
        sesion = SesionFalsa([0.01, 0.95, 0.04])
        with (
            mock.patch.object(clasificador, "_obtener_sesion", new=mock.AsyncMock(return_value=sesion)),
            self.assertLogs("bot", level="WARNING"),
        ):
            self.assertIsNone(await clasificador.clasificar(b"basura"))
            resultado = await clasificador.clasificar(imagen_prueba())
        self.assertIsNotNone(resultado)
        self.assertEqual(resultado.etiqueta, "NSFW")

    async def test_fallo_del_modelo_se_registra_y_no_reintenta_en_cada_imagen(self):
        clasificador = imagenes.ClasificadorImagenes()
        with (
            mock.patch.object(clasificador, "_obtener_sesion",
                              new=mock.AsyncMock(side_effect=aiohttp.ClientError())),
            self.assertLogs("bot", level="WARNING") as avisos,
        ):
            self.assertIsNone(await clasificador.clasificar(imagen_prueba()))
            self.assertIsNone(await clasificador.clasificar(imagen_prueba()))
        self.assertEqual(len(avisos.records), 1)
        self.assertIn("ClientError", avisos.output[0])

    async def test_error_inesperado_del_runtime_se_registra_y_no_rompe_la_tarea(self):
        clasificador = imagenes.ClasificadorImagenes()
        with (
            mock.patch.object(clasificador, "_obtener_sesion",
                              new=mock.AsyncMock(side_effect=RuntimeError("fallo del runtime"))),
            self.assertLogs("bot", level="WARNING") as avisos,
        ):
            resultado = await clasificador.clasificar(imagen_prueba())
        self.assertIsNone(resultado)
        self.assertIn("RuntimeError", avisos.output[0])


if __name__ == "__main__":
    unittest.main()
