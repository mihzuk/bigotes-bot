"""Que los datos no crezcan sin fin: se hace una vez al día, antes de la copia de seguridad.

- Las tablas de «ya visto» (blogs, comentarios del muro, miembros) solo sirven para no repetir
  con lo más reciente que devuelve AltAmino (las últimas 25 cosas): de cada comunidad se guardan
  las GUARDAR_VISTOS más recientes, de sobra para no repetir nada.
- Lo que cuenta usos por día (misiones, regalos, exploraciones, IA) solo se consulta para hoy:
  se borra lo de hace más de DIAS_POR_DIA días.

Nada de lo que se borra lo ve nadie: ni perfiles, ni esmeraldas, ni historial de moderación.
"""

from __future__ import annotations

import os
from datetime import date, timedelta

#tabla de «ya visto» -> cuántas filas recientes se guardan de cada comunidad
GUARDAR_VISTOS = {"blogs_vistos": 500, "muro_vistos": 500, "miembros_vistos": 2000,
                  "publicaciones_vistas": 1000}
#tablas con una fila por persona y día que solo se consultan para el día de hoy
TABLAS_POR_DIA = ("ia_uso", "misiones", "regalado", "exploraciones_pagadas")
DIAS_POR_DIA = 30


def limpiar(db, hoy: date) -> int:
    """Borra lo que ya no sirve y devuelve cuántas filas quitó."""
    borradas = 0
    limite = (hoy - timedelta(days=DIAS_POR_DIA)).isoformat()
    with db.transaccion() as con:
        for tabla, guardar in GUARDAR_VISTOS.items():
            borradas += con.execute(
                f"DELETE FROM {tabla} WHERE rowid IN (SELECT rowid FROM (SELECT rowid, ROW_NUMBER() OVER "
                f"(PARTITION BY com_id ORDER BY visto DESC, rowid DESC) AS puesto FROM {tabla}) WHERE puesto > ?)",
                (guardar,)).rowcount
        for tabla in TABLAS_POR_DIA:
            borradas += con.execute(f"DELETE FROM {tabla} WHERE dia < ?", (limite,)).rowcount
    return borradas


def tamano_carpeta(carpeta: str) -> int:
    """Lo que ocupa una carpeta con todo lo que tiene dentro, en bytes."""
    total = 0
    for raiz, _, archivos in os.walk(carpeta):
        for nombre in archivos:
            try:
                total += os.path.getsize(os.path.join(raiz, nombre))
            except OSError:
                pass
    return total
