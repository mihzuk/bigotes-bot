"""De texto a nota de voz: edge-tts dice el texto (MP3) y PyAV lo pasa al AAC de las notas de voz.

edge-tts usa el servicio de voces de Microsoft Edge, gratis y sin clave, pero no es oficial: si
algún día deja de responder, !voz avisa y no se rompe nada más. PyAV trae dentro lo necesario
para convertir el audio, así que no hace falta ffmpeg en el servidor.

Las notas de voz de AltAmino son AAC en ADTS (probado en vivo el 2026-12-03): mono a 44,1 kHz.
"""

import asyncio
import io

#PyAV (FFmpeg) y edge-tts se cargan al usar !voz, no al arrancar: así no ocupan ~10 MB de
#memoria en los bots que nunca la usan
from bot.funciones.voz.voces import Voz

FRECUENCIA = 44100
CALIDAD = 64000
#lo que se espera al servicio de voces antes de darlo por caído
ESPERA = 30


async def _mp3(texto: str, voz: Voz) -> bytes:
    import edge_tts

    audio = bytearray()
    comunicar = edge_tts.Communicate(texto, voz.id, rate=voz.velocidad, pitch=voz.tono)
    async for trozo in comunicar.stream():
        if trozo["type"] == "audio":
            audio += trozo["data"]
    return bytes(audio)


def a_aac(audio: bytes) -> bytes:
    """Cualquier audio que entienda ffmpeg (MP3, WAV...) en AAC ADTS mono, como las notas de voz."""
    import av

    salida = io.BytesIO()
    with av.open(io.BytesIO(audio), "r") as entrada, av.open(salida, "w", format="adts") as destino:
        pista = destino.add_stream("aac", rate=FRECUENCIA)
        pista.layout = "mono"
        pista.bit_rate = CALIDAD
        remuestreo = av.AudioResampler(format="fltp", layout="mono", rate=FRECUENCIA)
        for marco in entrada.decode(audio=0):
            for remuestreado in remuestreo.resample(marco):
                destino.mux(pista.encode(remuestreado))
        for remuestreado in remuestreo.resample(None):
            destino.mux(pista.encode(remuestreado))
        destino.mux(pista.encode(None))
    return salida.getvalue()


async def nota_de_voz(texto: str, voz: Voz) -> bytes:
    """La nota de voz (AAC) con el texto dicho con esa voz. Lanza un error si el servicio de voces
    no responde a tiempo o no devuelve audio."""
    mp3 = await asyncio.wait_for(_mp3(texto, voz), ESPERA)
    if not mp3:
        raise RuntimeError("el servicio de voces no devolvió audio")
    #convertir es trabajo de CPU: en otro hilo, para no parar al resto de Bigotes
    return await asyncio.to_thread(a_aac, mp3)
