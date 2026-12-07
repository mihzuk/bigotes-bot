"""Evalua el clasificador de moderacion con un dataset etiquetado en carpetas.

Uso: python tools/evaluar_filtro_imagenes.py RUTA/holdout --json informe.json
Cada subcarpeta debe nombrarse SFW/safe, NSFW/porn/sexy/hentai o NSFL/gore.
El script no cambia umbrales ni acciones, y no copia ni guarda imágenes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bot.amino.fotos import MAX_BYTES
from bot.funciones.moderacion import imagenes

EXTENSIONES = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
UMBRAL_DEFECTO = (0.5, 0.8, 0.9, 0.97, 0.995, 0.999)
ALIAS = {
    "sfw": "SFW", "safe": "SFW", "normal": "SFW", "neutral": "SFW",
    "nsfw": "NSFW", "porn": "NSFW", "porno": "NSFW", "sexy": "NSFW",
    "hentai": "NSFW", "sexual": "NSFW",
    "nsfl": "NSFL", "gore": "NSFL", "violence": "NSFL", "violencia": "NSFL",
    "aaaaseguras": "SFW", "aaaaanoseguras": "NSFW",
}
CLASES = ("SFW", "NSFW", "NSFL")


def _metricas(registros: list[tuple[str, str, float]], umbral: float) -> dict[str, Any]:
    matriz = {real: {predicho: 0 for predicho in CLASES} for real in CLASES}
    for real, etiqueta, confianza in registros:
        predicho = etiqueta if etiqueta != "SFW" and confianza >= umbral else "SFW"
        matriz[real][predicho] += 1
    por_clase = {}
    for clase in CLASES:
        tp = matriz[clase][clase]
        fp = sum(matriz[real][clase] for real in CLASES if real != clase)
        fn = sum(matriz[clase][pred] for pred in CLASES if pred != clase)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        por_clase[clase] = {
            "precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(2 * precision * recall / (precision + recall), 4)
            if precision + recall else 0.0,
            "soporte": sum(matriz[clase].values()),
        }
    cantidad = sum(sum(fila.values()) for fila in matriz.values())
    aciertos = sum(matriz[c][c] for c in CLASES)
    return {
        "umbral": umbral,
        "accuracy": round(aciertos / cantidad, 4) if cantidad else 0.0,
        "matriz_confusion": matriz,
        "por_clase": por_clase,
    }


async def _clasificar(ruta: Path, clasificador: imagenes.ClasificadorImagenes) -> tuple[str, float]:
    contenido = ruta.read_bytes()
    fotogramas = await asyncio.to_thread(imagenes._preprocesar_fotogramas, contenido)
    sesion = await clasificador._obtener_sesion()
    resultados = [await asyncio.to_thread(imagenes._inferir, sesion, tensor) for tensor in fotogramas]
    candidatos = [r for r in resultados if r.etiqueta in ("NSFW", "NSFL")]
    mejor = max(candidatos, key=lambda r: r.confianza) if candidatos else imagenes.ResultadoImagen("SFW", 1.0)
    return mejor.etiqueta, mejor.confianza


async def evaluar(raiz: Path, umbrales: tuple[float, ...]) -> dict[str, Any]:
    if not raiz.is_dir():
        raise ValueError(f"No existe el directorio del dataset: {raiz}")
    directorios = sorted(p for p in raiz.iterdir() if p.is_dir())
    etiquetas = {p.name: ALIAS[p.name.casefold()] for p in directorios if p.name.casefold() in ALIAS}
    if len(etiquetas) < 2:
        raise ValueError("Se requieren al menos dos carpetas con clases reconocidas (SFW, NSFW, NSFL)")

    archivos = [(p, etiquetas[carpeta.name]) for carpeta in directorios if carpeta.name in etiquetas
                for p in sorted(carpeta.rglob("*")) if p.is_file() and p.suffix.casefold() in EXTENSIONES]
    conteos = Counter(real for _, real in archivos)
    if not archivos:
        raise ValueError("No se encontraron imágenes compatibles en las carpetas de clase")

    clasificador = imagenes.ClasificadorImagenes()
    registros: list[tuple[str, str, float]] = []
    omitidas = Counter()
    for ruta, real in archivos:
        try:
            if ruta.stat().st_size > MAX_BYTES:
                omitidas["supera_limite_produccion"] += 1
                continue
            etiqueta, confianza = await _clasificar(ruta, clasificador)
            registros.append((real, etiqueta, confianza))
        except (OSError, ValueError) as error:
            omitidas[type(error).__name__] += 1

    return {
        "modelo_revision": imagenes.MODELO_REVISION,
        "clases_dataset": dict(conteos),
        "evaluadas": len(registros),
        "omitidas": dict(omitidas),
        "nota": "Resultados sobre el conjunto indicado; precision y recall dependen de sus etiquetas.",
        "resultados": [_metricas(registros, umbral) for umbral in umbrales],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Directorio holdout con una subcarpeta por clase")
    parser.add_argument("--json", dest="salida", type=Path, help="Ruta del informe JSON (opcional)")
    parser.add_argument("--umbrales", type=float, nargs="+", default=UMBRAL_DEFECTO,
                        help="Umbrales a comparar; entre 0 y 1")
    args = parser.parse_args()
    if any(not 0 <= umbral <= 1 for umbral in args.umbrales):
        parser.error("los umbrales deben estar entre 0 y 1")
    try:
        informe = asyncio.run(evaluar(args.dataset, tuple(args.umbrales)))
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Error al evaluar: {error}", file=sys.stderr)
        return 2
    texto = json.dumps(informe, ensure_ascii=False, indent=2)
    if args.salida:
        args.salida.write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
