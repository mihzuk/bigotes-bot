"""Ajustes del bot que el staff cambia desde el chat con !config, guardados en la base de datos.

El .env queda para los secretos y el arranque (cuenta, comunidad, base de datos). Lo demás se
cambia aquí sin tocar el servidor.

Cada comunidad tiene los suyos: !config en Sonic no cambia nada en Minecraft. ajustes.de(com_id)
da los de una comunidad; si allí no se ha cambiado un ajuste, vale el general (el de antes de
haber varias comunidades), después el del .env y, si tampoco, su valor por defecto. Los de
GLOBALES son de la cuenta de Bigotes y valen lo mismo en todas.
"""

import re
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from bot.nucleo import prefijos
from bot.nucleo.config import Config
from bot.nucleo.temas import GENERICO, TEMAS

#prefijo de las claves en la tabla de ajustes
CLAVE = "config:"
#una publicación de AltAmino se puede dar solo con su código (lo último del enlace)
ENLACE_PUBLICACION = "https://altamino.top/p/{codigo}"
_CODIGO_PUBLICACION = re.compile(r"[A-Za-z0-9_-]{4,40}")

SI = ("si", "sí", "1", "true", "on")
NO = ("no", "0", "false", "off")


@dataclass(frozen=True)
class Ajuste:
    descripcion: str
    #"si-no", "numero", "enlace", "publicacion", "zona", "texto", "tema", "prefijo" u "opcion"
    tipo: str
    por_defecto: str
    #el campo de Config (.env) que hacía esto antes, si lo había
    campo_env: str | None = None
    #con tipo "opcion": los valores que vale
    opciones: tuple[str, ...] = ()


#los que no salen en !config: detalles técnicos que no hace falta tocar (siguen funcionando)
OCULTOS = {"ia-modelo"}
#los de la cuenta de Bigotes, no de una comunidad: la hora (una sola para todo el bot), la
#espera entre comandos (un solo contador) y el modelo de la IA
GLOBALES = {"zona-horaria", "espera", "ia-modelo"}
#los que !config restaurar no toca aunque estén en el apartado: el tema cambia el mundo entero de
#la comunidad (moneda, datos, comandos), así que se cambia a mano
NO_SE_RESTAURAN = {"tema"}


#los apartados de !config, en el orden en que salen: el submenú se abre con !config comunidad
GRUPOS = {"comunidad": "Comunidad", "bienvenidas": "Bienvenidas", "bigotes": "Bigotes",
          "automatico": "Automático", "moderacion": "Moderación",
          "publicaciones": "Publicaciones e imágenes", "ia": "IA"}

#los de cada apartado que no se deducen del nombre (automod-..., anti-raid-..., ia-...)
_POR_APARTADO = {
    "comunidad": {"tema", "normas", "tag-presentacion", "avisos-nivel", "avisos-logros", "salas", "voz",
                  "zona-horaria"},
    "bienvenidas": {"bienvenida-chat", "bienvenida-muro", "despedida", "responder-muro"},
    "automatico": {"check-in", "seguir", "en-linea", "blog-bigotes", "likes-blogs", "gracias-propinas",
                   "aceptar-ascensos", "titulos-amino", "invitaciones", "novedades-bigotes"},
}


def grupo_de(clave: str) -> str:
    """El apartado de !config donde sale cada ajuste."""
    #lo que se publica (blogs, wikis...) y las imágenes, aparte: no cabe todo en un submenú
    if clave.startswith(("automod-publicaciones", "anti-raid-imagenes")):
        return GRUPOS["publicaciones"]
    if clave.startswith(("automod", "anti-raid", "botlog")):
        return GRUPOS["moderacion"]
    if clave.startswith("ia"):
        return GRUPOS["ia"]
    for apartado, claves in _POR_APARTADO.items():
        if clave in claves:
            return GRUPOS[apartado]
    return GRUPOS["bigotes"]


#lo que hace cada ajuste en pocas palabras, para los submenús de !config (la explicación entera
#sale con !config y su nombre)
CORTAS = {
    "prefijo": "símbolo de los comandos",
    "formato": "negrita y texto centrado",
    "lineas-mensaje": "líneas antes de partir",
    "tarjetas": "respuestas con imagen",
    "bienvenida-chat": "saludo al entrar al chat",
    "avisos-nivel": "aviso al subir de nivel",
    "avisos-logros": "aviso de logros y premios",
    "bienvenida-muro": "saludo en el muro",
    "despedida": "despedida al salir",
    "espera": "segundos entre comandos",
    "zona-horaria": "la hora de la comunidad",
    "tema": "el mundo de la comunidad",
    "normas": "enlace al blog de normas",
    "tag-presentacion": "tag de presentación",
    "responder-muro": "contesta en su muro",
    "titulos-amino": "títulos de AltAmino",
    "check-in": "check-in diario",
    "seguir": "sigue a todos los miembros",
    "en-linea": "punto verde de en línea",
    "blog-bigotes": "su blog, siempre al día",
    "salas": "sala de proyección",
    "voz": "notas de voz con !voz",
    "likes-blogs": "«me gusta» a blogs nuevos",
    "gracias-propinas": "gracias por las monedas",
    "aceptar-ascensos": "acepta ser curador",
    "invitaciones": "quién me mete en chats",
    "novedades-bigotes": "novedades de Bigotes",
    "automod": "vigila los mensajes",
    "automod-palabras": "palabras prohibidas",
    "automod-publicaciones": "vigila blogs, wikis, chats",
    "automod-publicaciones-accion": "qué hacer con ellas",
    "automod-publicaciones-limite": "flood de publicaciones",
    "automod-enlaces": "enlaces no permitidos",
    "automod-flood": "mensajes en ráfaga",
    "automod-menciones": "menciones masivas",
    "automod-mayusculas": "todo en mayúsculas",
    "automod-recordar": "recuerda la norma",
    "automod-borrar": "borra lo que no vale",
    "automod-expulsar": "saca cuentas de spam",
    "anti-raid": "avisa si entra mucha gente",
    "anti-raid-silencio": "chats en solo lectura",
    "anti-raid-minutos": "minutos de solo lectura",
    "anti-raid-limite": "nuevos que son demasiados",
    "anti-raid-imagenes": "vigila ráfagas de imágenes",
    "anti-raid-imagenes-limite": "imágenes por ráfaga",
    "anti-raid-imagenes-segundos": "segundos de la ráfaga",
    "anti-raid-imagenes-autores": "autores de la ráfaga",
    "anti-raid-imagenes-borrar": "borra hasta 50 recientes",
    "anti-raid-imagenes-clasificar": "detecta NSFW o gore",
    "anti-raid-imagenes-accion": "acciones NSFW por umbral",
    "botlog": "registro de borrados",
    "botlog-horas": "horas que guardo",
    "ia": "charla con IA",
    "ia-limite": "preguntas por persona",
    "ia-modelo": "modelo de la IA",
}


AJUSTES: dict[str, Ajuste] = {
    "prefijo": Ajuste("con qué empiezan los comandos de Bigotes aquí; vale uno de "
                      + " ".join(prefijos.SIMBOLOS)
                      + ", o una letra y uno, como b!. Si no lo cambias y otra cuenta responde a "
                      "comandos recientes de dos personas, pruebo automáticamente otro prefijo",
                      "prefijo", prefijos.INTERNO),
    "formato": Ajuste("usar los códigos de formato de Amino ([C], [B]...)", "si-no", "si", "formato"),
    "lineas-mensaje": Ajuste("cuántas líneas caben en un mensaje antes de que Amino lo corte con «…ver todo» "
                             "(si es más largo, lo mando en varios; 0: nunca partir)", "numero", "29"),
    "tarjetas": Ajuste("responder a !perfil, !top y !ship con una tarjeta como imagen", "si-no", "si",
                       "tarjetas"),
    "bienvenida-chat": Ajuste("dar la bienvenida en el chat a quien entra (el texto se cambia con "
                              "!bienvenida)", "si-no", "si"),
    "avisos-nivel": Ajuste("anunciar en el chat cuando alguien sube de nivel en AltAmino", "si-no", "si"),
    "avisos-logros": Ajuste("anunciar los logros y los premios del pase de temporada al conseguirlos (se "
                            "cobran igual)", "si-no", "si"),
    "bienvenida-muro": Ajuste("dar la bienvenida en el muro a quien entra en la comunidad", "si-no", "si",
                              "bienvenida_muro"),
    "despedida": Ajuste("despedirse en el chat cuando alguien se va", "si-no", "no", "despedida"),
    "espera": Ajuste("segundos que espera cada persona entre comandos (anti-spam)", "numero", "3",
                     "espera_comandos"),
    "zona-horaria": Ajuste("la hora de la comunidad (cumpleaños, !diario, misiones)", "zona",
                           "America/Bogota", "zona_horaria"),
    "tema": Ajuste("de qué va la comunidad: " + " o ".join(TEMAS) + " (cambia la moneda, la trivia, los "
                   "datos y los comandos que hay)", "tema", GENERICO),
    "normas": Ajuste("enlace al blog de las normas de la comunidad", "enlace", ""),
    "tag-presentacion": Ajuste("enlace al tag de presentación de la comunidad (o solo su código, lo último "
                               "del enlace)", "publicacion", ""),
    "responder-muro": Ajuste("contestar a los comentarios del muro de Bigotes", "si-no", "si"),
    "titulos-amino": Ajuste("poner títulos de verdad de AltAmino a quien gana premios (Bigotes tiene que ser "
                            "curador o líder)", "si-no", "no"),
    "check-in": Ajuste("que Bigotes haga el check-in diario en sus comunidades (sube de nivel como un miembro "
                       "más)", "si-no", "si"),
    "seguir": Ajuste("que Bigotes siga a TODOS los miembros de la comunidad y a cada uno que entre (poco a "
                     "poco). Viene apagado: seguir a todos puede parecer spam; mejor que cada uno lo pida con "
                     "!seguir", "si-no", "no"),
    "en-linea": Ajuste("que Bigotes salga en línea (punto verde) en las comunidades donde está", "si-no", "si"),
    "blog-bigotes": Ajuste("publicar el blog de Bigotes con todo lo que sabe hacer y tenerlo al día solo (lo "
                           "edita con cada versión o comando nuevo)", "si-no", "no"),
    "likes-blogs": Ajuste("dar «me gusta» a los blogs nuevos de la comunidad (como mucho 5 cada pocos minutos)",
                          "si-no", "no"),
    "gracias-propinas": Ajuste("dar las gracias en el chat a quien le da monedas (una vez cada pocos minutos por "
                               "persona)", "si-no", "si"),
    "salas": Ajuste("abrir la sala de proyección del chat y poner vídeos de YouTube con !poner (música o lo que "
                    "sea; cada móvil reproduce el vídeo)", "si-no", "no"),
    "voz": Ajuste("decir en una nota de voz lo que se escriba con !voz (sin groserías ni enlaces, con "
                  "espera entre notas y un máximo al día)", "si-no", "no"),
    "invitaciones": Ajuste("quién puede meterme en un chat invitándome desde la app (también privados y grupos): "
                           "todos, staff (solo líderes y curadores) o nadie", "opcion", "todos",
                           opciones=("todos", "staff", "nadie")),
    "novedades-bigotes": Ajuste("avisar en el chat elegido cuando sale una versión nueva de Bigotes",
                                "si-no", "no"),
    "aceptar-ascensos": Ajuste("aceptar solo las invitaciones del staff a curador o líder (nunca a agente)",
                               "si-no", "si"),
    #moderación: todo apagado de entrada; cada comunidad enciende lo que quiera
    "automod": Ajuste("vigilar los mensajes y avisar al staff de lo que no cumple las normas (los filtros de "
                      "abajo; el aviso llega al chat de !modlog)", "si-no", "no"),
    "automod-palabras": Ajuste("automod: palabras prohibidas (la lista se cambia con !filtro)", "si-no", "si"),
    "automod-enlaces": Ajuste("automod: enlaces a sitios que no están en !enlaces", "si-no", "no"),
    "automod-flood": Ajuste("automod: muchos mensajes seguidos o el mismo mensaje repetido", "si-no", "si"),
    "automod-menciones": Ajuste("automod: mencionar a mucha gente en un mensaje", "si-no", "si"),
    "automod-mayusculas": Ajuste("automod: mensajes largos escritos casi todo en mayúsculas", "si-no", "no"),
    "automod-recordar": Ajuste("automod: además de avisar al staff, recordarle la norma a quien escribió (en "
                               "el chat, respondiendo a su mensaje)", "si-no", "no"),
    "automod-borrar": Ajuste("automod: borrar al momento los mensajes con palabras prohibidas, enlaces no "
                             "permitidos, menciones masivas o flood (Bigotes tiene que ser curador o líder)",
                             "si-no", "no"),
    "automod-expulsar": Ajuste("automod: sacar del chat a las cuentas nuevas (menos de 3 días en la comunidad) "
                               "que hacen flood o mandan enlaces no permitidos: suelen ser bots de spam",
                               "si-no", "no"),
    "automod-publicaciones": Ajuste("vigilar lo que se publica fuera de los chats: blogs, encuestas, quizzes, "
                                    "wikis y chats públicos nuevos. Mira el texto con los filtros del automod "
                                    "(palabras, enlaces y mayúsculas), las imágenes si anti-raid-imagenes-"
                                    "clasificar está encendido y las oleadas de publicaciones (flood de una "
                                    "cuenta o raid de cuentas nuevas). Los avisos llegan al chat de !modlog",
                                    "si-no", "no"),
    "automod-publicaciones-accion": Ajuste("qué hacer con las publicaciones que salten: avisar; ocultar "
                                           "(curador o líder); o, además de ocultar, advertir, strike de 1 h o "
                                           "banear (líder). Por el texto, como mucho strike; banear solo con "
                                           "imágenes ≥99,9% en dos publicaciones distintas o con una oleada de "
                                           "cuentas nuevas. Nunca toca al staff",
                                           "opcion", "avisar",
                                           opciones=("avisar", "ocultar", "advertir", "strike", "banear")),
    "automod-publicaciones-limite": Ajuste("publicaciones de una misma cuenta en 10 minutos que ya son flood "
                                           "(0: no se mira)", "numero", "4"),
    "anti-raid": Ajuste("avisar al staff si entra mucha gente nueva en poco tiempo", "si-no", "no"),
    "anti-raid-silencio": Ajuste("anti-raid: poner en solo lectura unos minutos los chats públicos si hay un "
                                 "raid (solo puede en los chats donde Bigotes es anfitrión o coanfitrión)",
                                 "si-no", "no"),
    "anti-raid-minutos": Ajuste("anti-raid: cuántos minutos dura la solo lectura", "numero", "10"),
    "anti-raid-limite": Ajuste("anti-raid: cuántas personas nuevas en 10 minutos son demasiadas", "numero", "8"),
    "anti-raid-imagenes": Ajuste("vigilar ráfagas de imágenes de varias cuentas en un chat",
                                 "si-no", "no"),
    "anti-raid-imagenes-limite": Ajuste("anti-raid de imágenes: cantidad que activa la alarma", "numero", "6"),
    "anti-raid-imagenes-segundos": Ajuste("anti-raid de imágenes: ventana para contar la ráfaga", "numero", "30"),
    "anti-raid-imagenes-autores": Ajuste("anti-raid de imágenes: mínimo de cuentas distintas", "numero", "2"),
    "anti-raid-imagenes-borrar": Ajuste("en una ráfaga confirmada, borrar hasta 50 imágenes recientes del "
                                      "chat (Bigotes necesita permiso de curador o líder; puede borrar "
                                      "imágenes legítimas de un evento)", "si-no", "no"),
    "anti-raid-imagenes-clasificar": Ajuste("analizar en memoria las imágenes con un modelo local y avisar al "
                                           "staff si parecen explícitas o gore; las acciones se eligen con "
                                           "anti-raid-imagenes-accion. El filtro no es fiable al 100% y puede "
                                           "omitir imágenes o marcar imágenes seguras", "si-no", "no"),
    "anti-raid-imagenes-accion": Ajuste("requiere anti-raid-imagenes-clasificar. Elige: avisar; borrar desde "
                                       "80% (curador/líder); advertir desde 90%, strike de 1 h desde 97%, "
                                       "expulsar del chat desde 99,5% o banear desde 99,9% en dos imágenes "
                                       "distintas dentro de 15 min (líder para advertir/strike/banear; también "
                                       "borra la imagen ≥80%). El filtro no es fiable al 100%: puede omitir "
                                       "imágenes o marcar imágenes seguras.",
                                       "opcion", "avisar",
                                       opciones=("avisar", "borrar", "advertir", "strike", "expulsar", "banear")),
    "botlog": Ajuste("guardar unas horas lo que se escribe en los chats de grupo y públicos y avisar en el chat "
                     "de !botlog de los mensajes borrados (al apagarlo, se borra todo lo guardado)", "si-no", "no"),
    "botlog-horas": Ajuste("botlog: cuántas horas se guarda todo (de 1 a 24)", "numero", "24"),
    "ia": Ajuste("contestar con IA a !bigotes y a las menciones (quien cuida del bot tiene que darle su "
                 "clave)", "si-no", "no"),
    "ia-limite": Ajuste("preguntas a la IA por persona y día", "numero", "15"),
    "ia-modelo": Ajuste("el modelo de IA que se usa", "texto", "openai/gpt-oss-120b"),
}


def _texto_env(valor) -> str:
    if isinstance(valor, bool):
        return "si" if valor else "no"
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


def enlace_publicacion(valor: str) -> str | None:
    """El enlace de una publicación de AltAmino: tal cual si ya es un enlace, o el completo si
    solo se dio su código (lo último del enlace, como NqKtYLXx). None si no es ninguna de las dos."""
    valor = valor.strip()
    if valor.startswith(("http://", "https://")):
        return valor if " " not in valor else None
    return ENLACE_PUBLICACION.format(codigo=valor) if _CODIGO_PUBLICACION.fullmatch(valor) else None


def validar(clave: str, valor: str) -> str | None:
    """El valor ya limpio si es válido para ese ajuste, o None si no lo es."""
    ajuste = AJUSTES[clave]
    valor = valor.strip()
    if ajuste.tipo == "si-no":
        if valor.lower() in SI:
            return "si"
        if valor.lower() in NO:
            return "no"
        return None
    if ajuste.tipo == "numero":
        try:
            numero = float(valor.replace(",", "."))
        except ValueError:
            return None
        return _texto_env(numero) if 0 <= numero <= 600 else None
    if ajuste.tipo == "enlace":
        return valor if valor.startswith(("http://", "https://")) and " " not in valor else None
    if ajuste.tipo == "publicacion":
        return enlace_publicacion(valor)
    if ajuste.tipo == "texto":
        return valor if re.fullmatch(r"[\w.:/-]{1,80}", valor) else None
    if ajuste.tipo == "prefijo":
        return prefijos.valido(valor)
    if ajuste.tipo == "opcion":
        return valor.lower() if valor.lower() in ajuste.opciones else None
    if ajuste.tipo == "tema":
        return valor.lower() if valor.lower() in TEMAS else None
    if ajuste.tipo == "zona":
        try:
            ZoneInfo(valor)
        except (ZoneInfoNotFoundError, ValueError):
            return None
        return valor
    return None


class Ajustes:
    def __init__(self, db, config: Config | None = None, com_id=None):
        self._db = db
        self._config = config
        #la comunidad de estos ajustes (None: los generales)
        self.com_id = str(com_id) if com_id not in (None, "") else None

    def de(self, com_id) -> "Ajustes":
        """Los ajustes de una comunidad."""
        return Ajustes(self._db, self._config, com_id)

    def _clave(self, clave: str) -> str:
        """Dónde se guarda: config:302:ia en una comunidad, config:ia los generales."""
        if self.com_id and clave not in GLOBALES:
            return f"{CLAVE}{self.com_id}:{clave}"
        return CLAVE + clave

    def valor(self, clave: str) -> str:
        guardado = self._db.ajuste(self._clave(clave))
        if guardado is None and self._clave(clave) != CLAVE + clave:
            guardado = self._db.ajuste(CLAVE + clave)
        if guardado is not None:
            return guardado
        ajuste = AJUSTES[clave]
        if self._config is not None and ajuste.campo_env:
            return _texto_env(getattr(self._config, ajuste.campo_env))
        return ajuste.por_defecto

    def si(self, clave: str) -> bool:
        return self.valor(clave) == "si"

    def numero(self, clave: str) -> float:
        return float(self.valor(clave))

    def cambiado(self, clave: str) -> bool:
        """True si se cambió con !config (si no, vale el .env o el valor por defecto)."""
        return self._db.ajuste(self._clave(clave)) is not None

    def poner(self, clave: str, valor: str) -> str | None:
        """Guarda el ajuste. Devuelve el valor guardado, o None si no es válido."""
        limpio = validar(clave, valor)
        if limpio is not None:
            self._db.guardar_ajuste(self._clave(clave), limpio)
        return limpio

    def quitar(self, clave: str) -> None:
        """Vuelve al valor del .env o al de por defecto."""
        self._db.guardar_ajuste(self._clave(clave), None)


def pasar_a_comunidad(db, com_id) -> int:
    """Los ajustes generales de antes de haber varias comunidades pasan a ser de esta (la primera
    de BOT_COMUNIDAD_ID). Así lo que el staff de Minecraft configuró no se cuela en Sonic.
    Devuelve cuántos se pasaron; la segunda vez ya no hay ninguno."""
    pasados = 0
    for clave_db, valor in db.ajustes_que_empiezan(CLAVE).items():
        clave = clave_db[len(CLAVE):]
        if ":" in clave or clave in GLOBALES or clave not in AJUSTES:
            continue
        destino = f"{CLAVE}{com_id}:{clave}"
        if db.ajuste(destino) is None:
            db.guardar_ajuste(destino, valor)
        db.guardar_ajuste(clave_db, None)
        pasados += 1
    return pasados
