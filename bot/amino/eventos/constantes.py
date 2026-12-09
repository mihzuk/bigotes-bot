"""Constantes de los eventos (las pruebas las acortan con mock.patch sobre este módulo) y
quién cuenta como staff."""

import logging
import re

from zarpa.objects.args import wsEvent

from bot.funciones.eventos import encuestas as encuestas_mod
from bot.funciones.juegos import trivia as trivia_mod
from bot.nucleo.config import Config

log = logging.getLogger("bot")

#tiempo mínimo entre dos bienvenidas a la misma persona en el mismo chat (por si entra y sale)
ESPERA_BIENVENIDA = 300

#si los mensajes no traen el nivel del autor, cada cuántos segundos como mucho lo consulto por persona
ESPERA_CONSULTA_NIVEL = 600

#segundos para responder a la trivia (las pruebas lo acortan)
TIEMPO_TRIVIA = trivia_mod.TIEMPO
#segundos que dura una encuesta abierta (las pruebas lo acortan)
DURACION_ENCUESTA = encuestas_mod.DURACION
#cada cuántos segundos se mira si algún sorteo ha terminado o toca algún recordatorio
#(las pruebas lo acortan)
INTERVALO_VIGILANCIA = 15
#cada cuántos segundos se mira si ha entrado alguien nuevo en la comunidad (para la bienvenida
#en el muro: AltAmino no avisa, así que hay que mirarlo a menudo para que llegue enseguida)
INTERVALO_BIENVENIDAS = 30
#cada cuántos segundos se miran los comentarios nuevos del muro de Bigotes
INTERVALO_MIEMBROS = 300
#cada cuántos segundos sigue Bigotes a otra tanda de miembros (despacio, para no parecer spam)
INTERVALO_SEGUIR = 180
#cada cuántos segundos se mira si el staff ha invitado a Bigotes a ser curador o líder
INTERVALO_ASCENSOS = 300
#cada cuántos segundos se mira si hay blogs nuevos a los que dar like
INTERVALO_LIKES = 300
#cada cuánto revisa el automod las publicaciones nuevas de cada comunidad
INTERVALO_PUBLICACIONES = 120
#cada cuánto se mira en qué comunidades está la cuenta (para el check-in en todas)
INTERVALO_COMUNIDADES = 6 * 3600
#pausa entre un like y el siguiente
PAUSA_LIKES = 2.0
#cada cuántos segundos se mira si el blog de Bigotes está al día
INTERVALO_BLOG = 3600
#cada cuántos segundos revisa !botlog los historiales en busca de mensajes borrados
INTERVALO_BOTLOG = 300
#si la carpeta de datos (base de datos, copias y modelo) pasa de esto, se avisa en la consola
AVISO_DISCO = 800 * 1024 * 1024
#la sesión de AltAmino dura un día: cada cuánto se comprueba que sigue valiendo, tras cuántas
#comprobaciones fallidas seguidas se vuelve a entrar, y cada cuánto se renueva aunque valga
INTERVALO_SESION = 300
#cada cuánto, como mucho, se avisa de que AltAmino no responde bien
ESPERA_AVISO_SERVIDOR = 300
FALLOS_SESION = 3
RENOVAR_SESION = 12 * 3600
#anti-raid de imágenes: máximo de tareas simultáneas de clasificación/ráfaga en segundo plano
MAX_TAREAS_IMAGENES = 32
#cuántas imágenes se descargan y clasifican a la vez (cada una ocupa hasta 3 MB mientras espera)
IMAGENES_A_LA_VEZ = 2
ESPERA_LIMITE_IMAGENES = 300
#anti-raid: pausa entre cerrar un chat y el siguiente
PAUSA_SILENCIO = 0.5
#pausa entre los trozos de un mensaje largo
PAUSA_TROZOS = 0.4
#"Bigotes está escribiendo...": el aviso de fin por el websocket, y cuántos segundos como mucho
#se deja puesto si no llega a contestar
FIN_ESCRIBIENDO = 306
MAXIMO_ESCRIBIENDO = 30
#segundos entre seguir a una persona y a la siguiente
PAUSA_SEGUIR = 0.5
#si no sale ninguno, cuánto más se espera antes de reintentar
ESPERA_SI_FALLA_SEGUIR = 1800
#a partir de qué hora (la del ordenador del bot) se felicitan los cumpleaños
HORA_CUMPLEANOS = 10
#cada cuántos segundos se mira si ha salido una versión nueva de Minecraft
INTERVALO_VERSIONES = 1800
#cada cuánto se miran los avisos de versiones de Bigotes
INTERVALO_NOVEDADES_BIGOTES = 1800
#cada cuántos segundos se repite "estoy aquí" por el websocket (si no, la presencia caduca) y cada
#cuántos se vuelve a encender el interruptor de "en línea" del perfil (dura un día)
INTERVALO_PRESENCIA = 60
INTERVALO_EN_LINEA = 6 * 3600

#eventos de mensaje borrado: True si lo quitó la moderación, False si lo borró su autor
EVENTOS_BORRADO = {
    wsEvent.on_delete_message: False,
    wsEvent.on_text_message_force_removed: True,
    wsEvent.on_chat_removed_message: True,
    wsEvent.on_text_message_removed_by_admin: True,
}

#cuántos IDs de mensaje se recuerdan para no responder dos veces al mismo
MENSAJES_RECORDADOS = 5000
#un mensaje escrito más de estos segundos antes de encender el bot se ignora (por si AltAmino
#manda mensajes viejos al conectarse)
MARGEN_ARRANQUE = 30

#los mensajes de chat con un enlace no llegan por el websocket: AltAmino corta la conexión al
#mandarlos (visto en vivo el 2026-12-03, "socket closed: 257"), y solo llega su notificación.
#Con ella, Bigotes espera un poco y los busca en el historial del chat
ESPERA_MENSAJE_PERDIDO = 3
MENSAJES_A_RECUPERAR = 10
#los de hace más de esto ya no se recuperan (no se contesta a destiempo)
ANTIGUEDAD_RECUPERABLE = 120
#tras un corte del websocket se mira el historial de los chats con mensajes en estos últimos
#segundos, como mucho de tantos (los más recientes)
CHATS_ACTIVOS_SEGUNDOS = 600
CHATS_A_REVISAR = 5
ENLACE_EN_AVISO = re.compile(r"https?://|altamino\.top|aminoapps\.com", re.IGNORECASE)

#los comandos que responden con una tarjeta firmada con la foto de Bigotes (y los !top-...)
COMANDOS_CON_TARJETA = {"perfil", "ship", "vistazo", "explorar", "coleccion", "mob", "jefe", "atacar", "adivina"}

#los comandos que tardan (IA, servicios de fuera): mientras, se ve "Bigotes está escribiendo..."
#(también con todos los que dibujan una tarjeta, si las tarjetas están activadas)
COMANDOS_LENTOS = {"bigotes", "wiki", "server", "novedades"}

#avisos que la librería sabe leer pero que no sabemos si AltAmino manda (como pasó con los
#borrados). La primera vez que llega cada uno se apunta en la consola, para saber qué funciones
#se pueden construir encima (contestar al muro al momento, entrar al ser invitado...)
AVISOS_A_DESCUBRIR = (
    wsEvent.on_comment, wsEvent.on_reply, wsEvent.on_user_membership, wsEvent.on_vote_up,
    wsEvent.on_chat_tip, wsEvent.on_voice_chat_start, wsEvent.on_video_chat_start,
    wsEvent.on_screen_room_start, wsEvent.on_chat_pin_announcement, wsEvent.on_chat_title_changed,
    wsEvent.on_chat_add_cohost, wsEvent.on_join_request_received, wsEvent.on_strike_message,
)

#roles de AltAmino que cuentan como staff: líder, curador y agente
ROLES_STAFF = {100, 101, 102}


def es_staff(autor, config: Config) -> bool:
    if autor.userId in config.staff_ids:
        return True
    try:
        return int(autor.role or 0) in ROLES_STAFF
    except (TypeError, ValueError):
        return False
