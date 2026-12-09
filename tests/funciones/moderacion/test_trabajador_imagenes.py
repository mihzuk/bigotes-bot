"""Pruebas del proceso de análisis de imágenes, sin el modelo real."""

import io
import json
import unittest
import unittest.mock as mock

import numpy as np
from PIL import Image

from bot.funciones.moderacion import trabajador_imagenes as t


def imagen_prueba(color="red", tamano=(20, 10), formato="PNG") -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", tamano, color).save(salida, format=formato)
    return salida.getvalue()


def gif_animado_prueba() -> bytes:
    salida = io.BytesIO()
    cuadros = [Image.new("RGB", (20, 10), color) for color in ("black", "white", "red", "blue", "green")]
    cuadros[0].save(salida, format="GIF", save_all=True, append_images=cuadros[1:], duration=40, loop=0)
    return salida.getvalue()


class SesionFalsa:
    def __init__(self, probabilidades):
        self.probabilidades = probabilidades
        self.entrada = None

    def run(self, _salidas, entradas):
        self.entrada = entradas["image"]
        return [np.asarray([self.probabilidades], dtype=np.float32)]


def peticion(contenido: bytes) -> bytes:
    return len(contenido).to_bytes(4, "big") + contenido


class TestPreprocesamientoEInferencia(unittest.TestCase):
    def test_prepara_el_tensor_que_espera_el_modelo(self):
        pixeles = t._preprocesar(imagen_prueba())
        self.assertEqual(pixeles.shape, (1, 3, 224, 224))
        self.assertEqual(pixeles.dtype, np.float32)
        self.assertGreater(float(pixeles.max()), 0)
        self.assertLessEqual(float(pixeles.max()), 255)

    def test_un_jpeg_grande_se_decodifica_reducido(self):
        tamanos = []
        original = t._tensor_desde_imagen

        def espiar(imagen):
            tamanos.append(imagen.size)
            return original(imagen)

        with mock.patch.object(t, "_tensor_desde_imagen", side_effect=espiar):
            pixeles = t._preprocesar(imagen_prueba(tamano=(2000, 1600), formato="JPEG"))
        self.assertEqual(pixeles.shape, (1, 3, 224, 224))
        self.assertLess(tamanos[0][0], 2000)
        self.assertGreaterEqual(tamanos[0][0], t.TAMANO_BORRADOR[0])

    def test_inferencia_mapea_clase_y_confianza_y_valida_salidas(self):
        sesion = SesionFalsa([0.03, 0.94, 0.03])
        resultado = t._inferir(sesion, t._preprocesar(imagen_prueba()))
        self.assertEqual(resultado.etiqueta, "NSFW")
        self.assertAlmostEqual(resultado.confianza, 0.94)
        self.assertEqual(sesion.entrada.shape, (1, 3, 224, 224))

        nsfl = t._inferir(SesionFalsa([0.91, 0.05, 0.04]), t._preprocesar(imagen_prueba()))
        self.assertEqual(nsfl.etiqueta, "NSFL")

        for salida_mala in ([0.5, 0.5], [float("nan"), 0.5, 0.5], [1.2, 0.0, 0.0]):
            with self.assertRaises(ValueError):
                t._inferir(SesionFalsa(salida_mala), np.zeros((1, 3, 224, 224), dtype=np.float32))

    def test_rechaza_imagen_malformada_truncada_o_gigante(self):
        with self.assertRaises((OSError, ValueError)):
            t._preprocesar(b"no es una imagen")
        with self.assertRaises((OSError, ValueError)):
            t._preprocesar(imagen_prueba()[:20])
        with mock.patch.object(t, "_tensor_desde_imagen", side_effect=EOFError("truncada")):
            with self.assertRaises(ValueError):
                t._preprocesar_fotogramas(imagen_prueba())
        with mock.patch.object(t, "MAX_PIXELES", 50):
            with self.assertRaises(ValueError):
                t._preprocesar(imagen_prueba(tamano=(20, 10)))

    def test_preprocesa_varios_fotogramas_acotados_en_gifs_animados(self):
        tensores = t._preprocesar_fotogramas(gif_animado_prueba())
        self.assertEqual(len(tensores), t.MAX_FOTOGRAMAS)
        for tensor in tensores:
            self.assertEqual(tensor.shape, (1, 3, 224, 224))


class TestRespuestas(unittest.TestCase):
    def test_analizar_devuelve_cada_fotograma_o_el_tipo_de_error(self):
        self.assertEqual(t.analizar(SesionFalsa([0.02, 0.93, 0.05]), imagen_prueba()),
                         {"fotogramas": [["NSFW", mock.ANY]]})
        self.assertEqual(len(t.analizar(SesionFalsa([0.0, 0.0, 1.0]), gif_animado_prueba())["fotogramas"]),
                         t.MAX_FOTOGRAMAS)
        dañada = t.analizar(SesionFalsa([0.0, 0.0, 1.0]), b"basura")
        self.assertTrue(dañada["imagen"])

        class SesionRota:
            def run(self, *_):
                raise RuntimeError("fallo del runtime")

        rota = t.analizar(SesionRota(), imagen_prueba())
        self.assertEqual(rota, {"error": "RuntimeError", "imagen": False})
        invalida = t.analizar(SesionFalsa([0.5, 0.5]), imagen_prueba())
        self.assertFalse(invalida["imagen"])

    def test_atender_contesta_una_linea_por_imagen_hasta_que_se_cierra_la_entrada(self):
        entrada = io.BytesIO(peticion(imagen_prueba()) + peticion(b"basura"))
        salida = io.BytesIO()
        t.atender(entrada, salida, SesionFalsa([0.01, 0.02, 0.97]))
        lineas = [json.loads(linea) for linea in salida.getvalue().splitlines()]
        self.assertEqual(len(lineas), 2)
        self.assertEqual(lineas[0]["fotogramas"][0][0], "SFW")
        self.assertTrue(lineas[1]["imagen"])

    def test_atender_para_con_una_peticion_cortada_o_desmesurada(self):
        for entrada in (peticion(imagen_prueba())[:-5], (t.MAX_ENTRADA + 1).to_bytes(4, "big"), b"\x00\x00"):
            salida = io.BytesIO()
            t.atender(io.BytesIO(entrada), salida, SesionFalsa([0.0, 0.0, 1.0]))
            self.assertEqual(salida.getvalue(), b"")

    def test_la_sesion_se_crea_desde_el_archivo_con_opciones_de_poca_memoria(self):
        import onnxruntime as ort

        with mock.patch("onnxruntime.InferenceSession", return_value="sesion") as crear:
            self.assertEqual(t.crear_sesion("modelo.onnx"), "sesion")
        args, kwargs = crear.call_args
        self.assertEqual(args, ("modelo.onnx",))
        self.assertEqual(kwargs["providers"], ["CPUExecutionProvider"])
        opciones = kwargs["sess_options"]
        self.assertFalse(opciones.enable_cpu_mem_arena)
        self.assertFalse(opciones.enable_mem_pattern)
        self.assertEqual(opciones.get_session_config_entry("session.disable_prepacking"), "1")
        self.assertEqual(opciones.graph_optimization_level, ort.GraphOptimizationLevel.ORT_ENABLE_BASIC)
        self.assertEqual(opciones.inter_op_num_threads, 1)
        self.assertIn(opciones.intra_op_num_threads, (1, 2))

    def test_main_exige_la_ruta_del_modelo(self):
        with self.assertRaises(SystemExit):
            t.main([])


if __name__ == "__main__":
    unittest.main()
