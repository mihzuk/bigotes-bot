"""Copias de seguridad diarias de la base de datos.

Se hace una copia al día en datos/copias/ y se guardan las últimas COPIAS_GUARDADAS, sin pasar
entre todas de MAX_BYTES_COPIAS. La copia usa la copia en caliente de SQLite, así que es segura
aunque el bot esté escribiendo. No lleva lo que guarda !botlog (lo que se escribe en los chats: se
borra solo a las pocas horas y no debe quedarse una semana en las copias), y se compacta.
"""

import logging
import os
import sqlite3

log = logging.getLogger("bot")

#cuántas copias diarias se guardan (una semana)
COPIAS_GUARDADAS = 7
#y como mucho tantos bytes entre todas: si no caben, se borran las más viejas (siempre queda la de hoy)
MAX_BYTES_COPIAS = 300 * 1024 * 1024
#lo que no va en las copias
TABLAS_SIN_COPIA = ("botlog_mensajes", "botlog_borrados", "botlog_avisos")
PREFIJO = "bot-"
EXTENSION = ".db"


def carpeta_de_copias(ruta_db: str) -> str:
    """Las copias van en una carpeta "copias" junto a la base de datos."""
    return os.path.join(os.path.dirname(os.path.abspath(ruta_db)), "copias")


def _copias(carpeta: str) -> list[str]:
    if not os.path.isdir(carpeta):
        return []
    return sorted(n for n in os.listdir(carpeta) if n.startswith(PREFIJO) and n.endswith(EXTENSION))


def _preparar(ruta: str) -> None:
    """Quita de la copia lo que no debe guardarse y la compacta."""
    con = sqlite3.connect(ruta)
    try:
        with con:
            for tabla in TABLAS_SIN_COPIA:
                con.execute(f"DELETE FROM {tabla}")
        con.execute("VACUUM")
    finally:
        con.close()


def hecha_hoy(carpeta: str, dia: str) -> bool:
    return os.path.exists(os.path.join(carpeta, f"{PREFIJO}{dia}{EXTENSION}"))


def copia_de_hoy(db, carpeta: str, dia: str, guardar: int = COPIAS_GUARDADAS,
                 max_bytes: int = MAX_BYTES_COPIAS) -> str | None:
    """Hace la copia del día si aún no existe y borra las más viejas.

    dia es la fecha en formato 2026-11-29. Devuelve la ruta de la copia nueva, o None si ya
    estaba hecha.
    """
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, f"{PREFIJO}{dia}{EXTENSION}")
    if os.path.exists(ruta):
        return None
    #primero a un archivo temporal: si algo falla a mitad, no queda una copia rota con buen nombre
    temporal = ruta + ".tmp"
    db.copiar_a(temporal)
    _preparar(temporal)
    os.replace(temporal, ruta)
    for vieja in _sobrantes(carpeta, guardar, max_bytes):
        try:
            os.remove(os.path.join(carpeta, vieja))
        except OSError as error:
            log.warning("No pude borrar la copia vieja %s: %s", vieja, error)
    return ruta


def _sobrantes(carpeta: str, guardar: int, max_bytes: int) -> list[str]:
    """Las copias a borrar: las que pasan de guardar y, de las más viejas a las más nuevas, las que
    no caben en max_bytes (la más nueva se queda siempre)."""
    todas = _copias(carpeta)
    sobran, quedan = todas[:-guardar], todas[-guardar:]
    tamanos = {n: os.path.getsize(os.path.join(carpeta, n)) for n in quedan}
    total = sum(tamanos.values())
    for nombre in quedan[:-1]:
        if total <= max_bytes:
            break
        sobran.append(nombre)
        total -= tamanos[nombre]
    return sobran
