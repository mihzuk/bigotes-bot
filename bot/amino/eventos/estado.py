"""Lo que comparten todas las partes de Bigotes, con su tipo.

Bigotes se reparte en partes (envio, moderacion, cuenta, mensajes, miembros, vigilante) que
usan los mismos datos: la base de datos, los ajustes, las partidas en marcha... Aquí solo se
DECLARAN, para que cada parte sepa qué tiene disponible (y el editor y mypy puedan comprobarlo).
Los valores se ponen al arrancar, en Bigotes.__init__ (bigotes.py).
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from zarpa.clients._async.client import Client

    from bot.funciones.eventos.encuestas import GestorEncuestas
    from bot.funciones.jefes.jefes import Actividad
    from bot.funciones.juegos.trivia import GestorTrivia
    from bot.funciones.mesa.partidas.adivina import GestorAdivina
    from bot.funciones.mesa.partidas.ahorcado import GestorAhorcado
    from bot.funciones.mesa.partidas.base import GestorPartidas
    from bot.funciones.mesa.partidas.blackjack import GestorBlackjack
    from bot.funciones.mesa.partidas.encadenada import GestorEncadenada
    from bot.funciones.moderacion.borrados import RegistroBorrados
    from bot.funciones.moderacion.imagenes import ClasificadorImagenes
    from bot.funciones.moderacion.moderacion import Avisados, Flood, Raid, RaidImagenes
    from bot.funciones.roleplay.matrimonio import GestorPropuestas
    from bot.funciones.salas.proyeccion import GestorSalas
    from bot.funciones.utilidades.ia import IA
    from bot.nucleo.ajustes import Ajustes
    from bot.nucleo.antispam import Limitador
    from bot.nucleo.config import Config
    from bot.nucleo.db import BaseDeDatos
    from bot.nucleo.prefijos import DetectorColision


class Estado:
    """La base de todas las partes de Bigotes: solo declara lo que comparten."""

    #lo que recibe al arrancar
    client: Client
    config: Config
    db: BaseDeDatos
    #apaga el bot (la usa !mantenimiento)
    apagar: Callable[[], None] | None
    #los ajustes de !config
    ajustes: Ajustes
    #respuestas recientes a comandos, para detectar choques de prefijo sin cambiar uno manual
    colisiones_prefijo: DetectorColision

    #límites de tiempo: entre comandos, bienvenidas y despedidas, avisos de AFK y consultas de nivel
    limite_comandos: Limitador
    limite_bienvenidas: Limitador
    limite_propinas: Limitador
    limite_despedidas: Limitador
    limite_afk: Limitador
    limite_consultas: Limitador
    #datos para !estado: cuándo se encendió y cuántos comandos lleva respondidos
    estado: dict[str, float]

    #lo que está en marcha (solo en memoria)
    registro_borrados: RegistroBorrados
    trivia: GestorTrivia
    encuestas: GestorEncuestas
    propuestas: GestorPropuestas
    partidas: GestorPartidas
    ahorcados: GestorAhorcado
    blackjack: GestorBlackjack
    encadenadas: GestorEncadenada
    adivinanzas: GestorAdivina
    #las salas de proyección abiertas
    salas: GestorSalas
    #quién escribe en cada chat, para saber cuándo hay ambiente para un jefe
    actividad: Actividad
    #la IA de !bigotes
    cerebro: IA

    #moderación: el flood de cada persona, los avisos ya dados, a quién se sacó del chat y la
    #gente nueva (anti-raid)
    vigilancia_flood: Flood
    avisos_automod: Avisados
    expulsiones: Avisados
    vigilancia_raid: Raid
    vigilancia_raid_imagenes: RaidImagenes
    clasificador_imagenes: ClasificadorImagenes
    cupo_imagenes: asyncio.Semaphore
    tareas_imagenes: set[asyncio.Task]
    no_staff_imagenes: dict[tuple[str, str], float]
    ultimo_aviso_cola_imagenes: list[float]

    #comunidades donde trabaja el bot (las de los mensajes que llegan)
    comunidades: set[str]
    #cuándo se hizo por última vez cada tarea del vigilante (por comunidad, o una sola vez)
    ultima_revision_versiones: list[float]
    ultima_revision_novedades_bigotes: list[float]
    ultima_revision_miembros: dict[str, float]
    ultima_presencia: list[float]
    #la sesión de AltAmino (ver Cuenta.revisar_sesion)
    ultimo_login: list[float]
    ultima_revision_sesion: list[float]
    fallos_sesion: list[int]
    en_linea_desde: dict[str, float]
    ultima_tanda_seguir: dict[str, float]
    ultima_revision_ascensos: dict[str, float]
    ultima_revision_likes: dict[str, float]
    ultima_revision_blog: dict[str, float]
    ultima_revision_botlog: dict[str, float]
    botlog_vacio: set[str]
    titulos_chat: dict[str, str]
    ultima_revision_muro: dict[str, float]

    #chats donde se ve "Bigotes está escribiendo...": chat -> (comunidad, cuándo empezó)
    escribiendo_en: dict[str, tuple[int, float]]
    #la foto de perfil de Bigotes en cada comunidad: (enlace, cuándo se miró)
    fotos_bot: dict[str, tuple[str | None, float]]
    #los últimos mensajes vistos, para no responder dos veces al mismo
    ultimos_ids: deque[str]
    ids_vistos: set[str]
    #dónde se ha hablado hace poco (chat -> comunidad y cuándo) y el websocket de la última vez,
    #para buscar los mensajes perdidos si AltAmino lo corta
    chats_recientes: dict[str, tuple[int, float]]
    conexion_vista: object | None
    #los avisos de AltAmino que ya se han apuntado en la consola
    avisos_vistos: set[str]
