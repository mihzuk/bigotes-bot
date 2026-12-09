"""El proceso aparte que analiza imágenes con el modelo local.

ONNX Runtime con el modelo cargado ocupa cientos de MB y no los devuelve al soltar la sesión,
así que el análisis vive en su propio proceso: Bigotes lo arranca con la primera imagen y lo
cierra tras un rato sin imágenes (ver imagenes.py), y el sistema recupera toda esa memoria.

Se habla por la entrada y la salida estándar: Bigotes manda 4 bytes con la longitud (big endian)
y la imagen; el proceso contesta una línea JSON por imagen:
- {"fotogramas": [["NSFW", 0.93], ...]} con la clase y la confianza de cada fotograma
- {"error": "...", "imagen": true} si la imagen está dañada o es demasiado grande
- {"error": "...", "imagen": false} si falló el modelo

Aquí arriba solo se importa la biblioteca estándar: numpy, Pillow y onnxruntime se cargan dentro
de las funciones, para que Bigotes pueda importar este módulo sin cargarlos.
"""

from __future__ import annotations

import io
import json
import math
import os
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, BinaryIO

if TYPE_CHECKING:
    import numpy as np
    import onnxruntime as ort

ETIQUETAS = ("NSFL", "NSFW", "SFW")
MAX_PIXELES = 20_000_000
MAX_FOTOGRAMAS = 4
#una imagen de moderación pesa como mucho 3 MB (fotos.MAX_BYTES); esto solo protege el protocolo
MAX_ENTRADA = 16 * 1024 * 1024
#JPEG se decodifica ya reducido a algo más que esto: no hace falta la foto entera para 224×224
TAMANO_BORRADOR = (448, 448)


@dataclass(frozen=True)
class ResultadoImagen:
    etiqueta: str
    confianza: float


def _tensor_desde_imagen(imagen: Any) -> np.ndarray:
    import numpy as np
    from PIL import Image

    if imagen.width * imagen.height > MAX_PIXELES:
        raise ValueError("la imagen supera el máximo de píxeles")
    redimensionada = imagen.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
    return np.asarray(redimensionada, dtype=np.float32).transpose(2, 0, 1)[np.newaxis, ...]


def _preprocesar(contenido: bytes) -> np.ndarray:
    return _preprocesar_fotogramas(contenido)[0]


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
                #en JPEG, decodificar a menor escala ahorra casi toda la memoria de una foto grande
                imagen.draft(imagen.mode, TAMANO_BORRADOR)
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


def opciones_sesion() -> ort.SessionOptions:
    """Opciones de ONNX Runtime pensadas para gastar poca memoria (medidas con el modelo L:
    el pico baja de ~410 MB a ~235 MB, a cambio de unos 10 ms más por imagen)."""
    import onnxruntime as ort

    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = min(2, os.cpu_count() or 1)
    opciones.inter_op_num_threads = 1
    #sin la reserva de memoria (arena) que ONNX Runtime agranda y nunca devuelve
    opciones.enable_cpu_mem_arena = False
    opciones.enable_mem_pattern = False
    #sin copias reordenadas de los pesos ni fusiones que duplican el modelo en memoria
    opciones.add_session_config_entry("session.disable_prepacking", "1")
    opciones.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    return opciones


def crear_sesion(ruta_modelo: str) -> ort.InferenceSession:
    import onnxruntime as ort

    return ort.InferenceSession(ruta_modelo, sess_options=opciones_sesion(),
                                providers=["CPUExecutionProvider"])


def analizar(sesion: Any, contenido: bytes) -> dict[str, Any]:
    """La respuesta para una imagen (ver el docstring del módulo)."""
    try:
        fotogramas = _preprocesar_fotogramas(contenido)
    except (OSError, ValueError) as error:
        return {"error": str(error) or type(error).__name__, "imagen": True}
    try:
        resultados = [_inferir(sesion, pixeles) for pixeles in fotogramas]
    #ONNX Runtime puede elevar errores propios de su versión o plataforma
    except Exception as error:
        detalle = str(error) if isinstance(error, ValueError) else type(error).__name__
        return {"error": detalle, "imagen": False}
    return {"fotogramas": [[r.etiqueta, r.confianza] for r in resultados]}


def _leer_exacto(entrada: BinaryIO, cantidad: int) -> bytes | None:
    partes = []
    falta = cantidad
    while falta:
        parte = entrada.read(falta)
        if not parte:
            return None
        partes.append(parte)
        falta -= len(parte)
    return b"".join(partes)


def atender(entrada: BinaryIO, salida: BinaryIO, sesion: Any) -> None:
    """Contesta imágenes hasta que Bigotes cierre la entrada."""
    while True:
        cabecera = _leer_exacto(entrada, 4)
        if cabecera is None:
            return
        longitud = int.from_bytes(cabecera, "big")
        if longitud > MAX_ENTRADA:
            return
        contenido = _leer_exacto(entrada, longitud)
        if contenido is None:
            return
        salida.write(json.dumps(analizar(sesion, contenido)).encode() + b"\n")
        salida.flush()


def main(argv: list[str] | None = None) -> None:
    argumentos = sys.argv[1:] if argv is None else argv
    if len(argumentos) != 1:
        raise SystemExit("uso: python -m bot.funciones.moderacion.trabajador_imagenes RUTA_DEL_MODELO")
    salida = sys.stdout.buffer
    #nada más puede escribir en la salida del protocolo: lo que se imprima va a la consola de errores
    sys.stdout = sys.stderr
    sesion = crear_sesion(argumentos[0])
    try:
        atender(sys.stdin.buffer, salida, sesion)
    except (BrokenPipeError, KeyboardInterrupt):
        pass


if __name__ == "__main__":
    main()
