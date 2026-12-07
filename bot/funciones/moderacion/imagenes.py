"""Clasificación local de imágenes para avisar al staff, sin conservar su contenido."""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import math
import os
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin, urlsplit

import aiohttp

if TYPE_CHECKING:
    import numpy as np
    import onnxruntime as ort

log = logging.getLogger("bot")

MODELO_REVISION = "a45ace3b3c9ab19aa8c777377c00c3c8a88fc92a"
MODELO_URL = (
    "https://huggingface.co/OwenElliott/image-safety-classifier-l/resolve/"
    f"{MODELO_REVISION}/onnx/image-safety-classifier-l.onnx"
)
MODELO_TAMANO = 111_121_598
MODELO_SHA256 = "1430a5ec72b5f81165b19f352c7183765177b91723c4073df302231de3d91ff3"
ETIQUETAS = ("NSFL", "NSFW", "SFW")
UMBRAL_AVISO = 0.8
MAX_PIXELES = 20_000_000
MAX_FOTOGRAMAS = 4
ESPERA_MODELO = 120
ESPERA_REINTENTO = 300
MAX_REDIRECCIONES = 3
DOMINIOS_MODELO = ("huggingface.co", "hf.co", "hfusercontent.com")


@dataclass(frozen=True)
class ResultadoImagen:
    etiqueta: str
    confianza: float


class ErrorDescarga(Exception):
    """Un recurso externo no se pudo descargar dentro de los límites establecidos."""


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


_url_permitida = url_permitida


async def descargar_acotado(
    url: str,
    limite: int,
    espera: int,
    dominios: tuple[str, ...],
    crear_sesion: Any = None,
) -> bytes:
    """Descarga un recurso por HTTPS comprobando dominio permitido, redirecciones y tamaño."""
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
                    partes.append(parte)
                return b"".join(partes)
    raise ErrorDescarga("demasiadas redirecciones")


_descargar = descargar_acotado


def _tensor_desde_imagen(imagen: Any) -> np.ndarray:
    import numpy as np
    from PIL import Image

    if imagen.width * imagen.height > MAX_PIXELES:
        raise ValueError("la imagen supera el máximo de píxeles")
    redimensionada = imagen.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
    return np.asarray(redimensionada, dtype=np.float32).transpose(2, 0, 1)[np.newaxis, ...]


def _preprocesar(contenido: bytes) -> np.ndarray:
    from PIL import Image

    try:
        with Image.open(io.BytesIO(contenido)) as imagen:
            return _tensor_desde_imagen(imagen)
    except Image.DecompressionBombError as error:
        raise ValueError("Pillow rechazó la imagen por su tamaño") from error
    except (EOFError, SyntaxError, MemoryError) as error:
        raise ValueError("la imagen está dañada o incompleta") from error


def _indices_fotogramas(total: int, maximo: int = MAX_FOTOGRAMAS) -> list[int]:
    if total <= maximo:
        return list(range(total))
    return sorted({round(i * (total - 1) / (maximo - 1)) for i in range(maximo)})


def _preprocesar_fotogramas(contenido: bytes) -> list[np.ndarray]:
    """Prepara hasta MAX_FOTOGRAMAS fotogramas representativos (evita evasión en GIFs animados)."""
    from PIL import Image

    try:
        with Image.open(io.BytesIO(contenido)) as imagen:
            total = getattr(imagen, "n_frames", 1) if getattr(imagen, "is_animated", False) else 1
            if total <= 1:
                return [_tensor_desde_imagen(imagen)]
            tensores = []
            for indice in _indices_fotogramas(total):
                imagen.seek(indice)
                tensores.append(_tensor_desde_imagen(imagen))
            return tensores
    except Image.DecompressionBombError as error:
        raise ValueError("Pillow rechazó la imagen por su tamaño") from error
    except (EOFError, SyntaxError, MemoryError) as error:
        raise ValueError("la imagen está dañada o incompleta") from error


def _inferir(sesion: ort.InferenceSession, pixeles: np.ndarray) -> ResultadoImagen:
    import numpy as np

    salida = sesion.run(None, {"image": pixeles})
    probabilidades = salida[0][0]
    if len(probabilidades) != len(ETIQUETAS):
        raise ValueError("el modelo devolvió una cantidad inesperada de clases")
    indice = int(np.argmax(probabilidades))
    confianza = float(probabilidades[indice])
    if not math.isfinite(confianza) or not 0 <= confianza <= 1:
        raise ValueError("el modelo devolvió una confianza inválida")
    return ResultadoImagen(ETIQUETAS[indice], confianza)


class ClasificadorImagenes:
    """Carga el modelo una vez por proceso y evalúa cada imagen en memoria."""

    def __init__(self) -> None:
        self._sesion: ort.InferenceSession | None = None
        self._candado = asyncio.Lock()
        self._concurrencia = asyncio.Semaphore(2)
        self._reintentar_despues = 0.0
        self._ultimo_aviso = float("-inf")

    async def clasificar(self, contenido: bytes) -> ResultadoImagen | None:
        if time.monotonic() < self._reintentar_despues:
            return None
        async with self._concurrencia:
            try:
                fotogramas = await asyncio.to_thread(_preprocesar_fotogramas, contenido)
            except (OSError, ValueError) as error:
                self._informar_fallo(error, reintentar=False)
                return None
            if time.monotonic() < self._reintentar_despues:
                return None
            try:
                sesion = await self._obtener_sesion()
                mejor: ResultadoImagen | None = None
                for pixeles in fotogramas:
                    resultado = await asyncio.to_thread(_inferir, sesion, pixeles)
                    if (
                        resultado.etiqueta in ("NSFL", "NSFW")
                        and resultado.confianza >= UMBRAL_AVISO
                        and (mejor is None or resultado.confianza > mejor.confianza)
                    ):
                        mejor = resultado
            # ONNX Runtime puede elevar errores propios de su versión/plataforma. Una
            # excepción inesperada no debe perder silenciosamente la revisión ni dejar
            # una tarea con "Task exception was never retrieved".
            except Exception as error:
                self._informar_fallo(error, reintentar=True)
                return None
        return mejor

    async def _obtener_sesion(self) -> ort.InferenceSession:
        if self._sesion is not None:
            return self._sesion
        async with self._candado:
            if self._sesion is not None:
                return self._sesion
            modelo = await _descargar(MODELO_URL, MODELO_TAMANO, ESPERA_MODELO, DOMINIOS_MODELO)
            if len(modelo) != MODELO_TAMANO or hashlib.sha256(modelo).hexdigest() != MODELO_SHA256:
                raise ErrorDescarga("el tamaño o la huella SHA-256 del modelo no coincide")
            import onnxruntime as ort

            opciones = ort.SessionOptions()
            opciones.intra_op_num_threads = min(2, os.cpu_count() or 1)
            opciones.inter_op_num_threads = 1
            self._sesion = await asyncio.to_thread(
                ort.InferenceSession,
                modelo,
                sess_options=opciones,
                providers=["CPUExecutionProvider"],
            )
            return self._sesion

    def _informar_fallo(self, error: Exception, reintentar: bool) -> None:
        ahora = time.monotonic()
        if reintentar:
            self._reintentar_despues = ahora + ESPERA_REINTENTO
        detalle = str(error) if isinstance(error, (ErrorDescarga, ValueError)) else type(error).__name__
        if ahora - self._ultimo_aviso >= ESPERA_REINTENTO:
            log.warning("No pude clasificar una imagen para moderación (%s)", detalle)
            self._ultimo_aviso = ahora
        else:
            log.debug("Sigue sin estar disponible el clasificador de imágenes (%s)", detalle)
