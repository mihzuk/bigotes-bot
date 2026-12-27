"""El registro de comandos, el contexto de cada mensaje y utilidades comunes."""

from __future__ import annotations

import asyncio
import logging
import re
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, NotRequired, Protocol, TypedDict

from bot import datos, textos
from bot.amino import fotos
from bot.dibujo.tarjetas import FilaTop, tarjeta_top
from bot.funciones.eventos.encuestas import GestorEncuestas
from bot.funciones.juegos.trivia import GestorTrivia
from bot.funciones.mesa.partidas.ahorcado import GestorAhorcado
from bot.funciones.mesa.partidas.base import GestorPartidas
from bot.funciones.mesa.partidas.blackjack import GestorBlackjack
from bot.funciones.mesa.partidas.encadenada import GestorEncadenada
from bot.funciones.moderacion.borrados import RegistroBorrados
from bot.funciones.roleplay.matrimonio import GestorPropuestas
from bot.funciones.salas.proyeccion import GestorSalas
from bot.nucleo import tiempo
from bot.nucleo.ajustes import Ajustes
from bot.nucleo.db import BaseDeDatos
from bot.nucleo.temas import MINECRAFT, Tema
from bot.nucleo.tiempo import escribir_duracion

log = logging.getLogger(__name__)

#solo para los tipos: el editor y las herramientas los ven, pero no se cargan al ejecutar
if TYPE_CHECKING:
    from zarpa.clients._async.client import Client
    from zarpa.clients._async.sub_client import SubClient
    from zarpa.objects.resp import UserProfile

    from bot.funciones.jefes.jefes import Actividad
    from bot.funciones.mesa.partidas.adivina import GestorAdivina
    from bot.funciones.utilidades.ia import IA


class EnviarA(Protocol):
    """Escribe en otro chat (la usa !unete para saludar al entrar, o el staff para avisos)."""

    def __call__(self, chat_id: str, texto: str, menciones: list[str] | None = None) -> Awaitable[object]: ...


class Respondido(TypedDict):
    """El mensaje al que responde el comando."""

    user_id: str | None
    nickname: str | None
    texto: str | None
    message_id: str | None
    #el enlace de la imagen, si el mensaje es una imagen (para !fondo)
    imagen: NotRequired[str | None]


@dataclass
class Contexto:
    """Todo lo que un comando necesita saber del mensaje que lo pidió."""

    args: list[str]
    autor_id: str
    autor_nick: str | None
    com_id: str
    db: BaseDeDatos
    es_staff: bool = False
    #si está en BOT_STAFF_IDS (para lo que afecta a todo el bot)
    es_dueno: bool = False
    menciones: list[str] = field(default_factory=list)
    #el ID del propio bot, para saber cuándo le mencionan a él
    bot_id: str | None = None
    #datos del bot para !estado
    encendido_desde: float = 0.0
    comandos_respondidos: int = 0
    #perfil de AltAmino (nivel, reputación) de la persona que se consulta, si el comando lo pide
    perfil_nativo: UserProfile | None = None
    #el chat donde se escribió el comando
    chat_id: str = ""
    #mensajes borrados recientes (solo en memoria) y partidas de trivia
    borrados: RegistroBorrados | None = None
    trivia: GestorTrivia | None = None
    encuestas: GestorEncuestas | None = None
    #para los comandos que necesitan preguntar algo a AltAmino (como !top)
    sub_client: SubClient | None = None
    #si es True, !perfil y !top responden con una tarjeta como imagen
    tarjetas: bool = False
    #enlace de la foto de perfil de Bigotes en AltAmino, para firmar las tarjetas
    foto_bot: str | None = None
    #propuestas de matrimonio pendientes (solo en memoria)
    propuestas: GestorPropuestas | None = None
    #el cliente general de AltAmino (para leer enlaces) y una función para escribir en otro chat
    cliente: Client | None = None
    enviar_a: EnviarA | None = None
    #para apagar el bot (lo usa !mantenimiento)
    apagar: Callable[[], None] | None = None
    #los ajustes que el staff cambia con !config
    ajustes: Ajustes | None = None
    #de qué va esta comunidad (Minecraft, Sonic...): moneda, datos y comandos que hay
    tema: Tema = MINECRAFT
    #lo que el staff ha apagado en esta comunidad (!comandos apagar casino): secciones y comandos
    apagados: frozenset[str] = frozenset()
    #lo apagado solo en este chat (!chat apagar casino, !chat solo juegos)
    apagados_chat: frozenset[str] = frozenset()
    #el mensaje tal cual lo escribieron, con sus saltos de línea (args los pierde): para los
    #comandos que guardan un texto largo, como !bienvenida o !tag crear. Ver tras_palabras
    texto: str = ""
    #el mensaje al que responde el comando, si responde a alguno
    respondido: Respondido | None = None
    #las partidas de juegos de mesa y los ahorcados en marcha (solo en memoria)
    partidas: GestorPartidas | None = None
    ahorcados: GestorAhorcado | None = None
    blackjack: GestorBlackjack | None = None
    encadenadas: GestorEncadenada | None = None
    #la IA de Bigotes (para !bigotes)
    ia: IA | None = None
    #quién escribe en cada chat (para la vida de los jefes que invoca el staff)
    actividad: Actividad | None = None
    #las partidas de "adivina el mob" (solo en memoria)
    adivinanzas: GestorAdivina | None = None
    #las salas de proyección abiertas (solo en memoria)
    salas: GestorSalas | None = None


@dataclass(frozen=True)
class Comando:
    #la función del comando: recibe el contexto y devuelve el texto, una Respuesta o None (o
    #una corrutina que lo devuelve)
    accion: Callable[[Contexto], Any]
    solo_staff: bool = False
    #si es True, antes de responder se consulta en AltAmino el perfil de quien se mira
    perfil_nativo: bool = False
    #si es True, se comprueba bien si quien escribe es staff aunque el comando no sea solo
    #para el staff (por ejemplo !cerrar: lo puede usar quien creó la encuesta o el staff)
    mira_staff: bool = False
    #si es True, el primer argumento puede ser el nick de alguien en vez de una mención
    #("!perfil Alex"): se busca y se trata como si se le hubiera mencionado
    persona: bool = False
    #el mundo del comando ("minecraft" para !nether): solo está en las comunidades cuyo tema
    #incluye ese mundo. Sin mundo, es general y está en todas
    mundo: str | None = None
    #los datos que necesita ("retos" para !desafio): solo está en los temas que traen ese
    #archivo (retos.json). Así un tema gana una función con solo añadir sus datos
    requiere: str | None = None


COMANDOS: dict[str, Comando] = {}

#lo que se contesta con !aceptar o !rechazar (una boda, un intercambio de mobs...): cada módulo
#registra con @pendiente(prioridad) una función (ctx, acepta) que responde si esa persona tiene
#algo suyo esperando respuesta, o devuelve None si no tiene nada. Si tiene varias cosas, contesta
#primero a la de menor prioridad: (prioridad, función)
PENDIENTES: list[tuple[int, Callable[[Contexto, bool], Any]]] = []


def comando(nombre: str, solo_staff: bool = False, perfil_nativo: bool = False,
            mira_staff: bool = False, persona: bool = False, mundo: str | None = None,
            requiere: str | None = None):
    """Registra una función como comando: @comando("dado"). Si es de un mundo concreto, lo dice:
    @comando("nether", mundo="minecraft"); si necesita unos datos del tema,
    @comando("desafio", requiere="retos")."""

    def registrar(funcion):
        #dos áreas con el mismo nombre se pisarían sin avisar (la última importada gana)
        anterior = COMANDOS.get(nombre)
        if anterior is not None and (anterior.accion.__module__, anterior.accion.__qualname__) != (
                funcion.__module__, funcion.__qualname__):
            raise ValueError(f"El comando !{nombre} ya existe en {anterior.accion.__module__}")
        COMANDOS[nombre] = Comando(funcion, solo_staff, perfil_nativo, mira_staff, persona, mundo, requiere)
        return funcion

    return registrar


def disponible(nombre: str, tema: Tema) -> bool:
    """Si un comando ("nether", "!nether" o "desafio aquí") está en una comunidad con ese tema:
    los generales siempre, y los de un mundo si el tema lo incluye. Los que no existen, también
    (así !ayuda puede hablar de ellos)."""
    cmd = COMANDOS.get(nombre.split(" ")[0].removeprefix(textos.PREFIJO))
    if cmd is None:
        return True
    if cmd.mundo is not None and cmd.mundo not in tema.mundos:
        return False
    return cmd.requiere is None or datos.tiene(tema.carpeta, cmd.requiere + ".json")


def pendiente(prioridad: int):
    """Registra algo que se acepta o se rechaza: @pendiente(1)."""

    def registrar(funcion):
        PENDIENTES.append((prioridad, funcion))
        PENDIENTES.sort(key=lambda par: par[0])
        return funcion

    return registrar


def _contestar(ctx: Contexto, acepta: bool):
    for _, funcion in PENDIENTES:
        respuesta = funcion(ctx, acepta)
        if respuesta is not None:
            return respuesta
    return textos.NADA_PENDIENTE


comando("aceptar")(lambda ctx: _contestar(ctx, True))
comando("rechazar")(lambda ctx: _contestar(ctx, False))


def separar(texto: str | None) -> tuple[str, list[str]] | None:
    """Separa "!perfil @Alex" en ("perfil", ["@Alex"]). None si no es un comando.

    El nombre del comando se normaliza (NFKC): "!𝗱𝗶𝗮𝗿𝗶𝗼", copiado en negrita de la ayuda, o
    "！diario" con la exclamación ancha de algunos teclados, valen como "!diario". También se le
    quitan las tildes, porque ningún comando las lleva: "!presentación" es "!presentacion". El
    resto no se toca (un nick con letras decoradas tiene que llegar tal cual)."""
    if not texto or unicodedata.normalize("NFKC", texto[:1]) != textos.PREFIJO:
        return None
    partes = texto[1:].split()
    if not partes:
        return None
    nombre = unicodedata.normalize("NFKC", partes[0]).lower()
    #la ñ se queda: es una letra, no una tilde
    sin_tildes = "".join(letra if letra == "ñ" else
                         "".join(c for c in unicodedata.normalize("NFD", letra) if not unicodedata.combining(c))
                         for letra in unicodedata.normalize("NFC", nombre))
    return sin_tildes, partes[1:]


def responder(texto: str | None, ctx: Contexto) -> str | None:
    """Devuelve la respuesta a un comando, o None si el mensaje no es un comando conocido.

    Compara la palabra completa, así "!r" no se confunde con "!reglas".
    Los comandos que preguntan a AltAmino son async: con ellos devuelve algo que hay que esperar.
    """
    separado = separar(texto)
    if separado is None:
        return None
    nombre, args = separado
    nombre = ctx.tema.comando(nombre)
    cmd = COMANDOS.get(nombre)
    if cmd is None:
        return None
    if not disponible(nombre, ctx.tema):
        return textos.NO_EN_ESTA_COMUNIDAD
    if nombre in ctx.apagados:
        return textos.APAGADO
    if nombre in ctx.apagados_chat:
        return textos.APAGADO_CHAT
    if cmd.solo_staff and not ctx.es_staff:
        return textos.SOLO_STAFF
    ctx.args = args
    ctx.texto = texto or ""
    return cmd.accion(ctx)


def tras_palabras(texto: str, palabras: int) -> str:
    """Lo que va después del comando y de unas cuantas palabras, tal cual (con sus saltos de
    línea): tras_palabras("!bienvenida chat ¡Hola!\nQué tal", 1) es "¡Hola!\nQué tal"."""
    trozos = list(re.finditer(r"\S+", texto))
    if len(trozos) <= palabras + 1:
        return ""
    return texto[trozos[palabras].end():].strip()


def fecha(segundos: int) -> str:
    return tiempo.fecha(segundos)


duracion = escribir_duracion


@dataclass(frozen=True)
class Respuesta:
    """Una respuesta con algo más que texto: menciones (les llega la notificación) o una imagen."""

    texto: str
    menciones: list[str] = field(default_factory=list)
    #una tarjeta en JPEG que va en el mismo mensaje que el texto
    imagen: bytes | None = None
    #el texto completo por si la imagen (o la nota de voz) no se puede enviar
    respaldo: str | None = None
    #una nota de voz (AAC): va sola, sin el texto, que queda de respaldo
    audio: bytes | None = None
    #mensajes privados que van con la respuesta: {user_id: texto} (por ejemplo, las fichas)
    privados: dict[str, str] = field(default_factory=dict)


def objetivo_perfil(menciones: list[str], autor_id: str) -> str:
    """Con mención se mira el perfil de otro; sin mención, el tuyo."""
    return menciones[0] if menciones else autor_id


def miles(numero: int) -> str:
    #4380 -> 4.380, como se escribe en español
    return f"{numero:,}".replace(",", ".")


def redondeado(numero: float) -> str:
    """4380.6 -> 4.381"""
    return miles(round(numero))


async def nick_de(ctx: Contexto, user_id: str) -> str | None:
    """El nick de alguien: el que conozco, o se lo pregunto a AltAmino."""
    conocido = ctx.db.usuario(ctx.com_id, user_id)
    if conocido and conocido.nickname:
        return conocido.nickname
    if ctx.sub_client is None:
        return None
    try:
        return getattr(await ctx.sub_client.get_user_info(user_id), "nickname", None)
    except Exception:
        return None


async def nick_y_foto(ctx: Contexto, user_id: str) -> tuple[str | None, str | None]:
    """Nick y enlace de la foto de perfil de alguien, preguntando a AltAmino."""
    conocido = ctx.db.usuario(ctx.com_id, user_id)
    nick = conocido.nickname if conocido else None
    foto = None
    if ctx.sub_client is not None:
        try:
            perfil = await ctx.sub_client.get_user_info(user_id)
            nick = getattr(perfil, "nickname", None) or nick
            foto = getattr(perfil, "icon", None)
        except Exception as error:
            log.debug("No pude consultar el perfil para la tarjeta del ranking: %s", error)
    return nick, foto


async def tarjeta_ranking(sub_client, foto_bot: str | None, titulo: str, subtitulo: str,
                          puestos: list[tuple], tema: str = "minecraft") -> bytes:
    """La tarjeta de un ranking (!top, el resumen semanal...). Cada puesto: (nombre, número,
    unidad, enlace de la foto o None, ID del usuario para buscar la foto si no se sabe)."""
    enlaces = [p[3] for p in puestos]
    #si no se sabe la foto, se pide el perfil a AltAmino
    faltan = [i for i, p in enumerate(puestos) if p[3] is None and p[4]]
    if faltan and sub_client is not None:
        perfiles = await asyncio.gather(*(sub_client.get_user_info(puestos[i][4]) for i in faltan),
                                        return_exceptions=True)
        for i, perfil in zip(faltan, perfiles, strict=True):
            if not isinstance(perfil, BaseException):
                enlaces[i] = getattr(perfil, "icon", None)
    *fotos_puestos, logo = await fotos.descargar_varias([*enlaces, foto_bot])
    filas = [FilaTop(textos.nombre(p[0]), p[1], p[2], foto) for p, foto in zip(puestos, fotos_puestos, strict=True)]
    return await asyncio.to_thread(tarjeta_top, titulo, subtitulo[:1].upper() + subtitulo[1:], filas, logo, tema)
