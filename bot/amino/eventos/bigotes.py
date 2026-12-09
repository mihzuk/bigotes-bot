"""Bigotes: lo que hace el bot con cada evento de AltAmino.

Se construye por capas: cada parte hereda de las que usa de verdad, y todas parten de Estado
(estado.py), que declara con su tipo lo que comparten.

    Estado ─ Envio ─┬─ Moderacion ─ Mensajes ─ Miembros ─┐
                    └─ Cuenta ─────────────────────────────┴─ Vigilante ─ Bigotes

Aquí solo queda el arranque: se ponen los valores de lo compartido y se registra todo en el
cliente."""

import asyncio
import logging
import os
import time
from collections import deque

from zarpa.objects.args import wsEvent

from bot.amino.eventos import constantes as c
from bot.amino.eventos.vigilante import Vigilante
from bot.funciones.comunidad import normas
from bot.funciones.eventos import encuestas as encuestas_mod
from bot.funciones.jefes import jefes as jefes_mod
from bot.funciones.juegos import trivia as trivia_mod
from bot.funciones.mesa.partidas.adivina import GestorAdivina
from bot.funciones.mesa.partidas.ahorcado import GestorAhorcado
from bot.funciones.mesa.partidas.base import GestorPartidas
from bot.funciones.mesa.partidas.blackjack import GestorBlackjack
from bot.funciones.mesa.partidas.encadenada import GestorEncadenada
from bot.funciones.moderacion import moderacion as moderacion_mod
from bot.funciones.moderacion.borrados import RegistroBorrados
from bot.funciones.moderacion.imagenes import ClasificadorImagenes
from bot.funciones.roleplay.matrimonio import GestorPropuestas
from bot.funciones.salas.proyeccion import GestorSalas
from bot.funciones.utilidades.ia import IA
from bot.nucleo import prefijos, temas, tiempo
from bot.nucleo.ajustes import Ajustes, pasar_a_comunidad
from bot.nucleo.antispam import Limitador

log = logging.getLogger("bot")


class Bigotes(Vigilante):
    def __init__(self, client, config, db, apagar=None) -> None:
        """apagar es una función que apaga el bot (la usa !mantenimiento)."""
        self.client = client
        self.config = config
        self.db = db
        self.apagar = apagar
        self.colisiones_prefijo = prefijos.DetectorColision()
        #los ajustes de !config: los de cada comunidad con self.ajustes.de(com_id). Los que el
        #staff puso antes de haber varias comunidades pasan a la principal (la primera del .env)
        self.ajustes = Ajustes(self.db, self.config)
        if self.config.comunidades:
            principal = self.config.comunidades[0]
            if pasar_a_comunidad(self.db, principal) + normas.pasar_a_comunidad(self.db, principal):
                log.info("Los ajustes y las normas de antes ahora son de la comunidad %s", principal)
            #una comunidad que ya usaba Bigotes antes de haber temas era de Minecraft: lo sigue
            #siendo. Las nuevas empiezan con el genérico hasta que el staff elija con !config tema
            principales = self.ajustes.de(principal)
            if not principales.cambiado("tema") and self.db.contar_usuarios(principal):
                principales.poner("tema", temas.BASE)
                log.info("La comunidad %s sigue con el tema de %s", principal, temas.MINECRAFT.nombre)
        #todas las fechas y horas, con la de la comunidad
        tiempo.usar_zona(self.ajustes.valor("zona-horaria"))
        self.limite_comandos = Limitador(self.ajustes.numero("espera"))
        self.limite_bienvenidas = Limitador(c.ESPERA_BIENVENIDA)
        self.limite_despedidas = Limitador(c.ESPERA_BIENVENIDA)
        self.limite_propinas = Limitador(c.ESPERA_BIENVENIDA)
        self.limite_afk = Limitador(60)
        self.limite_consultas = Limitador(c.ESPERA_CONSULTA_NIVEL)
        self.estado = {"encendido_desde": time.time(), "comandos_respondidos": 0}
        self.registro_borrados = RegistroBorrados()
        self.trivia = trivia_mod.GestorTrivia()
        self.encuestas = encuestas_mod.GestorEncuestas()
        self.propuestas = GestorPropuestas()
        self.partidas = GestorPartidas()
        self.ahorcados = GestorAhorcado()
        self.blackjack = GestorBlackjack()
        self.encadenadas = GestorEncadenada()
        self.adivinanzas = GestorAdivina()
        self.salas = GestorSalas()
        #quién escribe en cada chat, para saber cuándo hay ambiente para un jefe
        self.actividad = jefes_mod.Actividad()
        #moderación: el flood de cada persona, los avisos ya dados y la gente nueva (solo en memoria)
        self.vigilancia_flood = moderacion_mod.Flood()
        self.avisos_automod = moderacion_mod.Avisados()
        #a la misma persona, como mucho se la saca del mismo chat una vez cada pocos minutos
        self.expulsiones = moderacion_mod.Avisados()
        self.vigilancia_raid = moderacion_mod.Raid()
        self.vigilancia_raid_imagenes = moderacion_mod.RaidImagenes()
        #el modelo se guarda junto a la base de datos (datos/modelos), para no bajarlo en cada arranque
        self.clasificador_imagenes = ClasificadorImagenes(
            os.path.join(os.path.dirname(self.config.ruta_db) or ".", "modelos"))
        #cuántas imágenes se descargan y analizan a la vez: las demás esperan sin ocupar memoria
        self.cupo_imagenes = asyncio.Semaphore(c.IMAGENES_A_LA_VEZ)
        self.tareas_imagenes: set[asyncio.Task] = set()
        self.no_staff_imagenes: dict[tuple[str, str], float] = {}
        self.ultimo_aviso_cola_imagenes = [float("-inf")]
        self.cerebro = IA(self.config.ia_clave, self.config.ia_url)
        self.ultima_revision_versiones = [0.0]
        self.ultima_revision_novedades_bigotes = [0.0]
        #comunidades donde está trabajando el bot (las de los mensajes que llegan), y cuándo se miró
        #por última vez su lista de miembros
        self.comunidades: set[str] = set(self.config.comunidades)
        self.ultima_revision_miembros: dict[str, float] = {}
        self.ultima_presencia = [0.0]
        #la sesión de AltAmino: cuándo se entró (main.py entra justo después de crear Bigotes),
        #cuándo se comprobó y cuántas comprobaciones seguidas han fallado
        self.ultimo_login = [time.monotonic()]
        self.ultima_revision_sesion = [time.monotonic()]
        self.fallos_sesion = [0]
        self.en_linea_desde: dict[str, float] = {}
        self.ultima_tanda_seguir: dict[str, float] = {}
        self.ultima_revision_ascensos: dict[str, float] = {}
        self.ultima_revision_likes: dict[str, float] = {}
        self.ultima_revision_blog: dict[str, float] = {}
        self.ultima_revision_botlog: dict[str, float] = {}
        #comunidades con !botlog apagado y ya sin nada guardado
        self.botlog_vacio: set[str] = set()
        #el título de cada chat, para los avisos del registro
        self.titulos_chat: dict[str, str] = {}
        self.ultima_revision_muro: dict[str, float] = {}
        #chats donde se ve "Bigotes está escribiendo...": chat -> (comunidad, cuándo empezó)
        self.escribiendo_en: dict[str, tuple[int, float]] = {}
        #la foto de perfil de Bigotes en cada comunidad: (enlace, cuándo se miró)
        self.fotos_bot: dict[str, tuple[str | None, float]] = {}
        #los últimos mensajes vistos: si AltAmino manda uno otra vez (por ejemplo al reconectarse
        #tras un error), no se responde dos veces
        self.ultimos_ids: deque[str] = deque(maxlen=c.MENSAJES_RECORDADOS)
        self.ids_vistos: set[str] = set()
        #dónde se ha hablado hace poco (chat -> comunidad y cuándo) y el websocket de la última
        #vez: si AltAmino lo corta, al reconectar se busca lo perdido en esos chats
        self.chats_recientes: dict[str, tuple[int, float]] = {}
        self.conexion_vista: object | None = None
        #AltAmino ahora mismo no manda estos avisos (los borrados se buscan en el historial al pedir
        #!borrados), pero si algún día los manda, el bot los aprovecha
        for tipo_evento, por_moderacion in c.EVENTOS_BORRADO.items():
            self.client.event(tipo_evento)(self.al_borrarse(por_moderacion))
        self.avisos_vistos: set[str] = set()
        for _tipo in c.AVISOS_A_DESCUBRIR:
            self.client.event(_tipo)(self.apuntar_aviso(_tipo))
        #los manejadores de AltAmino
        self.client.event(wsEvent.on_text_message)(self.al_recibir_mensaje)
        self.client.event(wsEvent.on_image_message)(self.al_recibir_imagen)
        #los mensajes con enlace solo llegan como notificación (ver al_avisar_mensaje)
        self.client.event(wsEvent.on_message_notification)(self.al_avisar_mensaje)
        self.client.event(wsEvent.on_group_member_join)(self.al_entrar_alguien)
        self.client.event(wsEvent.on_chat_invite)(self.al_ser_invitado)
        self.client.event(wsEvent.on_group_member_leave)(self.al_salir_alguien)
        self.client.event(wsEvent.on_chat_tip)(self.al_recibir_propina)
        self.client.error_handler()(self.al_fallar)
        #y, con todo listo, el vigilante (sorteos, recordatorios, cumpleaños, jefes...)
        try:
            asyncio.get_running_loop().create_task(self.vigilar())
            asyncio.get_running_loop().create_task(self.vigilar_conexion())
        except RuntimeError:
            #sin bucle de asyncio en marcha (no pasa al arrancar el bot normalmente)
            log.warning("No pude empezar a vigilar los sorteos y recordatorios")
