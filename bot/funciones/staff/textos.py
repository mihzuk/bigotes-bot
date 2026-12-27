"""Herramientas del staff: estado, borrados, novedades, mantenimiento y !config."""

from bot.dibujo.estilo import (
    CIERRE_MENU,
    GATO,
    VIÑETA,
    bloque,
    centrado,
    cierre,
    encabezado,
    fila_menu,
    lista,
    seccion,
)
from bot.funciones.cuenta import checkin
from bot.textos.base import P

ESTADO = bloque(
    encabezado("Informe del gato guardián"),
    "",
    lista([
        ("Versión", "{version}"),
        ("Despierto desde hace", "{tiempo}"),
        ("Comandos respondidos", "{comandos}"),
        ("Miembros que conozco", "{usuarios}"),
    ], etiquetas_versalitas=True),
)


#mensajes borrados (solo para el staff)
BORRADOS_VACIO = "No he visto borrar ningún mensaje en este chat en la última hora."
BORRADOS_VACIO_BOTLOG = "No se ha borrado ningún mensaje en este chat en las últimas {horas} horas."
#se añade al autor cuando el mensaje lo quitó el staff o AltAmino, no su autor
MARCA_MODERACION = " (quitado por moderación)"


def borrados(cantidad: int, filas: list[tuple[str, str]]) -> str:
    return bloque(
        encabezado("Mensajes borrados", f"los últimos {cantidad} de este chat"),
        "",
        lista(filas),
    )


NOVEDADES_FORMATO = (f"Con {P}novedades aquí aviso en este chat cuando sale una versión nueva "
                     f"de Minecraft. {P}novedades no lo quita.")
NOVEDADES_OK = "Hecho: avisaré aquí cuando salga una versión o snapshot nueva de Minecraft."
NOVEDADES_QUITADAS = "Hecho: ya no aviso de las versiones nuevas."
NOVEDADES_AQUI = f"Ya aviso aquí de las versiones nuevas. Para quitarlo: {P}novedades no"

NOVEDADES_BIGOTES_FORMATO = (f"Con {P}novedades-bigotes aquí elijo este chat para los avisos de versiones de Bigotes; "
                             f"{P}novedades-bigotes no los quita. Actívalos con "
                             f"{P}config novedades-bigotes si.")
NOVEDADES_BIGOTES_OK = (f"Hecho: avisaré aquí de las novedades de Bigotes. Actívalo con "
                        f"{P}config novedades-bigotes si.")
NOVEDADES_BIGOTES_QUITADAS = "Hecho: ya no aviso aquí de las novedades de Bigotes."
NOVEDADES_BIGOTES_AQUI = (f"Este chat está elegido para las novedades de Bigotes. Actívalas con "
                          f"{P}config novedades-bigotes si. Para quitarlo: {P}novedades-bigotes no")
NOVEDADES_BIGOTES_MAX_CAMBIOS = 5


def novedades_bigotes(version: str, lineas: list[str]) -> str:
    cambios = [f"[C]◆ {linea}" for linea in lineas[:NOVEDADES_BIGOTES_MAX_CAMBIOS]]
    restantes = len(lineas) - len(cambios)
    if restantes:
        cambios.append(f"[C]Quedan {restantes} novedades y arreglos más.")
    return bloque(
        encabezado("Novedades de Bigotes", f"versión {version}"),
        *cambios,
        cierre(),
    )


def version_nueva(tipo: str, version: str) -> str:
    if tipo == "estable":
        titulo, detalle = "¡Nueva versión de Minecraft!", "ya se puede jugar"
    else:
        titulo, detalle = "Nueva snapshot de Minecraft", "versión de prueba, para curiosos"
    return bloque(
        encabezado(titulo, detalle),
        "",
        f"[CB]{version}",
        cierre(),
    )


#mantenimiento
SOLO_DUENO = "Ese comando apaga el bot entero: solo lo puede usar quien lo administra."
MOTIVO_POR_DEFECTO = "unos ajustes"
MANTENIMIENTO_ERROR = "No he podido prepararlo todo para el mantenimiento. Sigo encendido."
MANTENIMIENTO_OK = "Avisado en {chats} chats. Me apago en unos segundos."
#va delante de la biografía mientras dura
BIOGRAFIA_MANTENIMIENTO = bloque(
    "[CB]୨ ᴇɴ ᴍᴀɴᴛᴇɴɪᴍɪᴇɴᴛᴏ ୧",
    "[CI]{motivo}. Vuelvo pronto ᓚᘏᗢ",
    "[C]· · · ▰▰▰▰ · · ·",
    "",
    "",
)
VUELTA_MANTENIMIENTO = bloque(
    "[CB]୨ ¡He vuelto! ୧",
    centrado("Ya terminó el mantenimiento. Escribe " + P + "ayuda para ver lo que sé hacer"),
)


def mantenimiento(motivo: str) -> str:
    return bloque(
        "[CB]୨ ᴍᴀɴᴛᴇɴɪᴍɪᴇɴᴛᴏ ୧",
        centrado(f"Me voy a echar una siesta de mantenimiento: {motivo}"),
        centrado("Volveré pronto. Mientras tanto, no respondo a los comandos"),
    )


#!config
CONFIG_ERROR = "Ahora mismo no puedo cambiar los ajustes."
CONFIG_NO_EXISTE = f"No conozco el ajuste «{{clave}}». Mira la lista con {P}config"
CONFIG_VALOR_MALO = "Ese valor no sirve para {clave}: tiene que ser {tipo}."
CONFIG_TIPOS = {
    "si-no": "si o no",
    "numero": "un número de 0 a 600",
    "enlace": "un enlace que empiece por https://",
    "publicacion": "un enlace https:// o solo su código, lo último del enlace (como NqKtYLXx)",
    "zona": "una zona horaria como America/Bogota o Europe/Madrid",
    "texto": "un nombre sin espacios (letras, números, puntos o guiones)",
}


#cómo se ve cada valor: los si/no con ✅ y ❌, para verlos de un vistazo
SIN_PONER = "(sin poner)"


def valor_visible(valor: str | None, si_no: bool) -> str:
    if si_no:
        return "✅ sí" if valor == "si" else "❌ no"
    return valor or SIN_PONER


def config_indice(grupos: list[tuple[str, str, int, int]]) -> str:
    """!config: el menú de apartados, para que quepa en una pantalla. grupos: (clave del
    apartado, título, cuántos ajustes tiene, cuántos de sí/no están encendidos)."""
    return bloque(
        encabezado("Ajustes de Bigotes", "cada comunidad tiene los suyos"),
        *(fila_menu(f"{P}config {clave}", f"{titulo}: {total} ajustes, {encendidos} encendidos")
          for clave, titulo, total, encendidos in grupos),
        "",
        f"[CI]Uno solo: {P}config tema",
        f"[CI]Cambiarlo: {P}config despedida si",
        f"[CI]Buscar: {P}config buscar bienvenida",
        f"[CI]Quién cambió qué: {P}config historial",
        CIERRE_MENU,
    )


def config_lista(grupos: list[tuple[str, list[tuple[str, str | None, bool, str]]]],
                 restaurar: str | None = None) -> str:
    """!config moderacion: los ajustes de un apartado, uno por línea con lo que hacen en pocas
    palabras (la explicación entera, con !config y su nombre). grupos: (apartado, [(clave,
    valor, si es si/no, frase corta)]). restaurar: el apartado, para enseñar cómo restaurarlo."""
    lineas = [encabezado("Ajustes de Bigotes")]
    for titulo, filas in grupos:
        lineas.append(seccion(titulo))
        for clave, valor, si_no, corta in filas:
            if si_no:
                lineas.append(f"[C]{'✅' if valor == 'si' else '❌'} {clave} · {corta}")
            else:
                lineas.append(f"[C]{VIÑETA} {clave}: {valor or SIN_PONER} · {corta}")
        if titulo == "Moderación":
            lineas.append(
                f"[I]Guardia: pon {P}modlog aquí en un chat privado del staff; empieza con "
                f"{P}config anti-raid-imagenes-accion avisar. La alarma de ráfaga empieza en 6 imágenes, "
                "2 cuentas y 30 s; cuenta volumen, no contenido. El ban exige dos imágenes distintas del "
                "mismo autor ≥99,9% en 15 min; esa ventana no retrasa la alarma ni los borrados. El modelo puede equivocarse."
            )
    lineas += [f"[CI]Para qué sirve uno: {P}config despedida",
               f"[CI]Cambiarlo: {P}config despedida si"]
    if restaurar:
        lineas.append(f"[CI]Todo como venía: {P}config restaurar {restaurar}")
    return bloque(*lineas)


CONFIG_BUSCAR_USO = f"Así: {P}config buscar y una palabra (por ejemplo {P}config buscar bienvenida)."
CONFIG_BUSCAR_NADA = f"Ningún ajuste habla de «{{texto}}». Mira los apartados con {P}config"
CONFIG_RESTAURAR_USO = f"Así: {P}config restaurar y un apartado ({{apartados}})."
CONFIG_RESTAURAR_NADA = "En {apartado} ya estaba todo como venía. No he cambiado nada."
CONFIG_HISTORIAL_VACIO = f"Aún nadie ha cambiado ningún ajuste con {P}config en esta comunidad."


def config_buscar(texto: str, filas: list[tuple[str, str | None, bool, str]]) -> str:
    """!config buscar: los ajustes que hablan de esa palabra."""
    return config_lista([(f"Ajustes con «{texto}»", filas)])


def config_restaurado(apartado: str, claves: list[str], sin_tocar: list[str]) -> str:
    """!config restaurar: lo que volvió a como venía."""
    partes = [encabezado("Ajustes restaurados", apartado),
              *(f"{VIÑETA} {clave}" for clave in claves)]
    if sin_tocar:
        partes += ["", f"[CI]No toco {', '.join(sin_tocar)}: cámbialo a mano si quieres"]
    partes.append(cierre("¡como recién llegado!"))
    return bloque(*partes)


def config_historial(cambios: list[tuple[str, str, str, str, str]]) -> str:
    """!config historial: los últimos cambios. cambios: (fecha, quién, ajuste, antes, después)."""
    filas = []
    for fecha, quien, clave, antes, despues in cambios:
        filas += [f"{VIÑETA} {fecha} · {quien}", f"[I]{clave}: de {antes} a {despues}"]
    return bloque(
        encabezado("Historial de ajustes", "los últimos cambios"),
        *filas,
        cierre("todo apuntado"),
    )


def config_uno(clave: str, valor: str | None, descripcion: str, si_no: bool,
               opciones: tuple[str, ...] = ()) -> str:
    """!config despedida: cómo está y para qué sirve."""
    if si_no:
        ejemplo = f"{P}config {clave} {'no' if valor == 'si' else 'si'}"
    elif opciones:
        ejemplo = f"{P}config {clave} {opciones[0]}"
    else:
        ejemplo = f"{P}config {clave} y el valor"
    detalle_opciones = f"[CI]Opciones: {', '.join(opciones)}" if opciones else None
    return bloque(
        f"[CB]{clave}: {valor_visible(valor, si_no)}",
        f"[CI]{descripcion}",
        *([detalle_opciones] if detalle_opciones else []),
        f"[C]Para cambiarlo: {ejemplo}",
    )


def config_ok(clave: str, valor: str | None, si_no: bool) -> str:
    return f"[CB]Hecho ◆ {clave}: {valor_visible(valor, si_no)}"


def _cambio(porcentaje: int | None) -> str:
    if porcentaje is None:
        return ""
    return f" ({'+' if porcentaje >= 0 else ''}{porcentaje} % que la semana pasada)"


def estadisticas(mensajes: str, cambio_mensajes: int | None, personas: str, cambio_personas: int | None,
                 nuevos: str, hora_punta: int | None, activos: list[tuple[str, str]], esmeraldas: str,
                 jefes_vencidos: int, jefes_escapados: int, mobs: str, clanes: int) -> str:
    return bloque(
        encabezado("Estadísticas", "de esta semana"),
        seccion("Actividad"),
        f"{VIÑETA} Mensajes: {mensajes}{_cambio(cambio_mensajes)}",
        f"{VIÑETA} Personas que han escrito: {personas}{_cambio(cambio_personas)}",
        f"{VIÑETA} Miembros nuevos: {nuevos}",
        *([f"{VIÑETA} Hora con más gente: de {hora_punta}:00 a {(hora_punta + 1) % 24}:00"]
          if hora_punta is not None else []),
        *([f"{VIÑETA} Los más activos: " + ", ".join(f"{n} ({m})" for n, m in activos)] if activos else []),
        "",
        seccion("Juegos y economía"),
        f"{VIÑETA} Esmeraldas en la comunidad: {esmeraldas}",
        f"{VIÑETA} Jefes esta semana: {jefes_vencidos} vencidos, {jefes_escapados} escapados",
        f"{VIÑETA} Mobs en las colecciones: {mobs}",
        f"{VIÑETA} Clanes: {clanes}",
    )


MONEDAS_ERROR = "Ahora mismo no puedo mirar mi monedero. Prueba en un rato."


def monedas_bigotes(total: str | None, loteria: float | None, estado_loteria: str | None) -> str:
    """!monedas: el saldo de Bigotes y lo que le tocó hoy en la lotería del check-in."""
    if estado_loteria == checkin.CHECKIN_PENDIENTE:
        hoy = "El check-in de hoy aún no tiene respuesta. Revisa los registros de Bigotes."
    elif estado_loteria == checkin.CHECKIN_FALLIDO:
        hoy = "No pude jugar la lotería: el check-in falló. Revisa los registros de Bigotes."
    elif estado_loteria == checkin.LOTERIA_PENDIENTE:
        hoy = "Intenté jugar la lotería, pero aún no tengo confirmación. Revisa los registros de Bigotes."
    elif estado_loteria == checkin.LOTERIA_FALLIDA:
        hoy = "Intenté jugar la lotería, pero AltAmino dio un error. Revisa los registros de Bigotes."
    elif estado_loteria == checkin.LOTERIA_JUGADA or (estado_loteria is None and loteria is not None):
        if loteria is None:
            hoy = "Hoy sí jugué la lotería, pero AltAmino no informó el premio."
        elif loteria:
            hoy = f"Hoy la lotería del check-in me dio {loteria:g} monedas."
        else:
            hoy = "Hoy la lotería del check-in no me dio nada. ¡Mañana más!"
    elif estado_loteria is None:
        hoy = "Hoy aún no hay registro de que haya jugado la lotería del check-in."
    else:
        hoy = "No reconozco el estado de la lotería de hoy. Revisa los registros de Bigotes."
    saldo = f"{VIÑETA} Monedas: {total}" if total is not None else f"{VIÑETA} {MONEDAS_ERROR}"
    return bloque(
        seccion("Monedero de Bigotes"),
        saldo,
        f"{VIÑETA} {hoy}",
        "[I]Juego la lotería una vez al día, después del check-in, como cualquier miembro.",
    )


#!check-in: el check-in y la lotería de hoy, a mano
CHECKIN_SIN_CONEXION = "Ahora mismo no llego a AltAmino. Prueba en un rato, y si no, lo hago yo solo mañana."


def checkin_manual(hecho: checkin.Hecho) -> str:
    """!check-in: cómo fueron el check-in y la lotería de hoy en esta comunidad."""
    if hecho.ya:
        premio = (f" y la lotería me dio {hecho.monedas:g} monedas" if hecho.monedas
                  else " y la lotería ya está jugada")
        return f"Hoy ya hice el check-in{premio}. Vuelvo a intentarlo mañana, como cualquier miembro."
    if hecho.estado == checkin.CHECKIN_FALLIDO:
        return (f"AltAmino no me dejó hacer el check-in: {hecho.error}. "
                f"Si ya lo hice hoy desde otro sitio, no pasa nada; si no, prueba {P}check-in en un rato.")
    racha = ""
    if hecho.dias:
        racha = f" ({hecho.dias} {'día seguido' if hecho.dias == 1 else 'días seguidos'})"
    if hecho.estado == checkin.LOTERIA_FALLIDA:
        return (f"El check-in está hecho{racha}, pero la lotería falló: {hecho.error}. "
                f"Con {P}check-in otra vez la reintento.")
    if hecho.monedas:
        loteria = f"la lotería me dio {hecho.monedas:g} monedas. ¡Miau!"
    elif hecho.monedas is None:
        loteria = "jugué la lotería, pero AltAmino no dijo el premio."
    else:
        loteria = "la lotería no me dio nada esta vez. ¡Mañana más!"
    return bloque(
        seccion("Check-in de hoy"),
        f"{VIÑETA} Check-in hecho{racha}.",
        f"{VIÑETA} Y {loteria}",
    )


#!aspecto: el color del nombre, el efecto y la nota del perfil de Bigotes
ASPECTO_SIN_CONEXION = "Ahora mismo no llego a AltAmino para mirarme al espejo. Prueba en un rato."
ASPECTO_FORMATO = (f"Así: {P}aspecto (cómo voy), {P}aspecto color #FF8A3D (o dos para un degradado), "
                   f"{P}aspecto efecto confetti, {P}aspecto nota 4h ¡De guardia! "
                   f"(sin horas se queda; «quitar» en cualquiera lo quita).")
ASPECTO_COLOR_MAL = f"Los colores van así: #FF8A3D, uno o dos. Por ejemplo: {P}aspecto color #FF8A3D #3DA5FF"


def aspecto_efecto_no_existe(efectos: list[str]) -> str:
    return "Ese efecto no lo tengo. Puedo ponerme: " + (", ".join(efectos) if efectos else "ninguno ahora mismo") + "."


def aspecto_error(error: str) -> str:
    return f"AltAmino no me dejó cambiarlo: {error}. Sin AltAmino+ solo valen los colores de la app."


def aspecto_hecho(que: str) -> str:
    return f"Listo, {que}. ¿A que estoy guapo? {GATO}"


def aspecto(colores: list[str], efecto: str | None, efectos: list[str], nota: str | None) -> str:
    """!aspecto: cómo va Bigotes en esta comunidad."""
    return bloque(
        seccion("Mi aspecto"),
        f"{VIÑETA} Color del nombre: {' → '.join(colores) if colores else 'el normal'}",
        f"{VIÑETA} Efecto del perfil: {efecto or 'ninguno'}",
        f"{VIÑETA} Nota del perfil: {nota or 'ninguna'}",
        f"{VIÑETA} Efectos que puedo ponerme: {', '.join(efectos) if efectos else 'ninguno'}",
        f"[I]{ASPECTO_FORMATO}",
    )


#!anuncio y !fondo-chat: el anuncio y el fondo del chat, a través de Bigotes
ANUNCIO_FORMATO = f"Así: {P}anuncio y el texto (lo fijo arriba del chat), o {P}anuncio quitar."
ANUNCIO_PUESTO = "Anuncio puesto y fijado arriba del chat. Que nadie diga que no se enteró."
ANUNCIO_QUITADO = "Anuncio quitado. El chat vuelve a estar despejado."
FONDO_CHAT_FORMATO = f"Responde a una imagen del chat con {P}fondo-chat y la pongo de fondo para todos."
FONDO_CHAT_PUESTO = "¡Fondo nuevo! Queda precioso. ᓚᘏᗢ"
CHAT_SIN_PERMISO = ("No puedo: para cambiar eso tengo que ser anfitrión o coanfitrión de este chat. "
                    "Hazme coanfitrión y lo intento otra vez.")
CHAT_ERROR = "AltAmino no me deja cambiarlo ahora mismo. Prueba en un rato."


#!chats: dónde está Bigotes, sacarle de un chat y de los parados
CHATS_ERROR = "Ahora mismo no puedo mirar mis chats. Prueba en un rato."
CHATS_FORMATO = (f"Así: {P}chats (la lista; {P}chats 2 es la página 2), {P}chats salir 3 o "
                 f"{P}chats limpiar 30 (los días sin mensajes; como mínimo 7).")
CHATS_SALIR_FORMATO = (f"Dime el número de la lista de {P}chats: {P}chats salir 3 (o varios: {P}chats salir 3 5). "
                       f"Para salir de todos los privados: {P}chats salir privados.")
CHATS_SIN_LISTA = f"Primero mira la lista con {P}chats, y luego {P}chats salir y el número."
CHATS_NO_HAY_NUMERO = f"Ese número no está en la lista. Mírala otra vez con {P}chats."


def _dias(d: float | None) -> str:
    if d is None:
        return ""
    n = int(d)
    return " · hoy" if n == 0 else " · 1 día parado" if n == 1 else f" · {n} días parado"


def lista_chats(publicos: int, maximo: int, grupos: int, de_dos: int,
                filas: list[tuple[int, str, bool, float | None, bool]], pagina: int, paginas: int) -> str:
    """!chats: la lista numerada. filas: (número, nombre, si es público, días parado, si es este chat)."""
    lineas = []
    seccion_actual = None
    for numero, titulo, publico, dias, este in filas:
        if publico != seccion_actual:
            seccion_actual = publico
            lineas += ["", seccion("Públicos" if publico else "Grupos privados")]
        lineas.append(f"{numero}. {titulo}{_dias(dias)}{' (este)' if este else ''}")
    return bloque(
        seccion("Mis chats"),
        f"{VIÑETA} Públicos: {publicos} de {maximo}",
        f"{VIÑETA} Grupos privados: {grupos} · privados de dos: {de_dos} (no tienen límite)",
        *lineas,
        *([f"[I]Página {pagina} de {paginas}: {P}chats {pagina + 1} para ver más."] if pagina < paginas else []),
        "",
        f"[I]{P}chats salir 3 me saca de ese chat (me despido antes). {P}chats limpiar 30 me saca de los "
        "públicos sin mensajes desde hace 30 días.",
    )


def privados_dejados(hechos: int, quedan: int) -> str:
    """!chats salir privados: de cuántos salió y en cuántos sigue (partidas en marcha, el chat
    donde se escribió o los que fallaron)."""
    if not hechos and not quedan:
        return "No estoy en ningún chat privado. ᓚᘏᗢ"
    texto = f"Hecho: me he ido de {hechos} {'chat privado' if hechos == 1 else 'chats privados'}."
    if quedan:
        texto += (f" Sigo en {quedan}: los de partidas en marcha (dominó, ocho loco) y, si lo escribiste "
                  "en un privado, ese.")
    return texto


def chats_dejados(titulos: list[str]) -> str:
    if len(titulos) == 1:
        return f"Hecho: ya no estoy en «{titulos[0]}». ᓚᘏᗢ"
    return bloque(f"[B]Me he ido de {len(titulos)} chats:", *[f"{VIÑETA} {t}" for t in titulos])


def chats_limpiados(dias: int, titulos: list[str]) -> str:
    if not titulos:
        return f"No hay chats públicos sin mensajes desde hace {dias} días o más. ¡Todos tienen vida!"
    return bloque(
        f"[B]Me he ido de {len(titulos)} {'chat' if len(titulos) == 1 else 'chats'} sin mensajes desde hace "
        f"{dias} días o más:",
        *[f"{VIÑETA} {t}" for t in titulos],
    )


#al cambiar el prefijo: que se sepa cómo se usa ahora (y cómo recuperarlo)
PREFIJO_CAMBIADO = ("[C]Desde ahora mis comandos aquí empiezan por {prefijo}: {prefijo}ayuda, {prefijo}config...\n"
                    "[CI]Si alguien lo olvida, que me mencione con la palabra prefijo y se lo digo.")
PREFIJO_AUTOMATICO = ("[C]Parece que hay otro bot con mi prefijo: una cuenta respondió a comandos de varias "
                      "personas. Cambio al prefijo {prefijo}: {prefijo}ayuda, {prefijo}config.\n"
                      "[CI]Si no era otro bot, el staff puede recuperar el prefijo anterior con "
                      "{prefijo}config prefijo quitar.")


#!comandos: lo que el staff apaga en su comunidad
def comandos_estado(secciones: list[tuple[str, str, bool]], sueltos: list[str]) -> str:
    """secciones: (clave, título, si está encendida); sueltos: comandos apagados uno a uno."""
    return bloque(
        encabezado("Comandos de la comunidad", "lo que hay encendido aquí"),
        *(f"[C]{'✅' if encendida else '❌'} {clave} ── {titulo}" for clave, titulo, encendida in secciones),
        *([seccion("Apagados uno a uno"), centrado(", ".join(f"{P}{n}" for n in sueltos))] if sueltos else []),
        "",
        f"[CI]Apagar: {P}comandos apagar casino (o uno: {P}comandos apagar ruleta)",
        f"[CI]Encender: {P}comandos encender casino",
    )


COMANDOS_APAGADO = (f"[CB]Hecho ◆ {{nombre}}: ❌ apagado\n[C]Ya no sale en {P}ayuda ni se puede usar aquí. "
                    f"Se enciende con {P}comandos encender {{nombre}}")
COMANDOS_ENCENDIDO = "[CB]Hecho ◆ {nombre}: ✅ encendido"

#!chat: lo de cada chat
CHAT_APAGADO = (f"[CB]Hecho ◆ {{nombre}}: ❌ apagado en este chat\n"
                f"[C]En los demás chats sigue igual. Vuelve con {P}chat encender {{nombre}}")
CHAT_ENCENDIDO = "[CB]Hecho ◆ {nombre}: ✅ encendido en este chat"
CHAT_SOLO_USO = f"Así: {P}chat solo y las secciones que quieres aquí (de estas: {{secciones}})."
CHAT_SOLO_MALAS = "No conozco {malas}. Las secciones son: {secciones}."
CHAT_SOLO_OK = (f"[CB]Hecho ◆ en este chat solo: {{secciones}}\n"
                f"[C]Lo demás funciona en los otros chats. Todo otra vez: {P}chat todo")
CHAT_TODO = "[CB]Hecho ◆ este chat vuelve a tener lo mismo que el resto de la comunidad"


def chat_estado(solo: list[str], apagados_aqui: list[str]) -> str:
    """!chat: cómo está este chat."""
    if not solo and not apagados_aqui:
        return bloque(
            seccion("Este chat"),
            "Tiene lo mismo que el resto de la comunidad.",
            f"[CI]{P}chat solo juegos · {P}chat apagar casino",
        )
    filas = []
    if solo:
        filas.append(f"{VIÑETA} Solo: {', '.join(solo)}")
    if apagados_aqui:
        filas.append(f"{VIÑETA} Apagado aquí: {', '.join(apagados_aqui)}")
    return bloque(
        seccion("Este chat"),
        *filas,
        f"[CI]Todo otra vez: {P}chat todo",
    )
COMANDOS_NO_SE_PUEDE = (f"No puedo apagar «{{nombre}}»: solo las secciones de {P}ayuda (casino, juegos...) y sus "
                        "comandos. Los del staff siempre están, para que siempre se pueda volver a encender todo.")
COMANDOS_EN_SECCION = (f"{P}{{nombre}} está en la sección {{seccion}}, que está apagada. Enciéndela con "
                       f"{P}comandos encender {{seccion}}.")
