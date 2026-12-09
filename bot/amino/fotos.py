"""Descarga de fotos de perfil para las tarjetas, con una pequeña memoria para no repetirlas."""

import asyncio
import logging
import time

import aiohttp

from bot.funciones.moderacion.imagenes import ErrorDescarga, descargar_acotado, url_permitida

log = logging.getLogger("bot")

#cuánto se recuerda una foto ya descargada, y cuántas como mucho
DURACION_MEMORIA = 1800
MAX_FOTOS = 200
#y como mucho tantos bytes entre todas (una foto de perfil suele pesar 50-200 KB)
MAX_BYTES_MEMORIA = 16 * 1024 * 1024
#las fotos más grandes no se descargan (una foto de perfil normal pesa mucho menos)
MAX_BYTES = 3 * 1024 * 1024
ESPERA_MAXIMA = 8
DOMINIOS_MODERACION = ("altamino.top", "aminoapps.com", "narvii.com")
_ultimo_aviso_moderacion = float("-inf")

_memoria: dict[str, tuple[bytes, float]] = {}
#descargas que están en marcha ahora mismo, para no bajar la misma foto dos veces a la vez
_en_curso: dict[str, asyncio.Task] = {}


def _guardada(url: str) -> bytes | None:
    guardada = _memoria.get(url)
    if guardada and time.time() - guardada[1] < DURACION_MEMORIA:
        return guardada[0]
    return None


async def descargar_foto(url: str | None) -> bytes | None:
    """La foto en bytes, o None si no hay enlace o no se pudo descargar (se dibuja la inicial)."""
    if not url or not url.startswith("http"):
        return None
    guardada = _guardada(url)
    if guardada is not None:
        return guardada
    #si ya se está descargando (por ejemplo, por adelantado), se espera a esa descarga
    tarea = _en_curso.get(url)
    if tarea is None:
        tarea = asyncio.create_task(_descargar(url))
        _en_curso[url] = tarea
        tarea.add_done_callback(lambda _: _en_curso.pop(url, None))
    return await asyncio.shield(tarea)


def precargar(url: str | None) -> None:
    """Empieza a descargar una foto en segundo plano, para tenerla lista si luego hace falta.

    Se llama cuando alguien escribe: así su foto ya está cuando pide !perfil o sale en !top.
    """
    if not url or not url.startswith("http") or _guardada(url) is not None or url in _en_curso:
        return
    tarea = asyncio.create_task(_descargar(url))
    _en_curso[url] = tarea
    tarea.add_done_callback(lambda _: _en_curso.pop(url, None))


async def _descargar(url: str) -> bytes | None:
    ahora = time.time()
    try:
        tiempo = aiohttp.ClientTimeout(total=ESPERA_MAXIMA)
        async with aiohttp.ClientSession(timeout=tiempo) as sesion, sesion.get(url) as respuesta:
            if respuesta.status != 200:
                return None
            #se lee por trozos hasta el final (un solo read() puede devolver solo el primero),
            #y se para si pasa del máximo
            partes, total = [], 0
            async for trozo in respuesta.content.iter_chunked(64 * 1024):
                total += len(trozo)
                if total > MAX_BYTES:
                    return None
                partes.append(trozo)
            datos = b"".join(partes)
    except Exception as error:
        #cualquier fallo (red, enlace raro...) deja la foto sin descargar; se dibuja la inicial
        log.warning("No pude descargar una foto de perfil: %s", error)
        return None
    _memoria[url] = (datos, ahora)
    _recortar_memoria()
    return datos


def _recortar_memoria() -> None:
    """Quita las fotos más antiguas hasta quedar dentro de MAX_FOTOS y MAX_BYTES_MEMORIA."""
    total = sum(len(datos) for datos, _ in _memoria.values())
    for url in sorted(_memoria, key=lambda clave: _memoria[clave][1]):
        if len(_memoria) <= MAX_FOTOS and total <= MAX_BYTES_MEMORIA:
            break
        total -= len(_memoria.pop(url)[0])


async def descargar_varias(urls: list[str | None]) -> list[bytes | None]:
    """Varias a la vez, para el ranking."""
    return list(await asyncio.gather(*(descargar_foto(url) for url in urls)))


def _url_permitida(url: str) -> bool:
    return url_permitida(url, DOMINIOS_MODERACION)


async def descargar_imagen_moderacion(url: str | None) -> bytes | None:
    """Descarga temporalmente una imagen de AltAmino, sin cachearla ni escribirla en disco."""
    if not url or not _url_permitida(url):
        _avisar_fallo_moderacion("enlace de imagen no permitido")
        return None
    try:
        return await descargar_acotado(
            url, MAX_BYTES, ESPERA_MAXIMA, DOMINIOS_MODERACION, crear_sesion=aiohttp.ClientSession
        )
    except (aiohttp.ClientError, ErrorDescarga, TimeoutError, ValueError) as error:
        detalle = (
            str(error)
            if isinstance(error, (ErrorDescarga, ValueError))
            else type(error).__name__
        )
        _avisar_fallo_moderacion(detalle)
        return None


def _avisar_fallo_moderacion(detalle: str) -> None:
    global _ultimo_aviso_moderacion
    ahora = time.monotonic()
    if ahora - _ultimo_aviso_moderacion >= 300:
        log.warning("No pude descargar una imagen para moderación: %s", detalle)
        _ultimo_aviso_moderacion = ahora
    else:
        log.debug("Sigue sin estar disponible la descarga de imágenes para moderación: %s", detalle)
