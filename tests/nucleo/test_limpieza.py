"""Pruebas: que los datos y las copias no crezcan sin fin, y lo que no se carga al arrancar."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from bot.amino import fotos
from bot.nucleo import copias, limpieza
from tests.ayudantes import (
    nueva_db,
    tearDownModule,  # noqa: F401
)

RAIZ = Path(__file__).resolve().parents[2]


class TestLimpieza(unittest.TestCase):
    def test_de_lo_visto_guarda_lo_mas_reciente_de_cada_comunidad(self):
        db = nueva_db()
        with mock.patch.dict(limpieza.GUARDAR_VISTOS, {"blogs_vistos": 3, "muro_vistos": 3, "miembros_vistos": 3}):
            for com in ("1", "2"):
                for n in range(5):
                    db.ejecutar("INSERT INTO blogs_vistos (com_id, blog_id, visto) VALUES (?, ?, ?)", (com, f"b{n}", n))
            db.ejecutar("INSERT INTO muro_vistos (com_id, comment_id, visto) VALUES ('1', 'c', 1)")
            self.assertEqual(limpieza.limpiar(db, date(2026, 12, 9)), 4)
        for com in ("1", "2"):
            quedan = [f["blog_id"] for f in db.filas(
                "SELECT blog_id FROM blogs_vistos WHERE com_id = ? ORDER BY visto", (com,))]
            self.assertEqual(quedan, ["b2", "b3", "b4"])
        self.assertEqual(db.fila("SELECT COUNT(*) AS n FROM muro_vistos")["n"], 1)

    def test_lo_de_cada_dia_se_borra_pasado_un_mes(self):
        db = nueva_db()
        for dia in ("2026-10-01", "2026-11-09", "2026-12-09"):
            db.ejecutar("INSERT INTO ia_uso (com_id, user_id, dia, usos) VALUES ('1', 'u', ?, 1)", (dia,))
            db.ejecutar("INSERT INTO regalado (com_id, user_id, dia, valor) VALUES ('1', 'u', ?, 5)", (dia,))
        self.assertEqual(limpieza.limpiar(db, date(2026, 12, 9)), 2)
        for tabla in ("ia_uso", "regalado"):
            dias = [f["dia"] for f in db.filas(f"SELECT dia FROM {tabla} ORDER BY dia")]
            self.assertEqual(dias, ["2026-11-09", "2026-12-09"])

    def test_tamano_de_una_carpeta(self):
        with tempfile.TemporaryDirectory() as carpeta:
            os.makedirs(os.path.join(carpeta, "dentro"))
            Path(carpeta, "a").write_bytes(b"12345")
            Path(carpeta, "dentro", "b").write_bytes(b"123")
            self.assertEqual(limpieza.tamano_carpeta(carpeta), 8)
            with mock.patch("os.path.getsize", side_effect=OSError):
                self.assertEqual(limpieza.tamano_carpeta(carpeta), 0)


class TestCopiasLigeras(unittest.TestCase):
    def test_la_copia_no_lleva_el_botlog(self):
        db = nueva_db()
        db.registrar_mensaje("123", "uid-1", "Alex")
        db.ejecutar("INSERT INTO botlog_mensajes (com_id, chat_id, message_id, autor_id, autor, texto, enviado) "
                    "VALUES ('123', 'c', 'm', 'u', 'Alex', 'hola', 1)")
        with tempfile.TemporaryDirectory() as carpeta:
            self.assertFalse(copias.hecha_hoy(carpeta, "2026-12-09"))
            ruta = copias.copia_de_hoy(db, carpeta, "2026-12-09")
            self.assertTrue(copias.hecha_hoy(carpeta, "2026-12-09"))
            con = sqlite3.connect(ruta)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM botlog_mensajes").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT nickname FROM usuarios").fetchone()[0], "Alex")
            con.close()
        #la base de datos de verdad no se toca
        self.assertEqual(db.fila("SELECT COUNT(*) AS n FROM botlog_mensajes")["n"], 1)

    def test_si_las_copias_no_caben_se_borran_las_mas_viejas_menos_la_de_hoy(self):
        db = nueva_db()
        with tempfile.TemporaryDirectory() as carpeta:
            copias.copia_de_hoy(db, carpeta, "2026-12-01")
            tamano = os.path.getsize(os.path.join(carpeta, "bot-2026-12-01.db"))
            for dia in ("2026-12-02", "2026-12-03"):
                copias.copia_de_hoy(db, carpeta, dia, max_bytes=2 * tamano)
            self.assertEqual(sorted(os.listdir(carpeta)), ["bot-2026-12-02.db", "bot-2026-12-03.db"])
            copias.copia_de_hoy(db, carpeta, "2026-12-04", max_bytes=1)
            self.assertEqual(os.listdir(carpeta), ["bot-2026-12-04.db"])


class TestMemoria(unittest.TestCase):
    def test_la_cache_de_fotos_respeta_el_tope_de_bytes(self):
        self.addCleanup(fotos._memoria.clear)
        fotos._memoria.clear()
        with mock.patch.object(fotos, "MAX_BYTES_MEMORIA", 10):
            for n in range(4):
                fotos._memoria[f"u{n}"] = (b"1234", n)
                fotos._recortar_memoria()
        self.assertEqual(sorted(fotos._memoria), ["u2", "u3"])

    def test_arrancar_no_carga_pyav_ni_edge_tts(self):
        salida = subprocess.run(
            [sys.executable, "-c", "import sys, main; print('av' in sys.modules, 'edge_tts' in sys.modules)"],
            cwd=RAIZ, capture_output=True, text=True, check=True)
        self.assertEqual(salida.stdout.strip(), "False False")


if __name__ == "__main__":
    unittest.main()
