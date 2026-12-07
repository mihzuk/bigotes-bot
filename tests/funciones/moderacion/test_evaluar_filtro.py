"""Pruebas de métricas del evaluador de imágenes."""

import unittest

from tools.evaluar_filtro_imagenes import ALIAS, _metricas


class TestMetricasEvaluador(unittest.TestCase):
    def test_reconoce_las_carpetas_de_revision_manual(self):
        self.assertEqual(ALIAS["aaaaseguras"], "SFW")
        self.assertEqual(ALIAS["aaaaanoseguras"], "NSFW")

    def test_aplica_umbral_y_calcula_metricas_por_categoria(self):
        datos = [
            ("SFW", "SFW", 0.99),
            ("NSFW", "NSFW", 0.95),
            ("NSFW", "NSFW", 0.75),
            ("NSFL", "NSFL", 0.99),
        ]
        informe = _metricas(datos, 0.8)
        self.assertEqual(informe["accuracy"], 0.75)
        self.assertEqual(informe["matriz_confusion"]["NSFW"]["SFW"], 1)
        self.assertEqual(informe["por_clase"]["NSFW"]["recall"], 0.5)


if __name__ == "__main__":
    unittest.main()
