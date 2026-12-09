"""Moderación de lo que publica la gente fuera de los chats: blogs, encuestas, quizzes, wikis y
chats públicos nuevos.

Lo pide !config automod-publicaciones. Bigotes mira cada poco las publicaciones recientes de la
comunidad y, de cada una nueva:
- el texto (título, contenido, opciones de una encuesta, preguntas de un quiz, descripción de un
  chat) con los filtros del automod que tengan sentido fuera de un chat: palabras prohibidas,
  enlaces no permitidos y mayúsculas;
- las imágenes (las del contenido, el icono y el fondo de un chat), con el clasificador local de
  NSFW/NSFL, si la comunidad lo tiene encendido (anti-raid-imagenes-clasificar);
- las oleadas: muchas publicaciones de la misma cuenta en poco tiempo (flood) o de muchas cuentas
  nuevas a la vez (raid).

Qué se hace lo elige automod-publicaciones-accion (avisar, ocultar, advertir, strike o banear).
Aquí está solo la lógica, sin red: qué es nuevo, qué salta y hasta dónde se puede llegar.
"""

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from bot.funciones.moderacion import moderacion

#tipos de publicación, como se apuntan y se nombran en el modlog
BLOG = "blog"
ENCUESTA = "encuesta"
QUIZ = "quiz"
WIKI = "wiki"
CHAT = "chat"

#acciones, de la más suave a la más dura
AVISAR = "avisar"
OCULTAR = "ocultar"
ADVERTIR = "advertir"
STRIKE = "strike"
BANEAR = "banear"
ACCIONES = (AVISAR, OCULTAR, ADVERTIR, STRIKE, BANEAR)

#lo que se mira del texto: el flood y las menciones son cosas de chat
FILTROS_TEXTO = (moderacion.PALABRAS, moderacion.ENLACES, moderacion.MAYUSCULAS)
#un texto que se salta una norma nunca lleva a un ban: como mucho, un strike
TOPE_TEXTO = STRIKE
#confianza mínima del clasificador para cada acción (como en los chats); el ban pide además dos
#imágenes distintas de la misma cuenta
UMBRALES_IMAGEN = {OCULTAR: 0.8, ADVERTIR: 0.9, STRIKE: 0.97, BANEAR: 0.999}

#tipos de mediaList de AltAmino que son imágenes (100) o GIF (110... depende de la app)
_MEDIA_IMAGEN = (100, 110, 113)
#cuántas imágenes de una publicación se analizan, como mucho
MAX_IMAGENES = 4
#oleadas: ventana en segundos, publicaciones de una cuenta que son flood, y publicaciones de
#cuentas nuevas distintas que son raid
VENTANA = 600
RAID_PUBLICACIONES = 6
RAID_CUENTAS = 3
#lo que se recuerda de qué publicaciones ya se han mirado, por comunidad
CANTIDAD = 25


@dataclass(frozen=True)
class Publicacion:
    tipo: str
    objeto_id: str
    autor_id: str
    autor: str | None
    titulo: str
    texto: str
    imagenes: tuple[str, ...] = field(default=())
    #lo que AltAmino dice del autor con la publicación: su rol (100, 101, 102: staff) y cuándo
    #entró en la comunidad (para saber si es una cuenta nueva)
    autor_rol: int | None = None
    autor_entro: str | None = None

    @property
    def clave(self) -> tuple[str, str]:
        return self.tipo, self.objeto_id

    @property
    def todo_el_texto(self) -> str:
        return "\n".join(t for t in (self.titulo, self.texto) if t)


def _imagenes(media: list | None) -> list[str]:
    """Los enlaces de las imágenes de una mediaList de AltAmino ([[tipo, enlace, ...], ...])."""
    enlaces = []
    for item in media or []:
        if (isinstance(item, (list, tuple)) and len(item) > 1 and item[0] in _MEDIA_IMAGEN
                and isinstance(item[1], str)):
            enlaces.append(item[1])
    return enlaces


def _autor(datos: dict) -> dict:
    """Los campos del autor para Publicacion."""
    autor = datos.get("author") or {}
    uid = autor.get("uid") or (datos.get("extensions") or {}).get("creatorUid") or ""
    rol = autor.get("role")
    return {"autor_id": str(uid), "autor": autor.get("nickname"),
            "autor_rol": rol if isinstance(rol, int) else None, "autor_entro": autor.get("createdTime")}


def desde_blog(datos: dict) -> Publicacion | None:
    """Un blog, una encuesta o un quiz de AltAmino (vienen juntos en las publicaciones recientes)."""
    blog_id = datos.get("blogId")
    if not blog_id:
        return None
    textos = [datos.get("content") or ""]
    imagenes = _imagenes(datos.get("mediaList"))
    opciones = datos.get("polloptList") or []
    preguntas = datos.get("quizQuestionList") or []
    for parte in (*opciones, *preguntas):
        if isinstance(parte, dict):
            textos.append(parte.get("title") or "")
            imagenes += _imagenes(parte.get("mediaList"))
    tipo = ENCUESTA if opciones else QUIZ if preguntas else BLOG
    return Publicacion(tipo, str(blog_id), titulo=datos.get("title") or "",
                       texto="\n".join(t for t in textos if t), imagenes=tuple(imagenes[:MAX_IMAGENES]),
                       **_autor(datos))


def desde_wiki(datos: dict) -> Publicacion | None:
    wiki_id = datos.get("itemId")
    if not wiki_id:
        return None
    return Publicacion(WIKI, str(wiki_id), titulo=datos.get("label") or "", texto=datos.get("content") or "",
                       imagenes=tuple(_imagenes(datos.get("mediaList"))[:MAX_IMAGENES]), **_autor(datos))


def desde_chat(datos: dict) -> Publicacion | None:
    """Un chat público: su nombre, su descripción, su icono y su fondo."""
    chat_id = datos.get("threadId")
    if not chat_id:
        return None
    extensiones = datos.get("extensions") or {}
    imagenes = [datos.get("icon")]
    fondo = extensiones.get("bm")
    if isinstance(fondo, (list, tuple)) and len(fondo) > 1:
        imagenes.append(fondo[1])
    textos = [datos.get("content") or "", extensiones.get("announcement") or ""]
    return Publicacion(CHAT, str(chat_id), titulo=datos.get("title") or "",
                       texto="\n".join(t for t in textos if t),
                       imagenes=tuple(i for i in imagenes if isinstance(i, str) and i)[:MAX_IMAGENES],
                       **_autor(datos))


def nuevas(db, com_id, publicaciones: list[Publicacion], bot_id: str | None) -> list[Publicacion]:
    """Las que no se habían visto, de la más antigua a la más nueva; todas quedan apuntadas. La
    primera vez solo se apuntan: lo publicado antes de encenderlo no se juzga."""
    com_id = str(com_id)
    if not publicaciones:
        return []
    primera_vez = db.fila("SELECT 1 FROM publicaciones_vistas WHERE com_id = ? LIMIT 1", (com_id,)) is None
    claves = [f"{p.tipo}:{p.objeto_id}" for p in publicaciones]
    marcas = ",".join("?" * len(claves))
    vistas = {f["clave"] for f in db.filas(
        f"SELECT clave FROM publicaciones_vistas WHERE com_id = ? AND clave IN ({marcas})", (com_id, *claves))}
    ahora = db.ahora()
    resultado = []
    for clave, publicacion in zip(claves, publicaciones, strict=True):
        if clave in vistas:
            continue
        vistas.add(clave)
        db.ejecutar("INSERT OR IGNORE INTO publicaciones_vistas (com_id, clave, visto) VALUES (?, ?, ?)",
                    (com_id, clave, ahora))
        if not primera_vez and publicacion.autor_id and publicacion.autor_id != bot_id:
            resultado.append(publicacion)
    return list(reversed(resultado))


def revisar_texto(publicacion: Publicacion, activos: set[str], prohibidas: list[str],
                  permitidos: list[str]) -> list[moderacion.Falta]:
    """Lo que salta del automod en el texto de una publicación."""
    return moderacion.revisar(publicacion.todo_el_texto, 0, activos & set(FILTROS_TEXTO), prohibidas, permitidos)


def tope(accion: str, limite: str) -> str:
    """La acción elegida, sin pasar del límite: tope("banear", "strike") -> "strike"."""
    if accion not in ACCIONES:
        return AVISAR
    return ACCIONES[min(ACCIONES.index(accion), ACCIONES.index(limite))]


def mas_dura(una: str, otra: str) -> str:
    """La más dura de dos acciones: mas_dura("ocultar", "strike") -> "strike"."""
    return max(una, otra, key=lambda accion: ACCIONES.index(accion) if accion in ACCIONES else 0)


def accion_por_imagen(accion: str, confianza: float, pruebas_ban: int) -> str:
    """Hasta dónde se llega con una imagen: la acción elegida si la confianza llega a su umbral; si
    no, la más dura cuyo umbral sí alcanza. Un ban pide dos imágenes distintas."""
    if accion not in ACCIONES:
        return AVISAR
    for candidata in reversed(ACCIONES[1:ACCIONES.index(accion) + 1]):
        if confianza < UMBRALES_IMAGEN[candidata]:
            continue
        if candidata == BANEAR and pruebas_ban < 2:
            continue
        return candidata
    return AVISAR


@dataclass(frozen=True)
class Oleada:
    """Una oleada de publicaciones: flood de una cuenta o raid de muchas cuentas nuevas, con las
    publicaciones de esas cuentas que hay en la ventana (para ocultarlas también)."""
    raid: bool
    cuantas: int
    autores: tuple[str, ...]
    publicaciones: tuple[tuple[str, str], ...]


class Oleadas:
    """Cuenta las publicaciones recientes de cada comunidad (solo en memoria)."""

    def __init__(self, reloj: Callable[[], float] | None = None) -> None:
        self._reloj = reloj or time.time
        self._recientes: dict[str, deque] = {}
        self._avisado: dict[tuple, float] = {}
        #(comunidad, autor) -> hasta cuándo sus publicaciones cuentan como parte de una oleada
        self._marcados: dict[tuple[str, str], float] = {}

    def apuntar(self, com_id, publicacion: Publicacion, nueva: bool, limite_flood: int) -> Oleada | None:
        """Apunta una publicación. Devuelve la oleada si con ella se detecta una (y no se ha
        avisado de la misma hace poco): flood si una cuenta publica limite_flood o más en la
        ventana, raid si las cuentas nuevas suman RAID_PUBLICACIONES de RAID_CUENTAS distintas.
        Desde entonces, y durante la ventana, marcado() dice que esas cuentas están en oleada."""
        com_id = str(com_id)
        ahora = self._reloj()
        recientes = self._recientes.setdefault(com_id, deque())
        recientes.append((ahora, publicacion.autor_id, nueva, publicacion.clave))
        while recientes and ahora - recientes[0][0] > VENTANA:
            recientes.popleft()
        autor_id = publicacion.autor_id
        suyas = [clave for _, autor, _, clave in recientes if autor == autor_id]
        if limite_flood > 0 and len(suyas) >= limite_flood and self._toca((com_id, "flood", autor_id), ahora):
            return self._marcar(com_id, False, (autor_id,), ahora)
        de_nuevas = [autor for _, autor, es_nueva, _ in recientes if es_nueva]
        autores = tuple(dict.fromkeys(de_nuevas))
        if (nueva and len(de_nuevas) >= RAID_PUBLICACIONES and len(autores) >= RAID_CUENTAS
                and self._toca((com_id, "raid"), ahora)):
            return self._marcar(com_id, True, autores, ahora)
        return None

    def marcado(self, com_id, autor_id: str) -> bool:
        return self._marcados.get((str(com_id), autor_id), float("-inf")) > self._reloj()

    def _marcar(self, com_id: str, raid: bool, autores: tuple[str, ...], ahora: float) -> Oleada:
        for autor in autores:
            self._marcados[(com_id, autor)] = ahora + VENTANA
        claves = tuple(clave for _, autor, es_nueva, clave in self._recientes[com_id]
                       if autor in autores and (es_nueva or not raid))
        return Oleada(raid, len(claves), autores, claves)

    def _toca(self, clave: tuple, ahora: float) -> bool:
        if ahora - self._avisado.get(clave, float("-inf")) < VENTANA:
            return False
        self._avisado[clave] = ahora
        return True
