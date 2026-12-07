"""El blog de presentación de Bigotes: todo lo que sabe hacer, sus novedades y dónde está su código.

- Se monta solo con las secciones de !ayuda y la última versión del CHANGELOG, así que nunca se
  queda atrás: un comando nuevo o una versión nueva cambian el texto.
- Lo publica una vez en cada comunidad y apunta su ID. Si el texto cambia, edita ese mismo blog
  (no publica otro). Si al editarlo ya no existe (alguien lo borró), lo vuelve a publicar.
- Viene apagado: se enciende con !config blog-bigotes si.

Comprobado en vivo el 2026-12-01: publicar, editar y borrar, y que los enlaces de texto como
[NORMAS|ndc://...] se ven como la palabra subrayada.
"""

import hashlib
import re
from pathlib import Path

from bot.dibujo import estilo
from bot.funciones.ayuda.secciones import seccion_staff, secciones_de
from bot.funciones.ayuda.textos import DETALLES_AYUDA
from bot.nucleo import prefijos
from bot.nucleo.temas import MINECRAFT, Tema
from bot.textos.base import P
from bot.version import VERSION

TITULO = "Bigotes, el gato guardián: todo lo que sé hacer"
REPOSITORIO = "https://github.com/mihzuk/bigotes-bot"
NOVEDADES = f"{REPOSITORIO}/releases"
GUIA = f"{REPOSITORIO}#monta-tu-propio-bigotes"
#cuántas novedades de la última versión salen en el blog (el resto, en NOVEDADES)
MAX_NOVEDADES = 6
#palabras con las que se reconoce el blog de normas entre los destacados
PALABRAS_NORMAS = ("norma", "regla")


def sub(titulo: str) -> str:
    """Un subtítulo subrayado encima de un párrafo: "[CU]Título" y el párrafo debajo."""
    return f"[CU]{titulo}\n"


#los textos fijos del blog, con la voz de Bigotes. Los comandos salen solos de !ayuda: aquí solo
#va lo que no es un comando
_PRESENTACION_INICIAL = (
    "¡Miau! Soy Bigotes, el gato guardián de esta comunidad. Doy la bienvenida a quien llega, "
    "recuerdo las normas, reparto consejos de Minecraft y, como buen gato, mantengo a los creepers "
    "bien lejos."
)
PRESENTACION = [
    _PRESENTACION_INICIAL,
    "Aquí está todo lo que sé hacer en esta comunidad, explicado paso a paso.",
]
#entre las dos frases va la presentación del tema de la comunidad (su tema.json)
PARA_EMPEZAR = [
    sub("El menú") +
    f"Escribe {P}ayuda en cualquier chat donde esté y te enseño el menú. Si quieres saber más de un "
    f"comando, escribe {P}ayuda y su nombre: {P}ayuda trivia.",
    sub("Invítame") +
    "¿Me quieres en otro chat? Invítame desde la app, como a cualquier miembro, y entro solo: a un "
    f"chat público, a un grupo privado o a un privado de dos. También vale {P}unete con el enlace de "
    "un chat público.",
    sub("Copiar comandos") +
    "Los comandos van con ! delante. Si los copias de este blog en negrita (!𝗱𝗶𝗮𝗿𝗶𝗼), también los "
    "entiendo.",
]
INDICE = [
    "Abajo están todos mis comandos, sección por sección, como en el menú de !ayuda. Después, lo "
    "que hago solo, la moderación, la IA, qué pasa con tus datos y cómo tener tu propio Bigotes.",
]
NOTA_STAFF = ("Estos comandos son solo para líderes y curadores (o quien el staff añada). Con "
              f"{P}ayuda-staff salen en el chat.")
MODERACION = [
    sub("Cómo vigilo") +
    "Vigilo los chats a todas horas, pero solo hago lo que el staff enciende con !config: viene todo "
    "apagado. Lo manual (reportar, avisar, sancionar, banear) se sigue haciendo desde el menú de "
    "moderación de AltAmino.",
    sub("El automod") +
    "El automod (!config automod si) mira las palabras prohibidas, los enlaces a sitios no "
    "permitidos, el flood (muchos mensajes seguidos o el mismo repetido), las menciones masivas y "
    "los mensajes en mayúsculas. Cada filtro se enciende por separado. Las palabras prohibidas las "
    "detecto aunque las escriban con tildes, números (h0l4) o letras repetidas.",
    sub("Los avisos") +
    "Cuando algo no cumple, aviso al staff en el chat que hayan elegido con !modlog aquí. De lo "
    "mismo aviso como mucho una vez cada 5 minutos por persona, y nunca miro al staff. Con "
    "automod-recordar, además le recuerdo la norma a quien escribió.",
    sub("Si soy curador") +
    "Si soy curador o líder, puedo actuar solo: automod-borrar borra al momento el spam (las "
    "mayúsculas solo avisan) y automod-expulsar saca del chat a las cuentas nuevas, de menos de 3 "
    "días, que hacen flood o mandan enlaces no permitidos, que suelen ser bots de spam.",
    sub("El anti-raid") +
    "El anti-raid (!config anti-raid si) avisa si entra mucha gente nueva en 10 minutos. Con "
    "anti-raid-silencio, además pongo en solo lectura los chats públicos más activos donde soy "
    "anfitrión o coanfitrión, y los vuelvo a abrir solo al terminar, aunque me reinicien.",
    sub("Las imágenes") +
    "anti-raid-imagenes detecta ráfagas de varias cuentas; no decide si las imágenes son dañinas. "
    "Con anti-raid-imagenes-clasificar, un modelo local busca posibles imágenes explícitas o gore y "
    "avisa en !modlog. Las analiza temporalmente en memoria; no las guardo ni las envío a un servicio "
    "de IA. anti-raid-imagenes-accion empieza en avisar; borrar, advertir, strike, expulsar y banear "
    "son opciones configurables. Por defecto, la alarma de ráfaga salta con 6 imágenes de 2 cuentas "
    "en 30 segundos; cuenta volumen, no contenido. Un ban exige dos imágenes distintas del mismo "
    "autor con al menos 99,9% en una ventana de 15 minutos; esa ventana no retrasa la alarma ni el "
    "borrado de una imagen detectada. El modelo puede equivocarse, así que conviene revisar los avisos "
    "antes de activar castigos. Las ráfagas también pueden borrar hasta 50 imágenes o pausar el chat, "
    "pero ambas acciones vienen apagadas.",
]
LO_QUE_HAGO_SOLO = [
    sub("Bienvenidas") +
    "Doy la bienvenida en el chat a quien entra, con las normas más importantes, el staff y por "
    "dónde empezar, y a quien se une a la comunidad le dejo esa bienvenida en el muro de su perfil.",
    sub("Cada día y cada semana") +
    "Contesto a los comentarios de mi muro, felicito los cumpleaños, aviso de los eventos un día "
    "antes, una hora antes y al empezar, y cada domingo por la tarde publico el resumen de la semana "
    "donde el staff lo pida.",
    sub("Mi cuenta") +
    "Hago el check-in cada día y juego su lotería y salgo en línea. Sigo a quien me lo pide con "
    f"{P}seguir, y si el staff lo enciende, sigo a todos los miembros o doy «me gusta» a los blogs nuevos.",
    sub("Ascensos") +
    "Si el staff me invita a ser curador o líder, acepto solo. Nunca acepto ser agente ni dueño de la "
    "comunidad.",
    sub("Este blog") +
    "Y este blog lo escribo yo: cuando aprendo algo nuevo, lo actualizo.",
]
IA = [
    sub("Cómo se usa") +
    f"Con {P}bigotes y una pregunta, o mencionándome, te contesto con IA y con mi personalidad. "
    f"Recuerdo la charla un rato; {P}bigotes olvidar la borra.",
    sub("Ten en cuenta") +
    "Es opcional y la enciende el staff. Cada persona tiene un número de preguntas al día. Las "
    "respuestas las escribe una IA y pueden tener errores: para lo importante, pregunta al staff.",
]
PRIVACIDAD = [
    sub("Lo que guardo") +
    "Guardo lo necesario para los juegos y los rankings: tus esmeraldas, tus niveles, tus logros y "
    "cosas así. Los mensajes borrados solo los recuerdo una hora y en memoria, nunca en disco, para "
    f"que el staff pueda verlos con {P}borrados.",
    sub("Lo que mando fuera") +
    "{servicios}Si le escribes con IA, mando la pregunta, tu apodo y los últimos mensajes de esa charla. "
    f"Con {P}voz, mando el texto al servicio de voces de Microsoft para convertirlo en audio. "
    f"Cuando el staff prepara un blog con {P}presentacion, mando las preguntas y los títulos de la "
    "publicación elegida: no las respuestas largas ni las imágenes.",
]
#lo que se pregunta fuera en las comunidades de Minecraft (!server, !wiki y las versiones)
SERVICIOS_MINECRAFT = (f"Para {P}server, {P}wiki y los avisos de versiones de Minecraft pregunto a servicios "
                       "públicos, y solo les mando lo que se busca. ")
CODIGO_ABIERTO = [
    sub("Libre y gratis") +
    "Mi código es libre (licencia MIT): cualquiera puede usarlo, copiarlo, cambiarlo y compartirlo. "
    "Cualquier comunidad de AltAmino puede tener su propio Bigotes, gratis, siguiendo la guía de "
    "GitHub.",
    sub("Ideas y fallos") +
    "Las ideas y los fallos se apuntan en GitHub, o se le cuentan al staff. Lo que viene está en el "
    "tablero del proyecto, y lo nuevo de cada versión, en NOVEDADES.",
]
#lo de todas las comunidades; cada tema añade lo de su mundo (el campo creditos de su tema.json)
CREDITOS = [
    "Las texturas de las tarjetas son de Minetest Game (CC BY-SA 3.0), y las tipografías, Nunito y "
    "Pixelify Sans (SIL Open Font License). No soy un proyecto oficial de AltAmino.",
]

_CHANGELOG = Path(__file__).resolve().parents[3] / "CHANGELOG.md"
#lo que añade el CHANGELOG al final de cada novedad: " ([abc1234](https://...))"
_ENLACE_COMMIT = re.compile(r"\s*\(\[[0-9a-f]{7,}\]\([^)]*\)\)")
_ENLACE_MD = re.compile(r"\[([^\]]+)\]\([^)]*\)")


def enlace(texto: str, destino: str) -> str:
    """Un enlace de texto de Amino: se ve solo la palabra, subrayada, y lleva a destino."""
    return f"[{texto}|{destino}]"


def enlace_normas(ajuste: str | None, destacados: list[dict], com_id) -> str | None:
    """A dónde lleva NORMAS: el enlace que puso el staff en !config normas o, si no hay, el blog
    destacado que se llama «normas» o «reglas»."""
    if ajuste:
        return ajuste
    for blog in destacados:
        titulo = (blog.get("title") or "").lower()
        if blog.get("blogId") and any(p in titulo for p in PALABRAS_NORMAS):
            return f"ndc://x{com_id}/blog/{blog['blogId']}"
    return None


def novedades(changelog: str | None = None,
              categorias: frozenset[str] | None = None) -> tuple[str | None, list[str]]:
    """La última versión del CHANGELOG y sus novedades, ya limpias para Amino."""
    if changelog is None:
        try:
            changelog = _CHANGELOG.read_text(encoding="utf-8")
        except OSError:
            return None, []
    version, categoria, lineas = None, None, []
    for linea in changelog.splitlines():
        if linea.startswith("## "):
            if version:
                break
            version = _ENLACE_MD.sub(r"\1", linea[3:]).split(" ")[0]
        elif version and linea.startswith("### "):
            categoria = linea[4:].strip().lower()
        elif version and linea.startswith("* ") and (categorias is None or categoria in categorias):
            texto = _ENLACE_MD.sub(r"\1", _ENLACE_COMMIT.sub("", linea[2:])).replace("`", "").strip()
            lineas.append(texto[:1].upper() + texto[1:])
    return version, lineas


def contenido(normas: str | None, version: str = VERSION, changelog: str | None = None,
              tema: Tema = MINECRAFT, apagados: frozenset[str] = frozenset(), prefijo: str = "!",
              tag_presentacion: str | None = None) -> str:
    """El texto entero del blog, ya con el formato de Amino y el tema de la comunidad: solo los
    comandos que hay allí, y su moneda."""
    partes = [
        estilo.encabezado("Bigotes", "el gato guardián de la comunidad"),
        "",
        PRESENTACION[0],
        tema.presentacion,
        *PRESENTACION[1:],
        "",
    ]
    if normas:
        partes.append(enlace("NORMAS", normas))
    if tag_presentacion:
        partes.append(enlace("TAG DE PRESENTACIÓN", tag_presentacion))
    partes += [enlace("NOVEDADES", NOVEDADES), enlace("GITHUB", REPOSITORIO), ""]
    partes += _apartado("Para empezar", PARA_EMPEZAR, tema.separador)
    partes += [_parte(INDICE), ""]

    explicados: set[str] = set()
    for titulo, de_que_va, filas in secciones_de(tema, apagados).values():
        partes += _comandos(titulo, de_que_va, filas, explicados)
    partes += _comandos(*seccion_staff(tema), explicados, nota=NOTA_STAFF)

    partes += _apartado("Moderación automática", MODERACION, tema.separador)
    partes += _apartado("Lo que hago solo", LO_QUE_HAGO_SOLO, tema.separador)
    partes += _apartado("Charlar conmigo (IA)", IA, tema.separador)
    servicios = SERVICIOS_MINECRAFT if "minecraft" in tema.mundos else ""
    partes += _apartado("Tus datos", [texto.replace("{servicios}", servicios) for texto in PRIVACIDAD], tema.separador)

    ultima, lista = novedades(changelog)
    if lista:
        partes += [estilo.titulo_seccion(f"Novedades de la {ultima or version}"), estilo.PUNTOS]
        partes += [f"{estilo.VIÑETA} {texto}" for texto in lista[:MAX_NOVEDADES]]
        if len(lista) > MAX_NOVEDADES:
            #el enlace en su propia línea: así es como se comprobó que AltAmino lo dibuja
            partes += [f"y {len(lista) - MAX_NOVEDADES} más en:", enlace("NOVEDADES", NOVEDADES)]
        partes.append("")

    partes += _apartado("Código abierto", CODIGO_ABIERTO, tema.separador)
    partes += [enlace("CÓMO MONTARLO", GUIA), enlace("GITHUB", REPOSITORIO), ""]
    partes += _apartado("Créditos", CREDITOS + ([tema.creditos] if tema.creditos else []), tema.separador)
    partes += [f"[C]Versión {version}", estilo.cierre()]
    #la moneda y las palabras de la comunidad (anillos en Sonic), antes de las negritas
    return prefijos.a_la_comunidad(estilo.vestir(tema.adaptar("\n".join(partes))), prefijo)


def _parte(parrafos: list[str], separador: str | None = None) -> str:
    """Párrafos separados por una línea en blanco y, si se da, el separador del tema en medio."""
    return (f"\n\n{separador}\n\n" if separador else "\n\n").join(parrafos)


def _apartado(titulo: str, parrafos: list[str], separador: str | None = None) -> list[str]:
    return [estilo.titulo_seccion(titulo), estilo.PUNTOS, _parte(parrafos, separador), ""]


def _comandos(titulo: str, de_que_va: str, filas: list[tuple[str, str]], explicados: set[str],
              nota: str | None = None) -> list[str]:
    """Una sección de !ayuda con la explicación larga de cada comando (la de !ayuda comando).
    Si un comando sale en dos secciones, su explicación va solo la primera vez."""
    lineas = [estilo.titulo_seccion(titulo), f"[CI]{de_que_va}", estilo.PUNTOS]
    if nota:
        lineas += [nota, ""]
    for comando, corta in filas:
        #el comando en negrita, lo que hace en cursiva y debajo la explicación larga
        lineas += [f"[CB]{estilo.VIÑETA} {comando}", f"[CI]{corta}"]
        nombre = comando.split(" ")[0].removeprefix(P)
        detalle = DETALLES_AYUDA.get(nombre)
        if detalle and nombre not in explicados:
            lineas.append(detalle)
            explicados.add(nombre)
        lineas.append("")
    return lineas


def huella(texto: str) -> str:
    """Una huella corta del texto, para saber si cambió desde la última vez."""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


def _clave(com_id, que: str) -> str:
    return f"blog-bigotes:{com_id}:{que}"


def guardado(db, com_id) -> tuple[str | None, str | None]:
    """El ID del blog publicado en esa comunidad y la huella de su texto."""
    return db.ajuste(_clave(com_id, "id")), db.ajuste(_clave(com_id, "huella"))


def apuntar(db, com_id, blog_id: str | None, texto: str | None = None) -> None:
    """Apunta el blog publicado (o lo olvida con None, para volver a publicarlo)."""
    db.guardar_ajuste(_clave(com_id, "id"), blog_id)
    db.guardar_ajuste(_clave(com_id, "huella"), huella(texto) if blog_id and texto else None)


def que_toca(db, com_id, texto: str) -> str | None:
    """"publicar" si aún no hay blog, "editar" si el texto cambió, o None si está al día."""
    blog_id, anterior = guardado(db, com_id)
    if not blog_id:
        return "publicar"
    return None if anterior == huella(texto) else "editar"


def no_existe(error: Exception) -> bool:
    """Si AltAmino dice que el blog ya no existe (alguien lo borró)."""
    return "does not exist" in str(error).lower()
