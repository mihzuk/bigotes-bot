"""Moderación automática: el chat del staff (!modlog), avisos del automod y del anti-raid,
clasificación de imágenes, historial y las listas de palabras y enlaces."""

from bot.dibujo.estilo import VIÑETA, bloque, cierre, encabezado, lista, seccion
from bot.funciones.moderacion.imagenes import ResultadoImagen
from bot.textos.base import P

#el chat del staff
MODLOG_PUESTO = ("Hecho: los avisos del automod y del anti-raid llegarán a este chat. "
                 "Mejor que sea un chat solo del staff.")
MODLOG_QUITADO = "Hecho: ya no mando los avisos de moderación a ningún chat."
MODLOG_ACTUAL = f"Los avisos de moderación llegan a «{{titulo}}». {P}modlog aquí lo cambia a este chat; {P}modlog no lo quita."
MODLOG_NINGUNO = f"Aún no hay chat para los avisos de moderación. Escribe {P}modlog aquí en el chat del staff."

#!botlog: el registro de mensajes borrados (va al mismo chat que !modlog)
BOTLOG_USO = (f"Así: {P}botlog aquí lo enciende y manda aquí los avisos, {P}botlog horas 12 cambia cuánto "
              f"guardo (de 1 a 24), {P}botlog apagar lo apaga y borra lo guardado, y {P}botlog solo te dice cómo está.")
BOTLOG_PUESTO = (
    "Listo: este chat es mi registro de moderación. Guardo {horas} horas lo que se escribe en los chats de "
    "grupo y públicos donde estoy, y aquí te aviso de cada mensaje borrado (y del automod y el anti-raid). "
    "Pasadas esas horas lo borro todo, también mis avisos de aquí. Lo privado no lo guardo. Mejor que "
    "este chat sea solo del staff."
)
BOTLOG_APAGADO = ("Apagué el registro y borré todo lo que tenía guardado. Los avisos del automod siguen "
                  f"llegando a este chat; {P}modlog no los quita.")
BOTLOG_HORAS = "Hecho: ahora guardo {horas} horas lo que se escribe."
BOTLOG_HORAS_FORMATO = f"Dime cuántas horas, de 1 a 24: {P}botlog horas 12"


def botlog_estado(encendido: bool, chat: str | None, horas: int, mensajes: int, borrados: int) -> str:
    if not encendido:
        return bloque(encabezado("Registro de moderación", "apagado"),
                      f"No guardo nada. {P}botlog aquí lo enciende en este chat.")
    return bloque(
        encabezado("Registro de moderación", "encendido"),
        lista([("Avisos en", f"«{chat}»" if chat else f"ningún chat ({P}botlog aquí)"),
               ("Guardo", f"{horas} horas"),
               ("Ahora tengo", f"{mensajes} mensajes y {borrados} borrados")]),
        "",
        f"{P}botlog horas 12 cambia el tiempo; {P}botlog apagar lo apaga y lo borra todo.",
    )


def aviso_borrados(filas: list[tuple[str, str, str, bool, str]], quedan: int = 0) -> str:
    """filas: (hora, autor, chat, por_moderacion, texto). quedan: los que irán en el siguiente aviso."""
    lineas = [encabezado("Mensajes borrados", "lo que se borró en los chats")]
    for hora, autor, chat, por_moderacion, texto in filas:
        marca = " · quitado por moderación" if por_moderacion else ""
        lineas += ["", f"[C]{VIÑETA} {hora} {autor} en «{chat}»{marca}", f"[CI]«{texto}»"]
    if quedan:
        lineas += ["", f"[C]y {quedan} más en el siguiente aviso"]
    lineas += ["", cierre()]
    return bloque(*lineas)

#automod
NOMBRES_FILTRO = {
    "palabras": "palabra prohibida",
    "enlaces": "enlace no permitido",
    "flood": "flood",
    "menciones": "menciones masivas",
    "mayusculas": "todo en mayúsculas",
}
#lo que se le recuerda a quien escribió (si está encendido automod-recordar)
RECORDATORIOS = {
    "palabras": "{nombre}, cuida el vocabulario, por favor. ᓚᘏᗢ",
    "enlaces": "{nombre}, ese enlace no está permitido aquí. Si es importante, pregúntale al staff.",
    "flood": "{nombre}, más despacio, que no me da tiempo a leerte. ¡Sin spam, por favor!",
    "menciones": "{nombre}, no menciones a tanta gente a la vez, por favor.",
    "mayusculas": "{nombre}, no hace falta gritar: sin tantas mayúsculas, por favor. ᓚᘏᗢ",
}


#lo que ha hecho Bigotes con el mensaje (si es curador y está encendido)
BORRADO = "mensaje borrado"
EXPULSADO = "cuenta nueva sacada del chat"
NO_PUDE_BORRAR = "no pude borrarlo (¿sigo siendo curador?)"
NO_PUDE_EXPULSAR = "no pude sacarle del chat"
MOTIVO_BORRADO = "Automod de Bigotes: {motivo}"


def aviso_automod(nombre: str, chat: str, faltas: list[tuple[str, str]], texto: str | None,
                  acciones: list[str] | None = None) -> str:
    """faltas: (filtro, detalle). acciones: lo que ha hecho Bigotes (borrar, sacar del chat)."""
    return bloque(
        "[B]◆ ᴀᴜᴛᴏᴍᴏᴅ",
        f"{VIÑETA} Quién: {nombre}",
        f"{VIÑETA} En: {chat}",
        *[f"{VIÑETA} {NOMBRES_FILTRO.get(f, f).capitalize()}{f': {d}' if d else ''}" for f, d in faltas],
        *([f"[I]Mensaje: «{_corto(texto)}»"] if texto else []),
        *([f"[B]Hecho: {', '.join(acciones)}"] if acciones else []),
    )


def aviso_raid(cuantos: int, minutos: int, silenciados: int = 0, minutos_silencio: int = 0) -> str:
    return bloque(
        "[B]◆ ᴀɴᴛɪ-ʀᴀɪᴅ",
        f"{VIÑETA} Han entrado {cuantos} personas nuevas en {minutos} minutos.",
        *([f"{VIÑETA} He puesto {silenciados} chats públicos en solo lectura {minutos_silencio} minutos."]
          if silenciados else []),
        "[I]Puede ser normal (un evento, un anuncio), pero conviene echar un ojo a los chats.",
    )


def aviso_raid_imagenes(cuantos: int, autores: int, autores_ids: list[str], segundos: int, chat: str,
                        borrados: int, silenciado: bool, minutos_silencio: int) -> str:
    cuentas = ", ".join(autores_ids[:10])
    if len(autores_ids) > 10:
        cuentas += f" y {len(autores_ids) - 10} más"
    return bloque(
        "[B]◆ ᴀɴᴛɪ-ʀᴀɪᴅ ᴅᴇ ɪᴍᴀ́ɢᴇɴᴇꜱ",
        f"{VIÑETA} Ráfaga: {cuantos} imágenes de {autores} cuentas en {segundos} segundos.",
        f"{VIÑETA} Chat: «{chat}»",
        f"{VIÑETA} UID: {cuentas}",
        *([f"{VIÑETA} Borré {borrados} imágenes."] if borrados else []),
        *([f"{VIÑETA} Puse el chat en solo lectura {minutos_silencio} minutos."]
          if silenciado else []),
        "[I]Revisa el chat y el registro de moderación.",
    )


def aviso_imagen_clasificada(nombre: str, chat: str, mensaje_id: str | None,
                             resultado: ResultadoImagen, accion: str = "solo aviso") -> str:
    return bloque(
        "[B]◆ ᴀᴠɪꜱᴏ ᴅᴇ ɪᴍᴀ́ɢᴇɴ",
        f"{VIÑETA} Quién: {nombre}",
        f"{VIÑETA} Chat: «{chat}»",
        f"{VIÑETA} Posible contenido: {resultado.etiqueta} ({resultado.confianza:.0%})",
        *([f"{VIÑETA} Mensaje: {mensaje_id}"] if mensaje_id else []),
        f"{VIÑETA} Acción automática: {accion}.",
        "[I]Este aviso no es fiable al 100%: el filtro puede omitir imágenes o marcar imágenes seguras. "
        "Revisa antes de sancionar.",
    )


#publicaciones (automod-publicaciones)
NOMBRES_PUBLICACION = {"blog": "blog", "encuesta": "encuesta", "quiz": "quiz", "wiki": "wiki",
                       "chat": "chat público"}
OCULTA = "{tipo} oculto"
NO_PUDE_OCULTAR = "no pude ocultarlo (¿sigo siendo curador?)"
SIN_VERIFICAR = "sin acción automática: no pude verificar el rol del autor"
SOLO_AVISO = "solo aviso"
MOTIVO_OCULTAR = "Automod de Bigotes: {motivo}"
OLEADA = "oleada de publicaciones"


def aviso_publicacion(tipo: str, nombre: str, titulo: str, motivos: list[str], hecho: str) -> str:
    return bloque(
        "[B]◆ ᴘᴜʙʟɪᴄᴀᴄɪᴏ́ɴ ʀᴇᴠɪꜱᴀᴅᴀ",
        f"{VIÑETA} Qué: {NOMBRES_PUBLICACION.get(tipo, tipo)} «{_corto(titulo) or 'sin título'}»",
        f"{VIÑETA} Quién: {nombre}",
        *[f"{VIÑETA} {motivo}" for motivo in motivos],
        f"[B]Hecho: {hecho}",
        "[I]Se puede volver a mostrar desde la app. Revisa antes de sancionar a mano.",
    )


def aviso_oleada_publicaciones(raid: bool, cuantas: int, autores: list[str], ocultas: int) -> str:
    cuentas = ", ".join(autores[:10])
    if len(autores) > 10:
        cuentas += f" y {len(autores) - 10} más"
    return bloque(
        "[B]◆ ʀᴀɪᴅ ᴅᴇ ᴘᴜʙʟɪᴄᴀᴄɪᴏɴᴇꜱ" if raid else "[B]◆ ꜰʟᴏᴏᴅ ᴅᴇ ᴘᴜʙʟɪᴄᴀᴄɪᴏɴᴇꜱ",
        f"{VIÑETA} {cuantas} publicaciones en 10 minutos"
        + (f" de {len(autores)} cuentas nuevas." if raid else " de la misma cuenta."),
        f"{VIÑETA} UID: {cuentas}",
        *([f"{VIÑETA} Oculté {ocultas} publicaciones."] if ocultas else []),
        "[I]Revisa el registro de moderación.",
    )


#en el chat que se pone en solo lectura por un raid, y al abrirlo otra vez
SILENCIO_RAID = bloque(
    "[CB]୨ ᴄʜᴀᴛ ᴇɴ ᴘᴀᴜꜱᴀ ୧",
    "[C]Está entrando mucha gente nueva de golpe: cierro el chat",
    "[C]unos minutos por seguridad. ¡Ahora vuelvo! ᓚᘏᗢ",
)
SILENCIO_RAID_IMAGENES = bloque(
    "[CB]୨ ᴄʜᴀᴛ ᴇɴ ᴘᴀᴜꜱᴀ ୧",
    "[C]Hay una ráfaga de imágenes; pauso el chat unos minutos",
    "[C]mientras el staff lo revisa. ¡Ahora vuelvo! ᓚᘏᗢ",
)
FIN_SILENCIO = "[C]◆ ¡Chat abierto otra vez! Gracias por la paciencia. ᓚᘏᗢ"


#historial
NOMBRES_TIPO = {"automod": "Avisos del automod", "raid": "Anti-raid", "imagen": "Clasificaciones de imágenes",
                "publicacion": "Publicaciones revisadas"}
HISTORIAL_FORMATO = f"Así: {P}historial @alguien (o su nick)."
HISTORIAL_VACIO = "{nombre} no tiene nada apuntado. ¡Expediente limpio! ᓚᘏᗢ"


def historial(nombre: str, cuentas: dict[str, int], filas: list[tuple[str, str, str]]) -> str:
    """filas: (fecha, tipo, detalle), de lo más nuevo a lo más antiguo."""
    return bloque(
        f"{seccion('Historial de')} {nombre}",
        *[f"{VIÑETA} {NOMBRES_TIPO.get(t, t.capitalize())}: {n}" for t, n in sorted(cuentas.items())],
        "",
        seccion("Lo último"),
        *[f"{VIÑETA} {fecha} · {NOMBRES_TIPO.get(tipo, tipo)}: {detalle}" for fecha, tipo, detalle in filas],
    )


#palabras prohibidas
FILTRO_FORMATO = (f"Así: {P}filtro añadir palabra, {P}filtro quitar palabra o {P}filtro (la lista). Vale una "
                  "frase entera. Mejor úsalo en el chat del staff, que la lista se ve.")
FILTRO_ANADIDA = f"Hecho: «{{palabra}}» queda prohibida. Ojo: el automod tiene que estar encendido ({P}config automod si)."
FILTRO_YA = "«{palabra}» ya estaba en la lista."
FILTRO_QUITADA = "Hecho: «{palabra}» ya no está prohibida."
FILTRO_NO_ESTA = "«{palabra}» no estaba en la lista."
FILTRO_VACIO = f"No hay palabras prohibidas. Añade alguna con {P}filtro añadir palabra."


def lista_filtro(palabras: list[str]) -> str:
    return bloque(seccion("Palabras prohibidas"), ", ".join(palabras))


#enlaces permitidos
ENLACES_FORMATO = (f"Así: {P}enlaces permitir youtube.com, {P}enlaces quitar youtube.com o {P}enlaces (la "
                   "lista).")
ENLACES_NO_ES_SITIO = "Eso no parece un sitio. Escríbelo así: youtube.com"
ENLACES_PERMITIDO = "Hecho: ya se puede enlazar a {sitio} (y a sus subdominios)."
ENLACES_YA = "{sitio} ya estaba permitido."
ENLACES_QUITADO = "Hecho: {sitio} ya no está permitido."
ENLACES_NO_ESTA = "{sitio} no estaba en la lista (los de siempre no se pueden quitar)."


def lista_enlaces(siempre: list[str], permitidos: list[str]) -> str:
    return bloque(
        seccion("Enlaces permitidos"),
        f"{VIÑETA} Siempre: {', '.join(siempre)}",
        f"{VIÑETA} Añadidos: {', '.join(permitidos) if permitidos else 'ninguno'}",
        f"[I]El resto avisa al staff si están encendidos {P}config automod y automod-enlaces.",
    )


def _corto(texto: str, largo: int = 200) -> str:
    texto = " ".join((texto or "").split())
    return texto if len(texto) <= largo else texto[:largo].rstrip() + "…"
