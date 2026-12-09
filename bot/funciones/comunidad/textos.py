"""Perfil, normas, staff, bienvenidas, rankings, cumpleaños, agradecimientos y otros chats."""

from bot.dibujo.estilo import (
    SEPARADOR,
    VIÑETA,
    bloque,
    centrado,
    cierre,
    encabezado,
    lista,
    mencion,
    seccion,
    versalitas,
)
from bot.textos.base import NOMBRE_BOT, P, nombre

#las filas de la ficha cambian según lo que se sepa de la persona
PERFIL_ENCABEZADO = encabezado("Ficha de {nombre}", "según mis bigotes")
ETIQUETA_NIVEL = "Nivel"
ETIQUETA_REPUTACION = "Reputación"
ETIQUETA_MENSAJES = "Mensajes"
ETIQUETA_DESDE = "Le conozco desde"
ETIQUETA_TRIVIA = "Aciertos en la trivia"
ETIQUETA_GRACIAS = "Gracias recibidas"
ETIQUETA_PAREJA = "Casado/a con"
ETIQUETA_ESMERALDAS = "Esmeraldas"
ETIQUETA_TITULO = "Título"
ETIQUETA_MASCOTA = "Mascota"

#tarjeta de perfil: la línea bajo el nombre y el texto corto que acompaña a la imagen
TARJETA_DESDE = "Le conozco desde el {desde}"
TARJETA_SIN_MENSAJES = "Aún no le he visto escribir por aquí"
TARJETA_CASADO = "Casado/a con {pareja}"
PIE_PERFIL = "[C]୨ ꜰɪᴄʜᴀ ᴅᴇ {nombre} ୧\n[CI]según mis bigotes"


def perfil(nombre: str, filas: list[tuple[str, str]]) -> str:
    return bloque(
        PERFIL_ENCABEZADO.format(nombre=nombre),
        "",
        lista(filas, etiquetas_versalitas=True),
    )


#cuando Bigotes ve que alguien ha subido de nivel en AltAmino
SUBIDA_NIVEL = bloque(
    "[CB]୨ ¡{nombre} ha subido al nivel {nivel}! ୧",
    centrado("¡Enhorabuena! Sigue así y llegarás lejos"),
    cierre(),
)

#easter egg: cuando piden el perfil del propio bot
PERFIL_YO = bloque(
    encabezado("¡Oye, pero ese soy yo!", "bueno, ahí va mi ficha"),
    "",
    lista([
        ("Vidas", "9 (de momento)"),
        ("Monstruos que han pasado", "0"),
        ("Siestas al día", "todas las que puedo"),
    ], etiquetas_versalitas=True),
    "",
    cierre(),
)

PERFIL_DESCONOCIDO = "Mmm, a esa persona todavía no la he olido por aquí. Que escriba algo y la apunto."


#las normas están en el reglas.json de cada tema y el staff las cambia con !regla
def reglas(normas: list[str], enlace: str = "") -> str:
    return bloque(
        encabezado("Reglas de la casa", "las vigilo desde el tejado"),
        "",
        *(f"{i}. {norma}" for i, norma in enumerate(normas, start=1)),
        *(["", f"[I]Todas las normas: {enlace}"] if enlace else []),
        "",
        SEPARADOR,
    )


#cuántas normas salen en la bienvenida (las primeras)
NORMAS_EN_BIENVENIDA = 3


def resumen_normas(normas: list[str], enlace: str) -> list[str]:
    lineas = [f"{i}. {norma}" for i, norma in enumerate(normas[:NORMAS_EN_BIENVENIDA], start=1)]
    lineas.append(f"[I]Todas las normas: {enlace}" if enlace else f"[I]Todas las normas: {P}reglas")
    return lineas


#!seguir
SEGUIR_OK = f"¡Hecho, {{nombre}}! Ya te sigo. Si cambias de idea: {P}dejar-de-seguir"
DEJAR_DE_SEGUIR_OK = "Vale, {nombre}: ya no te sigo. Sin rencores, ¡miau!"
SEGUIR_FALLO = "Ahora mismo AltAmino no me deja hacerlo. Prueba en un rato."


def nombres_en_lista(nombres: list[str]) -> list[str]:
    """Un nombre por línea: con nicks llamativos, en una sola línea no se sabe dónde acaba cada uno."""
    return [f"{VIÑETA} {nombre(n)}" for n in nombres]


def lineas_staff(lideres: list[str], curadores: list[str]) -> list[str]:
    """LÍDERES: y CURADORES:, cada uno con su lista debajo."""
    lineas: list[str] = []
    for titulo, nombres in (("LÍDERES", lideres), ("CURADORES", curadores)):
        if nombres:
            lineas += ([""] if lineas else []) + [f"[CB]{titulo}:", *nombres_en_lista(nombres)]
    return lineas


def staff_actual(lideres: list[str], curadores: list[str]) -> str:
    if not lideres and not curadores:
        return STAFF_DESCONOCIDO
    return bloque(
        seccion("El staff de la comunidad"),
        *lineas_staff(lideres, curadores),
        "",
        "Si tienes un problema o una duda, escríbeles",
    )


STAFF_DESCONOCIDO = "Ahora mismo no puedo ver quién es el staff. Prueba en un rato."
REGLA_FORMATO = bloque(
    seccion("Las normas"),
    f"[C]{VIÑETA} {P}regla añadir texto ── una nueva al final",
    f"[C]{VIÑETA} {P}regla editar 2 texto ── cambia la 2",
    f"[C]{VIÑETA} {P}regla mover 3 1 ── la 3 pasa a ser la primera",
    f"[C]{VIÑETA} {P}regla quitar 2 ── la quita",
    f"[C]{VIÑETA} {P}regla restaurar ── vuelven las de siempre",
    f"[CI]Las ves con {P}reglas. El enlace al blog de normas: {P}config normas",
)
REGLA_ANADIDA = "Hecho, norma añadida. Ya hay {total}."
REGLA_NO_ANADIDA = "No he podido añadirla: como mucho 15 normas de 200 letras cada una."
REGLA_QUITADA = "Hecho, quitada la norma: {texto}"
REGLA_NO_EXISTE = f"No hay norma con ese número. Mira la lista con {P}reglas"
REGLA_EDITADA = "Hecho, la norma {numero} ahora dice: {texto}"
REGLA_NO_EDITADA = f"No he podido cambiarla: mira el número en {P}reglas (y como mucho 200 letras)."
REGLA_MOVIDA = "Hecho, la norma {desde} ahora es la {hasta}."
REGLAS_RESTAURADAS = "Hecho, vuelven a estar las normas de siempre."


def bienvenida(nombre_nuevo: str) -> str:
    """Bienvenida en el chat a quien entra: corta, porque sale cada vez que entra alguien. Las
    normas y el staff, a un comando (la del muro sí los trae enteros)."""
    return bloque(
        encabezado("¡Bienvenido/a, {nombre}!", "soy " + NOMBRE_BOT + ", el gato guardián de por aquí")
        .replace("{nombre}", nombre_nuevo),
        f"[C]{VIÑETA} {P}reglas ── las normas: léelas antes de nada",
        f"[C]{VIÑETA} {P}staff ── a quién pedir ayuda",
        f"[C]{VIÑETA} {P}empezar ── te guío paso a paso, con premio",
        cierre(),
    )


def bienvenida_muro(nombre_nuevo: str, normas: list[str], enlace: str, lideres: list[str],
                    curadores: list[str]) -> str:
    """Bienvenida en el muro de quien entra en la comunidad."""
    staff = lineas_staff(lideres, curadores)
    return bloque(
        encabezado("¡Bienvenido/a, {nombre}!", "a la comunidad").replace("{nombre}", nombre_nuevo),
        centrado("Soy " + NOMBRE_BOT + ", el gato guardián de por aquí"),
        "",
        seccion("Lo más importante"),
        *resumen_normas(normas, enlace),
        *(["", seccion("El staff"), *staff] if staff else []),
        "",
        centrado("Pásate por el chat general y escribe " + P + "empezar: te guío paso a paso"),
        cierre(),
    )


#ranking de la comunidad
TOP_SUBTITULOS = {
    "reputacion": "reputación total en AltAmino",
    "dia": "los más activos de hoy en AltAmino",
    "semana": "los más activos de la semana en AltAmino",
    "check": "días seguidos de check-in en AltAmino",
    "quiz": "los mejores en los quizzes de AltAmino",
    "trivia": "aciertos en la trivia",
    "mensajes": "mensajes que les he visto escribir",
    "gracias": f"gracias recibidas con {P}gracias",
    "esmeraldas": "los que más esmeraldas tienen",
    "coleccion": "los que más mobs distintos han encontrado",
    "jefes": "los que han ayudado a vencer más jefes",
}
#{valor} y {nivel} se rellenan con los datos de cada puesto
TOP_FILA_NATIVA = "{valor} de reputación · nivel {nivel}"
TOP_FILA_ACTIVIDAD = "nivel {nivel}"
TOP_FILA_CHECKIN = "{dias} días seguidos · nivel {nivel}"

#tarjeta del ranking
TITULO_TOP = "Top de la comunidad"
PIE_TOP = "[C]୨ ᴛᴏᴘ ᴅᴇ ʟᴀ ᴄᴏᴍᴜɴɪᴅᴀᴅ ୧\n[CI]{subtitulo}"
TOP_FILA_TRIVIA = "{valor} aciertos"
TOP_FILA_MENSAJES = "{valor} mensajes"
TOP_FILA_COLECCION = "{valor} mobs"
TOP_FILA_JEFES = "{valor} jefes vencidos"
TOP_FILA_GRACIAS = "{valor} gracias"
TOP_FILA_ESMERALDAS = "{valor} esmeraldas"

TOP_AYUDA = bloque(
    seccion("Rankings disponibles"),
    lista([
        (f"{P}top-rep", "reputación total en AltAmino"),
        (f"{P}top-actividad", "los más activos de la semana"),
        (f"{P}top-dia", "los más activos de hoy"),
        (f"{P}top-check", "días seguidos de check-in"),
        (f"{P}top-quiz", "los mejores en los quizzes"),
        (f"{P}top-trivia", "aciertos en la trivia de Bigotes"),
        (f"{P}top-mensajes", "mensajes que he visto"),
        (f"{P}top-gracias", "gracias recibidas de otros miembros"),
        (f"{P}top-esmeraldas", "los más ricos de la comunidad"),
    ]),
)
TOP_VACIO = "Todavía no hay nadie en este ranking. ¡Sé el primero!"
TOP_ERROR = (
    "No he podido consultar el ranking de AltAmino ahora mismo. "
    f"Prueba con {P}top-trivia o {P}top-mensajes."
)


def top(subtitulo: str, filas: list[tuple[str, str]]) -> str:
    lineas = []
    for puesto, (quien, valor) in enumerate(filas, start=1):
        linea = f"{VIÑETA} {puesto}. {quien} — {valor}"
        #los tres primeros en negrita
        lineas.append("[B]" + linea if puesto <= 3 else linea)
    return bloque(
        encabezado("Top de la comunidad", subtitulo),
        "",
        *lineas,
        "",
        cierre(),
    )


#cumpleaños
CUMPLE_FORMATO = bloque(
    seccion("Cómo guardar tu cumpleaños"),
    f"Escribe {P}cumple y el día y el mes",
    f"Por ejemplo: {P}cumple 15/03",
    "Solo guardo el día y el mes, nunca el año",
)
CUMPLE_OK = "¡Apuntado! El {fecha} te felicitaré en este chat. Los gatos nunca olvidan."
CUMPLE_TUYO = f"Tengo apuntado tu cumpleaños el {{fecha}}. Para quitarlo: {P}cumple borrar."
CUMPLE_BORRADO = "Hecho, ya no tengo apuntado tu cumpleaños."
CUMPLE_NO_HAY = f"No tengo apuntado tu cumpleaños. Guárdalo con {P}cumple 15/03."
CUMPLES_VACIO = f"Nadie cumple años esta semana. Guarda el tuyo con {P}cumple 15/03."


def cumples(filas: list[tuple[str, str]]) -> str:
    """!cumples: (nombre, cuándo)."""
    return bloque(
        seccion("Cumpleaños de la semana"),
        lista(filas),
        "",
        f"Guarda el tuyo con {P}cumple 15/03",
    )


def felicitacion(nombre: str) -> str:
    return bloque(
        encabezado("¡Feliz cumpleaños!", "de parte de toda la comunidad"),
        "",
        f"[CB]{mencion(nombre)}",
        "",
        centrado("Que tengas un día lleno de suerte y sin monstruos"),
        centrado("Te traigo un pescado de regalo, no preguntes de dónde"),
        cierre(),
    )


#agradecimientos (!gracias)
GRACIAS_FORMATO = f"¿A quién le das las gracias? Menciónalo: {P}gracias @alguien"
GRACIAS_A_TI_MISMO = "Darte las gracias a ti mismo... muy de gato, pero no cuenta."
GRACIAS_AL_BOT = "¡Miau! Me lo apunto en el corazón, pero los puntos son para los demás."
GRACIAS_REPETIDAS = "Ya le has dado las gracias hoy. Vuelve mañana."
GRACIAS_LIMITE = "Hoy ya has dado las gracias {maximo} veces. Mañana podrás dar más."
GRACIAS_OK = bloque(
    "[CB]୨ ¡{de} le da las gracias a {para}! ୧",
    centrado("Ya tiene {total} {puntos} de agradecimiento"),
)


#llevar a Bigotes a otros chats
UNETE_FORMATO = (f"Pásame el enlace del chat: {P}unete y el enlace. "
                 "Lo sacas en el chat, con Compartir.")
UNETE_NO_ES_CHAT = "Ese enlace no es de un chat, o no lo entiendo. Cópialo con Compartir en el chat."
UNETE_OTRA_COMUNIDAD = "Ese chat es de otra comunidad. Solo voy a chats de esta."
UNETE_NO_PUBLICO = "Solo puedo entrar en chats públicos."
UNETE_YA_ESTOY = "¡Ya estoy en ese chat! Los gatos no pueden estar en dos sitios a la vez... ¿o sí?"
UNETE_LLENO = (f"Ya estoy en {{maximo}} chats, no doy para más. El staff puede sacarme de alguno "
               f"con {P}salir.")
UNETE_ERROR = "No he podido entrar en ese chat ahora mismo. Prueba en un rato."
UNETE_OK = "¡Hecho! Ya estoy en «{titulo}». Allá voy, con los bigotes bien peinados."
SALUDO_UNETE = bloque(
    "[CB]୨ ¡Hola a todos! ୧",
    centrado("Soy " + NOMBRE_BOT + ", el gato guardián de la comunidad"),
    centrado("Me ha traído {nombre}"),
    centrado(f"Escribe {P}ayuda para conocerme"),
)
#al entrar en un chat porque alguien le invitó desde la app (si no se sabe quién, sin esa línea)
SALUDO_INVITADO = bloque(
    "[CB]୨ ¡Hola a todos! ୧",
    centrado("Soy " + NOMBRE_BOT + ", el gato guardián de la comunidad"),
    centrado("Gracias por invitarme, {nombre}"),
    centrado(f"Escribe {P}ayuda para conocerme"),
)
SALUDO_INVITADO_SIN_NOMBRE = bloque(
    "[CB]୨ ¡Hola a todos! ୧",
    centrado("Soy " + NOMBRE_BOT + ", el gato guardián de la comunidad"),
    centrado(f"Escribe {P}ayuda para conocerme"),
)
#cuando le invitan a un grupo privado
SALUDO_GRUPO = bloque(
    "[CB]୨ ¡Hola, pandilla! ୧",
    centrado("{gracias}Soy " + NOMBRE_BOT + ", el gato de la comunidad"),
    centrado(f"Escribid {P}ayuda para ver lo que sé hacer. ᓚᘏᗢ"),
)
GRACIAS_GRUPO = "Gracias por invitarme, {nombre}. "
#cuando alguien abre un chat privado con Bigotes
SALUDO_PRIVADO = bloque(
    "[CB]୨ ¡Hola{nombre}! ୧",
    centrado("Aquí me tienes, solo para ti. ᓚᘏᗢ"),
    centrado(f"Escribe {P}ayuda para ver todo lo que sé hacer"),
)
SALIR_NO ="Solo el staff o el anfitrión del chat pueden pedirme que me vaya."
SALIR_ERROR = "No he podido salir del chat. Prueba otra vez en un rato."
DESPEDIDA_SALIR = "¡Me voy! Si me echáis de menos, ya sabéis dónde encontrarme. ᓚᘏᗢ"


#cuando alguien da monedas al chat (!config gracias-propinas). {nombre} y {monedas}
GRACIAS_PROPINA = [
    "¡{nombre} ha dado {monedas} al chat! Gracias de parte de todos. ᓚᘏᗢ",
    "¡Miau! {nombre} acaba de dar {monedas} al chat. Qué generosidad.",
    "{nombre} ha dado {monedas} al chat. Bigotes lo apunta en su libreta de gente maja.",
]


def gracias_propina(nombre: str, monedas: float | None, frase: str) -> str:
    cuantas = "monedas" if monedas is None else (f"{monedas:g} moneda" if monedas == 1 else f"{monedas:g} monedas")
    return frase.format(nombre=nombre, monedas=cuantas)


#cuando alguien se va de un chat (solo si BOT_DESPEDIDA=si)
DESPEDIDA = "{nombre} se ha ido del chat. ¡Hasta pronto! Bigotes le guarda el sitio. ᓚᘏᗢ"


#!bienvenida y !despedida: los textos del staff
def textos_propios(titulo: str, filas: list[tuple[str, bool, bool]], variables: dict[str, str],
                   ejemplos: list[str]) -> str:
    """Cómo están: filas (dónde, si es el del staff, si está encendido), qué variables valen y
    cómo se cambia."""
    return bloque(
        encabezado(titulo, "el texto lo pones tú o uso el mío"),
        *(f"[C]{'✅' if encendida else '❌'} {donde}: {'el vuestro' if propio else 'el de siempre'}"
          for donde, propio, encendida in filas),
        seccion("Lo que puedes poner"),
        *(f"[C]{VIÑETA} {variable} ── {que}" for variable, que in variables.items()),
        seccion("Cómo"),
        *(f"[C]{ejemplo}" for ejemplo in ejemplos),
    )


EJEMPLOS_BIENVENIDA = [
    f"{P}bienvenida chat ¡Hola, {{usuario}}! Lee las normas: {{normas}}",
    f"{P}bienvenida muro y el texto para el muro",
    f"{P}bienvenida probar (o {P}bienvenida probar muro)",
    f"{P}bienvenida restaurar: vuelve a la de siempre",
    f"Apagarla: {P}config bienvenida-chat no",
]
EJEMPLOS_DESPEDIDA = [
    f"{P}despedida texto ¡Hasta pronto, {{usuario}}!",
    f"{P}despedida probar",
    f"{P}despedida restaurar: vuelve a la de siempre",
    f"Encenderla: {P}config despedida si",
]
TEXTO_OK = "[CB]Hecho ◆ {que}: el vuestro\n[C]Pruébalo con {probar}"
TEXTO_RESTAURADO = "[CB]Hecho ◆ {que}: el de siempre"
#por qué no vale un texto (bienvenidas.fallo_del_texto)
TEXTO_FALLOS = {
    "vacio": "Falta el texto. Por ejemplo: {ejemplo}",
    "largo": "Es demasiado largo: como mucho {maximo} letras.",
    "lineas": "Tiene demasiadas líneas: como mucho {lineas}.",
}
TEXTO_VARIABLE_MALA = "No conozco {variable}. Puedes usar: {validas}"
PRUEBA = "[CI]Así lo vería alguien que entra (contigo de ejemplo):"


#logros
LOGROS_BIGOTES = "Mis logros: espantar 9.999 monstruos y dormir 16 horas al día. Imbatible."


def lista_logros(nombre_de: str, filas: list[tuple[str, str, bool]]) -> str:
    """(nombre, descripción, conseguido) de cada logro."""
    total = sum(1 for _, _, si in filas if si)
    return bloque(
        seccion(f"Logros de {nombre_de}"),
        f"[I]{total} de {len(filas)} desbloqueados",
        *(f"{'◆' if si else '◇'} {n} — {d}" for n, d, si in filas),
    )


def logro_desbloqueado(nombre_de: str, logro: str, descripcion: str) -> str:
    return bloque(
        f"[CB]୨ {versalitas('¡Logro desbloqueado!')} ୧",
        centrado(f"{nombre_de} consigue «{logro}»"),
        f"[CI]{descripcion}",
    )


#publicación nueva de Bigotes a partir del esquema de una presentación
PRESENTACION_AYUDA = bloque(
    seccion("Publicación de presentación"),
    f"{P}presentacion preparar ── lee el blog del tag de presentación y crea una vista previa",
    f"{P}presentacion preparar código ── lo mismo, con otro blog (vale lo último del enlace)",
    f"{P}presentacion ver ── vuelve a mostrarla",
    f"{P}presentacion publicar ── la publica como un blog nuevo en el feed",
    f"{P}presentacion cancelar ── descarta la vista previa",
    "Contesto yo las preguntas del tag. Nada se publica hasta aprobarlo y no se copian respuestas ni imágenes. "
    "El blog lleva mi foto de perfil y dos imágenes blancas, para que en el feed se vea solo mi foto. "
    "Me presento una sola vez por comunidad y preparo pocas vistas previas al día, que gastan mucha IA.",
)
PRESENTACION_FORMATO = (
    f"Usa {P}presentacion preparar (o preparar código), {P}presentacion ver, {P}presentacion publicar o "
    f"{P}presentacion cancelar."
)
PRESENTACION_SIN_TAG = (
    f"No sé qué blog leer. Pon el tag de presentación con {P}config tag-presentacion código "
    f"o pásamelo: {P}presentacion preparar código. El código es lo último del enlace (como NqKtYLXx)."
)
PRESENTACION_IMAGENES_ERROR = (
    "No pude subir las imágenes del blog a AltAmino. No se publicó nada; inténtalo otra vez en un rato."
)
PRESENTACION_SIN_CONEXION = "Ahora mismo no puedo consultar o publicar en la comunidad."
PRESENTACION_BORRADOR_DANADO = (
    f"No pude leer el borrador guardado. Usa {P}presentacion cancelar y vuelve a prepararlo."
)
PRESENTACION_BORRADOR_EXISTE = (
    f"Ya hay una vista previa pendiente. Revísala con {P}presentacion ver, publícala o cancélala antes de crear otra."
)
PRESENTACION_ENLACE_ERROR = "No pude resolver ese enlace. Cópialo desde la publicación de presentación."
PRESENTACION_NO_ES_BLOG = "Ese enlace no parece ser una publicación de blog válida."
PRESENTACION_OTRA_COMUNIDAD = "Ese blog no pertenece a esta comunidad."
PRESENTACION_LECTURA_ERROR = "No pude leer ese blog ahora mismo. No se preparó ni publicó nada."
PRESENTACION_SIN_TEXTO = "Ese blog no tiene texto suficiente para usar como referencia."
PRESENTACION_IA_FORMATO = "La IA no devolvió un borrador válido. No se guardó ni publicó nada; inténtalo otra vez."
PRESENTACION_PREPARADA = (
    "[CB]Vista previa (todavía no publicada)\n"
    "[B]Título: {titulo}\n\n"
    "{contenido}\n\n"
    "[I]Ahora te mando cómo quedarán las imágenes: 1 mi foto y 2 y 3 blancas, para que en el feed "
    "se vea solo mi foto.\n"
    f"Apruébala con {P}presentacion publicar o descártala con {P}presentacion cancelar."
)
PRESENTACION_SIN_BORRADOR = "No hay una vista previa pendiente."
PRESENTACION_CANCELAR_CONFIRMAR = (
    "La publicación quedó en estado incierto. Revisa primero el feed; si confirmas que no apareció, "
    f"usa {P}presentacion cancelar confirmar."
)
PRESENTACION_RESULTADO_INCIERTO = (
    "No pude confirmar si AltAmino creó el blog. Revisa el feed antes de intentarlo otra vez; "
    f"si no aparece, usa {P}presentacion cancelar confirmar."
)
PRESENTACION_PIE_IMAGEN = "[C]Así quedarán las imágenes del blog."
PRESENTACION_CANCELADA = "Vista previa descartada. No se publicó nada."
PRESENTACION_PUBLICADA = "¡Publicado como blog nuevo en el feed de la comunidad! {enlace}"
PRESENTACION_YA_HECHA = "Ya me presenté en esta comunidad, y solo lo hago una vez. {enlace}"
PRESENTACION_LIMITE = (
    "Hoy ya preparé {limite} vistas previas de mi presentación y cada una gasta mucha IA. "
    "Mañana puedo preparar otra."
)
