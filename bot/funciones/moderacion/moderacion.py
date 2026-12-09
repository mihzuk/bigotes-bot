"""Moderación: el registro de todo lo que pasa, el automod y el anti-raid.

Todo viene apagado: cada comunidad enciende lo que quiera con !config (automod, anti-raid...).

- Registro: cada aviso del automod y del anti-raid se guarda en la tabla moderacion, y se avisa
  en el chat del staff que se elija con !modlog aquí. (Reportar, avisar, sancionar y banear a
  mano se hace desde el menú de moderación de AltAmino.)
- Automod: mira cada mensaje de quien no es staff y dice qué normas parece saltarse. Por ahora
  solo avisa (Bigotes no borra nada hasta que sea curador).
- Anti-raid: cuenta cuánta gente nueva entra y avisa si son demasiados en poco tiempo.

Las palabras se comparan "normalizadas": en minúsculas, sin tildes, con los números que imitan
letras cambiados (h0l4 -> hola) y sin letras repetidas (holaaa -> hola), para que no se cuelen
escribiéndolas un poco distinto.
"""

import re
import time
import unicodedata
from collections import deque
from dataclasses import dataclass

from bot.nucleo.tiempo import leer_fecha_iso

#dónde se avisa al staff (el chat de !modlog aquí)
CLAVE_MODLOG = "modlog_chat:"

#tipos de lo que se apunta en el registro
AUTOMOD = "automod"
RAID = "raid"
PUBLICACION = "publicacion"
IMAGEN = "imagen"

#lo que mira el automod (el ajuste de cada uno es "automod-" + nombre)
PALABRAS = "palabras"
ENLACES = "enlaces"
FLOOD = "flood"
MENCIONES = "menciones"
MAYUSCULAS = "mayusculas"
FILTROS = (PALABRAS, ENLACES, FLOOD, MENCIONES, MAYUSCULAS)

#sitios a los que siempre se puede enlazar (la propia app y lo de Minecraft)
ENLACES_SIEMPRE = ("altamino.top", "aminoapps.com", "minecraft.net", "minecraft.wiki")

#flood: tantos mensajes en tantos segundos, o el mismo texto tantas veces seguidas
FLOOD_MENSAJES = 6
FLOOD_SEGUNDOS = 10
REPETIDO_VECES = 3
REPETIDO_SEGUNDOS = 60
#menciones: a partir de cuántas personas en un mensaje
MENCIONES_MAXIMO = 5
#mayúsculas: mensajes de al menos tantas letras con al menos esta parte en mayúsculas
MAYUSCULAS_LETRAS = 15
MAYUSCULAS_PARTE = 0.7
#etapa 2 (Bigotes curador): qué faltas hacen borrar el mensaje y cuáles sacan del chat a una
#cuenta nueva (las mayúsculas solo avisan)
BORRABLES = (PALABRAS, ENLACES, MENCIONES, FLOOD)
EXPULSABLES = (FLOOD, ENLACES)
#una cuenta es "nueva" si entró en la comunidad hace menos de esto
DIAS_CUENTA_NUEVA = 3
#en un raid, como mucho en tantos chats públicos (los de actividad más reciente)
RAID_MAX_CHATS = 20
#los chats en solo lectura por un raid y hasta cuándo: "silencio:{com_id}:{chat_id}" -> momento
CLAVE_SILENCIO = "silencio:"
#no se avisa dos veces de lo mismo de la misma persona en tanto tiempo
ESPERA_AVISO = 300
#anti-raid: se cuenta la gente nueva de los últimos tantos segundos, y tras avisar se espera
RAID_VENTANA = 600
RAID_ESPERA = 1800
#anti-raid de imágenes: pausa entre avisos y máximo de borrados por ráfaga
RAID_IMAGENES_ESPERA = 300
RAID_IMAGENES_MAX_BORRADO = 50

#números y símbolos que se usan para disimular letras
_DISFRACES = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_ENLACE = re.compile(r"(https?://|www\.)?((?:[a-z0-9-]+\.)+([a-z]{2,}))(?:[/?#]\S*)?", re.IGNORECASE)
#terminaciones de sitio que cuentan como enlace aunque no lleven http:// ni www. (así "bueno.ya"
#no es un enlace, pero "discord.gg/abc" sí)
_TERMINACIONES = {
    "com", "net", "org", "io", "gg", "me", "tv", "co", "es", "mx", "ar", "cl", "pe", "br", "ru", "top",
    "xyz", "app", "dev", "ly", "link", "site", "online", "info", "biz", "club", "live", "fun", "shop",
}
_PALABRA = re.compile(r"[a-zñ]+")


@dataclass(frozen=True)
class Falta:
    """Lo que el automod ha visto en un mensaje: el filtro y un detalle (la palabra, el sitio...)."""
    filtro: str
    detalle: str = ""


#normalizar textos

def normalizar(texto: str) -> str:
    """En minúsculas, sin tildes, sin disfraces y sin letras repetidas: "H0LAAA" -> "hola"."""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                         if unicodedata.category(c) != "Mn")
    return re.sub(r"(.)\1+", r"\1", sin_tildes.translate(_DISFRACES))


def palabras_de(texto: str) -> list[str]:
    return _PALABRA.findall(normalizar(texto))


#lo que mira el automod en cada mensaje

def palabra_prohibida(texto: str, prohibidas: list[str]) -> str | None:
    """La primera palabra (o frase) prohibida que aparece entera en el texto, o None."""
    palabras = palabras_de(texto)
    junto = f" {' '.join(palabras)} "
    for prohibida in prohibidas:
        buscada = " ".join(palabras_de(prohibida))
        if buscada and f" {buscada} " in junto:
            return prohibida
    return None


def sitios_enlazados(texto: str) -> list[str]:
    """Los dominios de los enlaces del texto ("https://www.ejemplo.com/x" -> "ejemplo.com")."""
    sitios = []
    for encontrado in _ENLACE.finditer(texto):
        prefijo, sitio, terminacion = encontrado.groups()
        if not prefijo and terminacion.lower() not in _TERMINACIONES:
            continue
        sitio = sitio.lower().removeprefix("www.")
        if sitio not in sitios:
            sitios.append(sitio)
    return sitios


def enlace_no_permitido(texto: str, permitidos: list[str]) -> str | None:
    """El primer sitio enlazado que no está permitido (ni es un subdominio de uno permitido)."""
    todos = [*ENLACES_SIEMPRE, *permitidos]
    for sitio in sitios_enlazados(texto):
        if not any(sitio == p or sitio.endswith("." + p) for p in todos):
            return sitio
    return None


def demasiadas_mayusculas(texto: str) -> bool:
    letras = [c for c in texto if c.isalpha()]
    if len(letras) < MAYUSCULAS_LETRAS:
        return False
    return sum(c.isupper() for c in letras) / len(letras) >= MAYUSCULAS_PARTE


class Flood:
    """Recuerda los últimos mensajes de cada persona en cada chat (solo en memoria)."""

    def __init__(self, reloj=None):
        self._reloj = reloj or time.time
        self._mensajes: dict[tuple[str, str], deque] = {}

    def revisar(self, chat_id: str, user_id: str, texto: str) -> Falta | None:
        ahora = self._reloj()
        recientes = self._mensajes.setdefault((chat_id, user_id), deque(maxlen=20))
        recientes.append((ahora, normalizar(texto or "").strip()))
        en_ventana = [t for t, _ in recientes if ahora - t <= FLOOD_SEGUNDOS]
        if len(en_ventana) >= FLOOD_MENSAJES:
            return Falta(FLOOD, f"{len(en_ventana)} mensajes en {FLOOD_SEGUNDOS} s")
        actual = recientes[-1][1]
        if actual:
            iguales = 0
            for momento, anterior in reversed(recientes):
                if ahora - momento > REPETIDO_SEGUNDOS or anterior != actual:
                    break
                iguales += 1
            if iguales >= REPETIDO_VECES:
                return Falta(FLOOD, f"el mismo mensaje {iguales} veces")
        return None


def revisar(texto: str, menciones: int, activos: set[str], prohibidas: list[str],
            permitidos: list[str]) -> list[Falta]:
    """Lo que salta del automod en un mensaje (sin el flood, que lleva memoria). activos: los
    filtros encendidos."""
    faltas = []
    texto = texto or ""
    if PALABRAS in activos:
        palabra = palabra_prohibida(texto, prohibidas)
        if palabra:
            faltas.append(Falta(PALABRAS, palabra))
    if ENLACES in activos:
        sitio = enlace_no_permitido(texto, permitidos)
        if sitio:
            faltas.append(Falta(ENLACES, sitio))
    if MENCIONES in activos and menciones >= MENCIONES_MAXIMO:
        faltas.append(Falta(MENCIONES, f"{menciones} personas"))
    if MAYUSCULAS in activos and demasiadas_mayusculas(texto):
        faltas.append(Falta(MAYUSCULAS))
    return faltas


class Avisados:
    """Para no avisar dos veces seguidas de lo mismo de la misma persona (solo en memoria)."""

    def __init__(self, espera: float = ESPERA_AVISO, reloj=None):
        self._espera = espera
        self._reloj = reloj or time.time
        self._ultimo: dict[tuple, float] = {}

    def permitir(self, *clave) -> bool:
        ahora = self._reloj()
        if ahora - self._ultimo.get(clave, float("-inf")) < self._espera:
            return False
        self._ultimo[clave] = ahora
        return True


class Raid:
    """Cuánta gente nueva ha entrado en cada comunidad en los últimos minutos."""

    def __init__(self, reloj=None):
        self._reloj = reloj or time.time
        self._entradas: dict[str, deque] = {}
        self._avisado: dict[str, float] = {}

    def contar(self, com_id, cuantos: int, limite: int) -> int | None:
        """Apunta a los que acaban de entrar. Si en la ventana ya son el límite o más (y no se
        ha avisado hace poco), devuelve cuántos son; si no, None."""
        ahora = self._reloj()
        entradas = self._entradas.setdefault(str(com_id), deque())
        entradas.extend([ahora] * cuantos)
        while entradas and ahora - entradas[0] > RAID_VENTANA:
            entradas.popleft()
        if limite <= 0 or len(entradas) < limite:
            return None
        if ahora - self._avisado.get(str(com_id), float("-inf")) < RAID_ESPERA:
            return None
        self._avisado[str(com_id)] = ahora
        return len(entradas)


class RaidImagenes:
    """Recuerda las imágenes recientes de cada chat, sin guardar su contenido."""

    def __init__(self, reloj=None):
        self._reloj = reloj or time.time
        self._entradas: dict[tuple[str, str], deque] = {}
        self._avisado: dict[tuple[str, str], float] = {}
        self._clasificaciones: dict[tuple[str, str], deque] = {}
        self._proxima_limpieza = 1000

    def contar(self, com_id: str, chat_id: str, user_id: str, message_id: str | None,
               limite: int, ventana: float,
               autores_minimos: int) -> tuple[int, int, list[str], list[str]] | None:
        """Devuelve el tamaño de una ráfaga si alcanza el límite y participan varias cuentas."""
        if limite <= 0 or ventana <= 0 or autores_minimos <= 0:
            return None
        ahora = self._reloj()
        clave = (str(com_id), chat_id)
        recientes = self._entradas.setdefault(clave, deque(maxlen=1000))
        while recientes and ahora - recientes[0][0] > ventana:
            recientes.popleft()
        recientes.append((ahora, user_id, message_id))
        if len(self._entradas) >= self._proxima_limpieza:
            self._limpiar(ahora)
            self._proxima_limpieza = len(self._entradas) + 100
        autores = {uid for _, uid, _ in recientes}
        if len(recientes) < limite or len(autores) < autores_minimos:
            return None
        if ahora - self._avisado.get(clave, float("-inf")) < RAID_IMAGENES_ESPERA:
            return None
        self._avisado[clave] = ahora
        ids = [mid for _, _, mid in recientes if mid]
        return len(recientes), len(autores), ids, sorted(autores)

    def quitar_autores(self, com_id: str, chat_id: str, autores_staff: set[str],
                       limite: int, ventana: float,
                       autores_minimos: int) -> tuple[int, int, list[str], list[str]] | None:
        """Excluye cuentas confirmadas de staff y reevalúa si la ráfaga sigue activa."""
        clave = (str(com_id), chat_id)
        recientes = self._entradas.get(clave)
        if not recientes:
            self._avisado.pop(clave, None)
            return None
        ahora = self._reloj()
        filtradas = deque(
            ((t, uid, mid) for t, uid, mid in recientes if uid not in autores_staff and ahora - t <= ventana),
            maxlen=1000,
        )
        if filtradas:
            self._entradas[clave] = filtradas
        else:
            self._entradas.pop(clave, None)
        autores = {uid for _, uid, _ in filtradas}
        if len(filtradas) < limite or len(autores) < autores_minimos:
            self._avisado.pop(clave, None)
            return None
        ids = [mid for _, _, mid in filtradas if mid]
        return len(filtradas), len(autores), ids, sorted(autores)

    def _limpiar(self, ahora: float) -> None:
        for clave, recientes in list(self._entradas.items()):
            while recientes and ahora - recientes[0][0] > RAID_VENTANA:
                recientes.popleft()
            if not recientes:
                del self._entradas[clave]
                self._avisado.pop(clave, None)
        for clave, recientes in list(self._clasificaciones.items()):
            while recientes and ahora - recientes[0][0] > 900:
                recientes.popleft()
            if not recientes:
                del self._clasificaciones[clave]

    def confirmar_imagen_nsfw(self, com_id: str, user_id: str, message_id: str | None,
                              confianza: float, huella: str | None,
                              umbral: float = 0.999, ventana: int = 900) -> int:
        """Cuenta imágenes distintas de alta confianza; guarda IDs y huellas solo en memoria."""
        if not message_id or not huella or confianza < umbral:
            return 0
        ahora = self._reloj()
        clave = (str(com_id), user_id)
        recientes = self._clasificaciones.setdefault(clave, deque(maxlen=10))
        while recientes and ahora - recientes[0][0] > ventana:
            recientes.popleft()
        if all(mid != message_id and firma != huella for _, mid, firma in recientes):
            recientes.append((ahora, message_id, huella))
        if len(self._clasificaciones) > 1000:
            for uid, datos in list(self._clasificaciones.items()):
                while datos and ahora - datos[0][0] > ventana:
                    datos.popleft()
                if not datos:
                    del self._clasificaciones[uid]
        return len(recientes)


#el chat del staff

def chat_modlog(db, com_id) -> str | None:
    return db.ajuste(CLAVE_MODLOG + str(com_id))


def poner_chat_modlog(db, com_id, chat_id: str | None) -> None:
    db.guardar_ajuste(CLAVE_MODLOG + str(com_id), chat_id)


#el registro

def apuntar(db, com_id, user_id: str, nickname: str | None, tipo: str, motivo: str = "",
            texto: str | None = None, por_id: str | None = None, por_nick: str | None = None,
            chat_id: str | None = None) -> int:
    """Apunta algo en el registro de moderación. Devuelve su número."""
    cursor = db.ejecutar(
        "INSERT INTO moderacion (com_id, user_id, nickname, tipo, motivo, texto, por_id, por_nick, chat_id, cuando) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (str(com_id), user_id, nickname, tipo, motivo, texto, por_id, por_nick, chat_id, db.ahora()))
    return cursor.lastrowid


def historial(db, com_id, user_id: str, cantidad: int = 10) -> list:
    """Lo último que hay apuntado de una persona, de lo más nuevo a lo más antiguo."""
    return db.filas("SELECT * FROM moderacion WHERE com_id = ? AND user_id = ? ORDER BY id DESC LIMIT ?",
                    (str(com_id), user_id, cantidad))


def cuentas(db, com_id, user_id: str) -> dict[str, int]:
    """Cuántas cosas de cada tipo tiene apuntadas una persona."""
    filas = db.filas("SELECT tipo, COUNT(*) AS n FROM moderacion WHERE com_id = ? AND user_id = ? GROUP BY tipo",
                     (str(com_id), user_id))
    return {f["tipo"]: f["n"] for f in filas}


def ultimos(db, com_id, tipo: str, cantidad: int = 10) -> list:
    return db.filas("SELECT * FROM moderacion WHERE com_id = ? AND tipo = ? ORDER BY id DESC LIMIT ?",
                    (str(com_id), tipo, cantidad))


#las listas que cambia el staff

def palabras_prohibidas(db, com_id) -> list[str]:
    return [f["palabra"] for f in db.filas("SELECT palabra FROM filtro_palabras WHERE com_id = ? ORDER BY palabra",
                                           (str(com_id),))]


def prohibir(db, com_id, palabra: str) -> bool:
    """Añade una palabra o frase. False si ya estaba (o si no tiene ninguna letra)."""
    palabra = " ".join(palabra.lower().split())
    if not any(c.isalpha() for c in palabra) or palabra in palabras_prohibidas(db, com_id):
        return False
    db.ejecutar("INSERT INTO filtro_palabras (com_id, palabra) VALUES (?, ?)", (str(com_id), palabra))
    return True


def permitir_palabra(db, com_id, palabra: str) -> bool:
    cursor = db.ejecutar("DELETE FROM filtro_palabras WHERE com_id = ? AND palabra = ?",
                         (str(com_id), " ".join(palabra.lower().split())))
    return cursor.rowcount > 0


def sitios_permitidos(db, com_id) -> list[str]:
    return [f["dominio"] for f in db.filas("SELECT dominio FROM enlaces_permitidos WHERE com_id = ? ORDER BY dominio",
                                           (str(com_id),))]


def dominio_de(texto: str) -> str | None:
    """"https://www.ejemplo.com/x" o "ejemplo.com" -> "ejemplo.com"; None si no parece un sitio."""
    sitios = sitios_enlazados(texto)
    return sitios[0] if sitios else None


def permitir_sitio(db, com_id, dominio: str) -> bool:
    if dominio in sitios_permitidos(db, com_id):
        return False
    db.ejecutar("INSERT INTO enlaces_permitidos (com_id, dominio) VALUES (?, ?)", (str(com_id), dominio))
    return True


def quitar_sitio(db, com_id, dominio: str) -> bool:
    cursor = db.ejecutar("DELETE FROM enlaces_permitidos WHERE com_id = ? AND dominio = ?", (str(com_id), dominio))
    return cursor.rowcount > 0


#etapa 2: acciones de Bigotes como curador

def hay_que_borrar(faltas: list[Falta]) -> bool:
    return any(f.filtro in BORRABLES for f in faltas)


def hay_que_expulsar(faltas: list[Falta]) -> bool:
    return any(f.filtro in EXPULSABLES for f in faltas)


def es_cuenta_nueva(entro: str | None, ahora: float) -> bool:
    """Si entró en la comunidad hace menos de DIAS_CUENTA_NUEVA (si no se sabe, no lo es)."""
    momento = leer_fecha_iso(entro)
    return momento is not None and ahora - momento < DIAS_CUENTA_NUEVA * 86400


def puede_cerrar(chat: dict, bot_id: str | None) -> bool:
    """Si Bigotes puede poner ese chat en solo lectura: hace falta ser su anfitrión o
    coanfitrión (ser curador no basta: AltAmino responde "ActionNotAllowed", probado en vivo
    el 2026-12-01)."""
    if not bot_id:
        return False
    anfitrion = (chat.get("author") or {}).get("uid") or chat.get("uid")
    coanfitriones = (chat.get("extensions") or {}).get("coHost") or []
    return anfitrion == bot_id or bot_id in coanfitriones


def chats_para_silenciar(chats: list[dict], bot_id: str | None) -> list[str]:
    """Los chats públicos con actividad más reciente donde Bigotes es anfitrión o coanfitrión,
    como mucho RAID_MAX_CHATS."""
    publicos = [c for c in chats if c.get("type") == 2 and c.get("threadId") and puede_cerrar(c, bot_id)]
    publicos.sort(key=lambda c: leer_fecha_iso(c.get("latestActivityTime")) or 0, reverse=True)
    return [c["threadId"] for c in publicos[:RAID_MAX_CHATS]]


def silenciar(db, com_id, chat_id: str, hasta: float) -> None:
    db.guardar_ajuste(f"{CLAVE_SILENCIO}{com_id}:{chat_id}", str(int(hasta)))


def silencios_vencidos(db, ahora: float) -> list[tuple[str, str]]:
    """Los chats cuya solo lectura ya tiene que terminar: (com_id, chat_id). Se guardan en la
    base de datos, así un reinicio no deja un chat cerrado para siempre."""
    vencidos = []
    for clave, hasta in db.ajustes_que_empiezan(CLAVE_SILENCIO).items():
        try:
            momento = float(hasta)
        except ValueError:
            momento = 0
        if momento <= ahora:
            com_id, _, chat_id = clave.removeprefix(CLAVE_SILENCIO).partition(":")
            vencidos.append((com_id, chat_id))
    return vencidos


def quitar_silencio(db, com_id, chat_id: str) -> None:
    db.guardar_ajuste(f"{CLAVE_SILENCIO}{com_id}:{chat_id}", None)
