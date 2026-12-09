"""Clasificación local de imágenes para avisar al staff, sin conservar su contenido.

El modelo se descarga una sola vez a disco (datos/modelos) y el análisis se hace en un proceso
aparte (trabajador_imagenes.py) que se arranca con la primera imagen y se cierra tras
INACTIVIDAD segundos sin imágenes: así Bigotes no carga numpy ni ONNX Runtime, y la memoria
del modelo vuelve al sistema cuando no se usa.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

import aiohttp

from bot.funciones.moderacion.trabajador_imagenes import ETIQUETAS, ResultadoImagen

__all__ = ["ETIQUETAS", "ClasificadorImagenes", "ErrorDescarga", "ResultadoImagen", "descargar_acotado",
           "mejor_alerta", "url_permitida"]

log = logging.getLogger("bot")

MODELO_REVISION = "a45ace3b3c9ab19aa8c777377c00c3c8a88fc92a"
MODELO_URL = (
    "https://huggingface.co/OwenElliott/image-safety-classifier-l/resolve/"
    f"{MODELO_REVISION}/onnx/image-safety-classifier-l.onnx"
)
MODELO_TAMANO = 111_121_598
MODELO_SHA256 = "1430a5ec72b5f81165b19f352c7183765177b91723c4073df302231de3d91ff3"
MODELO_ARCHIVO = f"image-safety-classifier-l-{MODELO_REVISION[:12]}.onnx"
CARPETA_MODELOS = os.path.join("datos", "modelos")
UMBRAL_AVISO = 0.8
ESPERA_MODELO = 120
ESPERA_REINTENTO = 300
#lo que puede tardar una respuesta del proceso (la primera incluye cargar el modelo)
ESPERA_ANALISIS = 90
#segundos sin imágenes tras los que se cierra el proceso y se libera su memoria
INACTIVIDAD = 600
MAX_REDIRECCIONES = 3
DOMINIOS_MODELO = ("huggingface.co", "hf.co", "hfusercontent.com")
#la carpeta del proyecto, para lanzar el proceso con python -m
RAIZ = Path(__file__).resolve().parents[3]


class ErrorDescarga(Exception):
    """Un recurso externo no se pudo descargar dentro de los límites establecidos."""


class ErrorImagen(ValueError):
    """La imagen no se puede analizar (dañada o demasiado grande): no es culpa del modelo."""


class ErrorAnalisis(RuntimeError):
    """El proceso de análisis falló o se cerró."""


def url_permitida(url: str, dominios: tuple[str, ...]) -> bool:
    try:
        partes = urlsplit(url)
        host = partes.hostname
        puerto = partes.port
    except ValueError:
        return False
    return bool(
        partes.scheme == "https"
        and host
        and not partes.username
        and not partes.password
        and puerto in (None, 443)
        and any(host == dominio or host.endswith(f".{dominio}") for dominio in dominios)
    )


async def descargar_acotado(
    url: str,
    limite: int,
    espera: int,
    dominios: tuple[str, ...],
    crear_sesion: Any = None,
    escribir: Callable[[bytes], object] | None = None,
) -> bytes:
    """Descarga un recurso por HTTPS comprobando dominio permitido, redirecciones y tamaño.

    Con escribir, cada trozo se le pasa según llega (para guardarlo en disco sin tenerlo entero
    en memoria) y se devuelve b"".
    """
    tiempo = aiohttp.ClientTimeout(total=espera)
    fabrica = crear_sesion or aiohttp.ClientSession
    async with fabrica(timeout=tiempo, headers={"User-Agent": "Bigotes"}) as sesion:
        actual = url
        for _ in range(MAX_REDIRECCIONES + 1):
            if not url_permitida(actual, dominios):
                raise ErrorDescarga("el enlace no pertenece a un servidor permitido")
            async with sesion.get(actual, allow_redirects=False) as respuesta:
                if respuesta.status in (301, 302, 303, 307, 308):
                    destino = respuesta.headers.get("Location")
                    if not destino:
                        raise ErrorDescarga("redirección sin destino")
                    actual = urljoin(actual, destino)
                    continue
                if respuesta.status != 200:
                    raise ErrorDescarga(f"respuesta HTTP {respuesta.status}")
                if respuesta.content_length is not None and respuesta.content_length > limite:
                    raise ErrorDescarga("el archivo supera el tamaño permitido")
                partes = []
                total = 0
                async for parte in respuesta.content.iter_chunked(64 * 1024):
                    total += len(parte)
                    if total > limite:
                        raise ErrorDescarga("el archivo supera el tamaño permitido")
                    if escribir is None:
                        partes.append(parte)
                    else:
                        escribir(parte)
                return b"".join(partes)
    raise ErrorDescarga("demasiadas redirecciones")


_descargar = descargar_acotado


def _huella(ruta: Path) -> str:
    huella = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        for parte in iter(lambda: archivo.read(1024 * 1024), b""):
            huella.update(parte)
    return huella.hexdigest()


def mejor_alerta(fotogramas: list[ResultadoImagen]) -> ResultadoImagen | None:
    """El fotograma NSFL o NSFW más seguro por encima de UMBRAL_AVISO, o None si no hay."""
    alertas = [r for r in fotogramas if r.etiqueta in ("NSFL", "NSFW") and r.confianza >= UMBRAL_AVISO]
    return max(alertas, key=lambda r: r.confianza, default=None)


class ClasificadorImagenes:
    """Descarga el modelo una vez y habla con el proceso de análisis, que solo vive mientras
    llegan imágenes."""

    def __init__(self, carpeta: str = CARPETA_MODELOS) -> None:
        self.ruta_modelo = Path(carpeta) / MODELO_ARCHIVO
        self._modelo_listo = False
        self._candado_modelo = asyncio.Lock()
        #una imagen cada vez: el protocolo es de pregunta y respuesta
        self._candado = asyncio.Lock()
        self._proceso: asyncio.subprocess.Process | None = None
        self._vigia: asyncio.Task | None = None
        self._ultimo_uso = 0.0
        self._reintentar_despues = 0.0
        self._ultimo_aviso = float("-inf")

    @property
    def activo(self) -> bool:
        """Si el proceso de análisis está en marcha (ocupando memoria)."""
        return self._proceso is not None and self._proceso.returncode is None

    async def clasificar(self, contenido: bytes) -> ResultadoImagen | None:
        if time.monotonic() < self._reintentar_despues:
            return None
        try:
            fotogramas = await self.analizar(contenido)
        except ErrorImagen as error:
            self._informar_fallo(error, reintentar=False)
            return None
        #una excepción inesperada no debe perder silenciosamente la revisión ni dejar
        #una tarea con "Task exception was never retrieved"
        except Exception as error:
            self._informar_fallo(error, reintentar=True)
            return None
        return mejor_alerta(fotogramas)

    async def analizar(self, contenido: bytes) -> list[ResultadoImagen]:
        """La clase y la confianza de cada fotograma analizado."""
        await self._asegurar_modelo()
        async with self._candado:
            proceso = await self._obtener_proceso()
            assert proceso.stdin is not None and proceso.stdout is not None
            self._ultimo_uso = time.monotonic()
            try:
                proceso.stdin.write(len(contenido).to_bytes(4, "big") + contenido)
                await proceso.stdin.drain()
                linea = await asyncio.wait_for(proceso.stdout.readline(), ESPERA_ANALISIS)
            #si se corta a medias (error, tiempo agotado, cancelación), pregunta y respuesta ya no
            #van a la par: se descarta el proceso y el siguiente empieza limpio
            except BaseException:
                self._descartar_proceso()
                raise
            finally:
                self._ultimo_uso = time.monotonic()
            if not linea:
                self._descartar_proceso()
                raise ErrorAnalisis("el proceso de análisis se cerró (¿falta memoria o el modelo está dañado?)")
        respuesta = json.loads(linea)
        if "error" in respuesta:
            if respuesta.get("imagen"):
                raise ErrorImagen(respuesta["error"])
            raise ErrorAnalisis(respuesta["error"])
        return [ResultadoImagen(str(etiqueta), float(confianza)) for etiqueta, confianza in respuesta["fotogramas"]]

    async def cerrar(self) -> None:
        """Cierra el proceso de análisis (vuelve a arrancar solo con la próxima imagen)."""
        async with self._candado:
            proceso, self._proceso = self._proceso, None
            if proceso is None or proceso.returncode is not None:
                return
            if proceso.stdin is not None:
                proceso.stdin.close()
            try:
                await asyncio.wait_for(proceso.wait(), 5)
            except TimeoutError:
                proceso.kill()
                await proceso.wait()

    def _comando(self) -> list[str]:
        return [sys.executable, "-m", "bot.funciones.moderacion.trabajador_imagenes", str(self.ruta_modelo)]

    async def _obtener_proceso(self) -> asyncio.subprocess.Process:
        if self._proceso is not None and self._proceso.returncode is None:
            return self._proceso
        #la salida de errores va a la consola de Bigotes, por si el proceso falla al arrancar
        self._proceso = await asyncio.create_subprocess_exec(
            *self._comando(), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, cwd=RAIZ)
        if self._vigia is None or self._vigia.done():
            self._vigia = asyncio.create_task(self._vigilar_inactividad())
        return self._proceso

    def _descartar_proceso(self) -> None:
        proceso, self._proceso = self._proceso, None
        if proceso is not None and proceso.returncode is None:
            try:
                proceso.kill()
            except ProcessLookupError:
                pass

    async def _vigilar_inactividad(self) -> None:
        while self.activo:
            await asyncio.sleep(min(60, INACTIVIDAD))
            if self.activo and not self._candado.locked() and time.monotonic() - self._ultimo_uso >= INACTIVIDAD:
                await self.cerrar()
                log.info("Cerré el análisis de imágenes tras %s min sin imágenes (libera su memoria)",
                         INACTIVIDAD // 60)

    async def _asegurar_modelo(self) -> None:
        """Deja el modelo en disco con su huella comprobada (se descarga solo la primera vez)."""
        if self._modelo_listo:
            return
        async with self._candado_modelo:
            if self._modelo_listo:
                return
            ruta = self.ruta_modelo
            if ruta.is_file():
                if ruta.stat().st_size == MODELO_TAMANO and await asyncio.to_thread(_huella, ruta) == MODELO_SHA256:
                    self._modelo_listo = True
                    return
                log.warning("El modelo de imágenes guardado en %s está dañado: lo vuelvo a descargar", ruta)
                ruta.unlink()
            ruta.parent.mkdir(parents=True, exist_ok=True)
            temporal = ruta.with_name(ruta.name + ".descargando")
            huella = hashlib.sha256()
            try:
                with open(temporal, "wb") as archivo:
                    def escribir(parte: bytes) -> None:
                        huella.update(parte)
                        archivo.write(parte)

                    await _descargar(MODELO_URL, MODELO_TAMANO, ESPERA_MODELO, DOMINIOS_MODELO, escribir=escribir)
                if temporal.stat().st_size != MODELO_TAMANO or huella.hexdigest() != MODELO_SHA256:
                    raise ErrorDescarga("el tamaño o la huella SHA-256 del modelo no coincide")
                os.replace(temporal, ruta)
            finally:
                temporal.unlink(missing_ok=True)
            log.info("Modelo de imágenes descargado en %s", ruta)
            self._modelo_listo = True

    def _informar_fallo(self, error: Exception, reintentar: bool) -> None:
        ahora = time.monotonic()
        if reintentar:
            self._reintentar_despues = ahora + ESPERA_REINTENTO
        detalle = str(error) if isinstance(error, (ErrorDescarga, ErrorAnalisis, ValueError)) else type(error).__name__
        if ahora - self._ultimo_aviso >= ESPERA_REINTENTO:
            log.warning("No pude clasificar una imagen para moderación (%s)", detalle)
            self._ultimo_aviso = ahora
        else:
            log.debug("Sigue sin estar disponible el clasificador de imágenes (%s)", detalle)
