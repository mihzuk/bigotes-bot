"""Herramientas del staff: estado, estadísticas, borrados, novedades, mantenimiento y salir de un
chat."""

import asyncio
import logging
import re
import time
import unicodedata

from bot import textos, version
from bot.amino import api
from bot.comandos.base import (
    Contexto,
    comando,
    duracion,
    miles,
    tras_palabras,
)
from bot.funciones.ayuda import secciones
from bot.funciones.ayuda.textos import SECCIONES_AYUDA
from bot.funciones.comunidad import normas
from bot.funciones.comunidad.comandos import MAX_CHATS
from bot.funciones.cuenta import checkin
from bot.funciones.moderacion import botlog
from bot.funciones.moderacion.borrados import MENSAJES_HISTORIAL
from bot.funciones.staff import apagados, estadisticas, historial_config, mantenimiento
from bot.funciones.staff import chats as chats_mod
from bot.nucleo import tiempo
from bot.nucleo.ajustes import AJUSTES, CORTAS, GLOBALES, GRUPOS, NO_SE_RESTAURAN, OCULTOS, grupo_de

log = logging.getLogger(__name__)


@comando("monedas", solo_staff=True)
async def _monedas(ctx: Contexto) -> str:
    """Las monedas de AltAmino de Bigotes y lo que le tocó hoy en la lotería del check-in."""
    total = None
    if ctx.cliente is not None:
        try:
            total = checkin.total_monedas(await api.monedero(ctx.cliente))
        except Exception as error:
            log.warning("No pude mirar el monedero de Bigotes: %s", error)
    return textos.monedas_bigotes(
        f"{total:g}" if total is not None else None,
        checkin.loteria_de_hoy(ctx.db, ctx.com_id),
        checkin.estado_loteria_de_hoy(ctx.db, ctx.com_id),
    )


@comando("check-in", solo_staff=True)
async def _check_in(ctx: Contexto) -> str:
    """El check-in de hoy y su lotería en esta comunidad, ya (lo que falte, o lo que falló)."""
    if ctx.sub_client is None:
        return textos.CHECKIN_SIN_CONEXION
    return textos.checkin_manual(await checkin.hacer(ctx.db, ctx.sub_client, ctx.com_id))


#un color de AltAmino: #RRGGBB
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
#las horas que dura la nota: 4h
HORAS = re.compile(r"(\d{1,3})h", re.IGNORECASE)
QUITAR = ("quitar", "quita", "nada", "ninguno", "ninguna")


def _efectos(cosmeticos: dict) -> list[str]:
    return [e["effectId"] for e in cosmeticos.get("effectCatalog") or [] if isinstance(e, dict) and e.get("effectId")]


@comando("aspecto", solo_staff=True)
async def _aspecto(ctx: Contexto) -> str:
    """El aspecto de Bigotes en esta comunidad: el color del nombre, el efecto y la nota del perfil."""
    if ctx.sub_client is None:
        return textos.ASPECTO_SIN_CONEXION
    que = ctx.args[0].lower() if ctx.args else ""
    resto = ctx.args[1:]
    quitar = bool(resto) and resto[0].lower() in QUITAR
    try:
        if not que:
            cosmeticos = await api.cosmeticos(ctx.sub_client, ctx.com_id)
            nota = await api.nota_de_perfil(ctx.sub_client, ctx.com_id)
            efecto = (cosmeticos.get("profileEffect") or {}).get("effectId")
            colores = (cosmeticos.get("nameStyle") or {}).get("colors") or []
            return textos.aspecto(colores, efecto, _efectos(cosmeticos), (nota or {}).get("text"))
        if que == "color" and resto:
            colores = [c.upper() for c in resto]
            if not quitar and (len(colores) > 2 or not all(COLOR.fullmatch(c) for c in colores)):
                return textos.ASPECTO_COLOR_MAL
            await api.color_del_nombre(ctx.sub_client, ctx.com_id, None if quitar else colores)
            return textos.aspecto_hecho("vuelvo al color de siempre" if quitar else "nombre de " + " → ".join(colores))
        if que == "efecto" and resto:
            efecto = resto[0].lower()
            if not quitar:
                efectos = _efectos(await api.cosmeticos(ctx.sub_client, ctx.com_id))
                if efecto not in efectos:
                    return textos.aspecto_efecto_no_existe(efectos)
            await api.efecto_de_perfil(ctx.sub_client, ctx.com_id, None if quitar else efecto)
            return textos.aspecto_hecho("sin efecto en el perfil" if quitar else f"perfil con {efecto}")
        if que == "nota" and resto:
            horas = HORAS.fullmatch(resto[0])
            texto = "" if quitar else tras_palabras(ctx.texto, 2 if horas else 1)
            if not quitar and not texto:
                return textos.ASPECTO_FORMATO
            await api.poner_nota(ctx.sub_client, ctx.com_id, texto or None, int(horas.group(1)) if horas else 0)
            return textos.aspecto_hecho("sin nota en el perfil" if quitar else "nota nueva en el perfil")
    except Exception as error:
        log.warning("No pude cambiar mi aspecto en %s: %s", ctx.com_id, error)
        return textos.aspecto_error(str(error))
    return textos.ASPECTO_FORMATO


def _sin_permiso(error: Exception) -> bool:
    texto = str(error).lower()
    return any(palabra in texto for palabra in ("host", "permission", "no access", "forbidden", "403"))


@comando("anuncio", solo_staff=True)
async def _anuncio(ctx: Contexto) -> str:
    """El anuncio del chat, fijado arriba, puesto o quitado por Bigotes (si es coanfitrión)."""
    texto = tras_palabras(ctx.texto, 0)
    if ctx.sub_client is None or not ctx.chat_id or not texto:
        return textos.ANUNCIO_FORMATO
    quitar = texto.lower() in QUITAR
    try:
        await api.anuncio_del_chat(ctx.sub_client, ctx.com_id, ctx.chat_id, None if quitar else texto)
    except Exception as error:
        log.warning("No pude cambiar el anuncio del chat %s: %s", ctx.chat_id, error)
        return textos.CHAT_SIN_PERMISO if _sin_permiso(error) else textos.CHAT_ERROR
    return textos.ANUNCIO_QUITADO if quitar else textos.ANUNCIO_PUESTO


@comando("fondo-chat", solo_staff=True)
async def _fondo_chat(ctx: Contexto) -> str:
    """Pone de fondo del chat la imagen a la que se responde (Bigotes tiene que ser coanfitrión)."""
    imagen = ctx.respondido.get("imagen") if ctx.respondido else None
    if ctx.sub_client is None or not ctx.chat_id or not imagen:
        return textos.FONDO_CHAT_FORMATO
    try:
        await api.fondo_del_chat(ctx.sub_client, ctx.com_id, ctx.chat_id, imagen)
    except Exception as error:
        log.warning("No pude cambiar el fondo del chat %s: %s", ctx.chat_id, error)
        return textos.CHAT_SIN_PERMISO if _sin_permiso(error) else textos.CHAT_ERROR
    return textos.FONDO_CHAT_PUESTO


@comando("estadisticas", solo_staff=True)
def _estadisticas(ctx: Contexto) -> str:
    """Cómo va la comunidad esta semana, comparada con la anterior."""
    e = estadisticas.calcular(ctx.db, ctx.com_id)
    return textos.estadisticas(
        miles(e.mensajes), e.cambio(e.mensajes, e.mensajes_antes), miles(e.personas),
        e.cambio(e.personas, e.personas_antes), miles(e.nuevos), e.hora_punta,
        [(textos.nombre(n), miles(m)) for n, m in e.activos], miles(e.esmeraldas), e.jefes_vencidos,
        e.jefes_escapados, miles(e.mobs), e.clanes)


@comando("estado", solo_staff=True)
def _estado(ctx: Contexto) -> str:
    return textos.ESTADO.format(
        version=version.visible(),
        tiempo=duracion(time.time() - ctx.encendido_desde),
        comandos=ctx.comandos_respondidos,
        usuarios=ctx.db.contar_usuarios(ctx.com_id),
    )


@comando("borrados", solo_staff=True)
async def _borrados(ctx: Contexto) -> str:
    #!borrados 10 muestra 10; sin número, 5; como mucho 15
    cantidad = 5
    if ctx.args and ctx.args[0].isdigit():
        cantidad = max(1, min(int(ctx.args[0]), 15))
    if ctx.ajustes is not None and ctx.ajustes.si("botlog"):
        return await _borrados_guardados(ctx, cantidad, botlog.horas(ctx.ajustes.valor("botlog-horas")))
    if ctx.borrados is None:
        return textos.BORRADOS_VACIO
    #AltAmino no avisa de los borrados: miro el historial para encontrarlos
    if ctx.sub_client is not None:
        try:
            mensajes = await api.historial(ctx.sub_client, ctx.com_id, ctx.chat_id, MENSAJES_HISTORIAL)
            ctx.borrados.revisar_historial(ctx.chat_id, mensajes)
        except Exception:
            #si falla, enseño los que ya tuviera
            pass
    borrados = ctx.borrados.ultimos(ctx.chat_id, cantidad)
    if not borrados:
        return textos.BORRADOS_VACIO
    filas = []
    for b in borrados:
        hora = tiempo.fecha(b.hora, "%H:%M")
        marca = textos.MARCA_MODERACION if b.por_moderacion else ""
        filas.append((f"{hora} {b.autor}{marca}", b.texto))
    return textos.borrados(len(filas), filas)


async def _borrados_guardados(ctx: Contexto, cantidad: int, horas: int) -> str:
    """Con !botlog encendido: los borrados de este chat que hay en la base de datos (las últimas
    horas que se guardan), mirando antes el historial por si hay alguno nuevo."""
    if ctx.sub_client is not None:
        try:
            mensajes = await api.historial(ctx.sub_client, ctx.com_id, ctx.chat_id, MENSAJES_HISTORIAL)
            botlog.revisar_historial(ctx.db, ctx.com_id, ctx.chat_id, mensajes, ctx.db.ahora())
        except Exception:
            pass
    borrados = botlog.ultimos(ctx.db, ctx.com_id, ctx.chat_id, cantidad)
    if not borrados:
        return textos.BORRADOS_VACIO_BOTLOG.format(horas=horas)
    filas = [(f"{tiempo.fecha(b.enviado, '%H:%M')} {b.autor}{textos.MARCA_MODERACION if b.por_moderacion else ''}",
              b.texto) for b in borrados]
    return textos.borrados(len(filas), filas)


#pausa entre salir de un chat y el siguiente, para no saturar AltAmino
PAUSA_AL_SALIR = 1.0


@comando("chats", solo_staff=True)
async def _chats(ctx: Contexto):
    """!chats [página]: la lista numerada de chats de Bigotes. !chats salir 3 5: sale de esos.
    !chats limpiar 30: sale de los públicos sin mensajes desde hace 30 días o más."""
    if ctx.sub_client is None:
        return textos.CHATS_ERROR
    accion = ctx.args[0].lower() if ctx.args else ""
    if accion == "salir":
        return await _chats_salir(ctx)
    try:
        todos = await api.chats_del_bot(ctx.sub_client, ctx.com_id)
    except Exception:
        return textos.CHATS_ERROR
    if accion == "limpiar":
        return await _chats_limpiar(ctx, todos)
    if accion and not accion.isdigit():
        return textos.CHATS_FORMATO
    lista = chats_mod.listado(todos, ctx.bot_id)
    chats_mod.guardar_lista(ctx.db, ctx.com_id, lista)
    paginas = max(1, -(-len(lista) // chats_mod.POR_PAGINA))
    pagina = min(max(1, int(accion or 1)), paginas)
    desde = (pagina - 1) * chats_mod.POR_PAGINA
    ahora = time.time()
    filas = [(desde + i + 1, chats_mod.nombre(c, ctx.bot_id), c.get("type") == api.CHAT_PUBLICO,
              chats_mod.dias_parado(c, ahora), c["threadId"] == ctx.chat_id)
             for i, c in enumerate(lista[desde:desde + chats_mod.POR_PAGINA])]
    publicos = sum(1 for c in lista if c.get("type") == api.CHAT_PUBLICO)
    de_dos = sum(1 for c in todos if c.get("type") == api.CHAT_PRIVADO)
    return textos.lista_chats(publicos, MAX_CHATS, len(lista) - publicos, de_dos, filas, pagina, paginas)


async def _chats_salir_privados(ctx: Contexto):
    """Sale de todos los privados (de dos y de grupo), sin despedirse uno por uno, menos los de
    quien está en una partida con fichas o cartas por privado."""
    if ctx.sub_client is None:
        return textos.CHATS_ERROR
    try:
        todos = await api.chats_del_bot(ctx.sub_client, ctx.com_id)
    except Exception:
        return textos.CHATS_ERROR
    jugando = ctx.partidas.jugando_por_privado() if ctx.partidas is not None else set()
    salir = chats_mod.privados_para_salir(ctx.db, ctx.com_id, todos, ctx.chat_id, jugando)
    hechos = 0
    for i, chat in enumerate(salir):
        if i:
            await asyncio.sleep(PAUSA_AL_SALIR)
        try:
            await ctx.sub_client.leave_chat(chat["threadId"])
            hechos += 1
        except Exception:
            continue
    privados = [c for c in todos if c.get("type") in chats_mod.TIPOS_PRIVADOS]
    return textos.privados_dejados(hechos, len(privados) - hechos)


async def _chats_salir(ctx: Contexto):
    if ctx.sub_client is None:
        return textos.CHATS_ERROR
    if len(ctx.args) > 1 and ctx.args[1].lower() == "privados":
        return await _chats_salir_privados(ctx)
    numeros = [int(a) for a in ctx.args[1:] if a.isdigit()]
    if not numeros:
        return textos.CHATS_SALIR_FORMATO
    ids = chats_mod.de_la_lista(ctx.db, ctx.com_id, numeros)
    if ids is None:
        return textos.CHATS_SIN_LISTA
    if not ids:
        return textos.CHATS_NO_HAY_NUMERO
    hechos = []
    for i, chat_id in enumerate(dict.fromkeys(ids)):
        if i:
            await asyncio.sleep(PAUSA_AL_SALIR)
        try:
            chat = await ctx.sub_client.get_chat(chat_id)
            titulo = getattr(chat, "title", None) or "Sin nombre"
        except Exception:
            titulo = "Sin nombre"
        if ctx.enviar_a is not None:
            try:
                await ctx.enviar_a(chat_id, textos.DESPEDIDA_SALIR)
            except Exception as error:
                log.debug("No pude enviar el aviso antes de salir del chat: %s", error)
        try:
            await ctx.sub_client.leave_chat(chat_id)
            hechos.append(titulo)
        except Exception:
            continue
    if not hechos:
        return textos.SALIR_ERROR
    return textos.chats_dejados(hechos)


async def _chats_limpiar(ctx: Contexto, todos: list[dict]):
    if ctx.sub_client is None:
        return textos.CHATS_ERROR
    dias = chats_mod.DIAS_POR_DEFECTO
    if len(ctx.args) > 1:
        if not ctx.args[1].isdigit():
            return textos.CHATS_FORMATO
        dias = max(chats_mod.DIAS_MINIMO, int(ctx.args[1]))
    salir = chats_mod.para_limpiar(todos, time.time(), dias, chats_mod.protegidos(ctx.db, ctx.chat_id))
    hechos = []
    for i, chat in enumerate(salir):
        if i:
            await asyncio.sleep(PAUSA_AL_SALIR)
        try:
            await ctx.sub_client.leave_chat(chat["threadId"])
            hechos.append(chats_mod.nombre(chat, ctx.bot_id))
        except Exception:
            continue
    return textos.chats_limpiados(dias, hechos)


@comando("salir", mira_staff=True)
async def _salir(ctx: Contexto):
    if ctx.sub_client is None:
        return textos.UNETE_ERROR
    #solo el staff o el anfitrión del chat
    if not ctx.es_staff:
        try:
            chat = await ctx.sub_client.get_chat(ctx.chat_id)
            anfitrion = getattr(getattr(chat, "author", None), "userId", None)
        except Exception:
            anfitrion = None
        if anfitrion != ctx.autor_id:
            return textos.SALIR_NO
    if ctx.enviar_a is not None:
        try:
            await ctx.enviar_a(ctx.chat_id, textos.DESPEDIDA_SALIR)
        except Exception as error:
            log.debug("No pude enviar el aviso antes de salir del chat actual: %s", error)
    try:
        await ctx.sub_client.leave_chat(ctx.chat_id)
    except Exception:
        return textos.SALIR_ERROR
    return None


#clave de ajustes donde se guarda el chat de avisos de cada comunidad
CLAVE_NOVEDADES = "novedades_chat:"
CLAVE_NOVEDADES_BIGOTES = "novedades_bigotes_chat:"
CLAVE_VERSION_NOVEDADES_BIGOTES = "novedades_bigotes_version:"


@comando("novedades", solo_staff=True, mundo="minecraft")
def _novedades(ctx: Contexto) -> str:
    clave = CLAVE_NOVEDADES + str(ctx.com_id)
    opcion = ctx.args[0].lower() if ctx.args else ""
    if opcion in ("aqui", "aquí"):
        ctx.db.guardar_ajuste(clave, ctx.chat_id)
        return textos.NOVEDADES_OK
    if opcion in ("no", "quitar"):
        ctx.db.guardar_ajuste(clave, None)
        return textos.NOVEDADES_QUITADAS
    if ctx.db.ajuste(clave) == ctx.chat_id:
        return textos.NOVEDADES_AQUI
    return textos.NOVEDADES_FORMATO


@comando("novedades-bigotes", solo_staff=True)
def _novedades_bigotes(ctx: Contexto) -> str:
    clave = CLAVE_NOVEDADES_BIGOTES + str(ctx.com_id)
    opcion = ctx.args[0].lower() if ctx.args else ""
    if opcion in ("aqui", "aquí"):
        ctx.db.guardar_ajuste(clave, ctx.chat_id)
        return textos.NOVEDADES_BIGOTES_OK
    if opcion in ("no", "quitar"):
        ctx.db.guardar_ajuste(clave, None)
        return textos.NOVEDADES_BIGOTES_QUITADAS
    if ctx.db.ajuste(clave) == ctx.chat_id:
        return textos.NOVEDADES_BIGOTES_AQUI
    return textos.NOVEDADES_BIGOTES_FORMATO


@comando("mantenimiento", solo_staff=True)
async def _mantenimiento(ctx: Contexto):
    #apaga el bot en todas las comunidades: no basta con ser staff de una
    if not ctx.es_dueno:
        return textos.SOLO_DUENO
    if ctx.apagar is None or ctx.sub_client is None or ctx.enviar_a is None or not ctx.bot_id:
        return textos.MANTENIMIENTO_ERROR
    motivo = " ".join(ctx.args).strip()[:100] or textos.MOTIVO_POR_DEFECTO
    try:
        chats = await mantenimiento.irse(ctx.db, ctx.sub_client, ctx.com_id, ctx.bot_id, motivo,
                                         ctx.enviar_a)
    except Exception:
        return textos.MANTENIMIENTO_ERROR
    #se apaga un poco después, para que los avisos lleguen a salir
    asyncio.get_running_loop().call_later(mantenimiento.ESPERA_APAGADO, ctx.apagar)
    #si el comando se escribió en un chat donde no avisó (uno privado), se responde ahí
    if ctx.chat_id not in chats:
        return textos.MANTENIMIENTO_OK.format(chats=len(chats))
    return None


def _sin_tildes(texto: str) -> str:
    """«moderación» como «moderacion»."""
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def _filas_config(ctx: Contexto, claves) -> list[tuple[str, str | None, bool, str]]:
    """(clave, valor, si es si/no, frase corta) de cada ajuste, para los submenús."""
    assert ctx.ajustes is not None
    return [(clave, ctx.ajustes.valor(clave), AJUSTES[clave].tipo == "si-no", CORTAS.get(clave, ""))
            for clave in claves if clave not in OCULTOS]


def _apuntar_cambio(ctx: Contexto, clave: str, antes: str | None, despues: str | None) -> None:
    historial_config.apuntar(ctx.db, ctx.com_id, ctx.autor_id, ctx.autor_nick, clave, antes, despues)


def _config_buscar(ctx: Contexto) -> str:
    texto = " ".join(ctx.args[1:]).strip()
    if not texto:
        return textos.CONFIG_BUSCAR_USO
    buscado = _sin_tildes(texto.lower())
    claves = [clave for clave, ajuste in AJUSTES.items()
              if buscado in _sin_tildes(f"{clave} {ajuste.descripcion} {CORTAS.get(clave, '')}".lower())]
    filas = _filas_config(ctx, claves)
    if not filas:
        return textos.CONFIG_BUSCAR_NADA.format(texto=texto)
    return textos.config_buscar(texto, filas)


def _config_restaurar(ctx: Contexto) -> str:
    assert ctx.ajustes is not None
    apartado = _sin_tildes(ctx.args[1].lower()) if len(ctx.args) == 2 else ""
    if apartado not in GRUPOS:
        return textos.CONFIG_RESTAURAR_USO.format(apartados=", ".join(GRUPOS))
    titulo = GRUPOS[apartado]
    restaurados, sin_tocar = [], []
    for clave in AJUSTES:
        if clave in OCULTOS or grupo_de(clave) != titulo or not ctx.ajustes.cambiado(clave):
            continue
        #el tema cambia el mundo entero de la comunidad y los globales afectan a todas: a mano
        if clave in NO_SE_RESTAURAN or clave in GLOBALES:
            sin_tocar.append(clave)
            continue
        antes = ctx.ajustes.valor(clave)
        ctx.ajustes.quitar(clave)
        _apuntar_cambio(ctx, clave, antes, ctx.ajustes.valor(clave))
        restaurados.append(clave)
    if not restaurados:
        return textos.CONFIG_RESTAURAR_NADA.format(apartado=titulo)
    return textos.config_restaurado(titulo, restaurados, sin_tocar)


def _config_historial(ctx: Contexto) -> str:
    cambios = historial_config.ultimos(ctx.db, ctx.com_id)
    if not cambios:
        return textos.CONFIG_HISTORIAL_VACIO

    def visible(clave: str, valor: str | None) -> str:
        return textos.valor_visible(valor, clave in AJUSTES and AJUSTES[clave].tipo == "si-no")

    return textos.config_historial([
        (tiempo.fecha(c.cuando), textos.nombre(c.nick), c.clave, visible(c.clave, c.antes), visible(c.clave, c.despues))
        for c in cambios])


@comando("config", solo_staff=True)
def _config(ctx: Contexto) -> str:
    """!config: el menú de apartados. !config moderacion: los de un apartado. !config clave: cómo
    está uno. !config clave valor: cambiarlo. !config clave quitar: volver al de antes.
    !config buscar palabra, !config restaurar apartado y !config historial."""
    if ctx.ajustes is None:
        return textos.CONFIG_ERROR
    grupos: dict[str, list] = {titulo: [] for titulo in GRUPOS.values()}
    for clave in AJUSTES:
        if clave not in OCULTOS:
            grupos[grupo_de(clave)].append(clave)
    if not ctx.args:
        return textos.config_indice([
            (clave, titulo, len(grupos[titulo]),
             sum(1 for c in grupos[titulo] if AJUSTES[c].tipo == "si-no" and ctx.ajustes.si(c)))
            for clave, titulo in GRUPOS.items()])
    clave = _sin_tildes(ctx.args[0].lower())
    if clave == "buscar":
        return _config_buscar(ctx)
    if clave == "restaurar":
        return _config_restaurar(ctx)
    if clave == "historial" and len(ctx.args) == 1:
        return _config_historial(ctx)
    #!config moderacion: el submenú (con una sola palabra; !config ia si cambia el ajuste ia)
    if clave in GRUPOS and len(ctx.args) == 1:
        return textos.config_lista([(GRUPOS[clave], _filas_config(ctx, grupos[GRUPOS[clave]]))], restaurar=clave)
    clave = ctx.args[0].lower()
    if clave not in AJUSTES:
        return textos.CONFIG_NO_EXISTE.format(clave=clave)
    si_no = AJUSTES[clave].tipo == "si-no"
    if len(ctx.args) == 1:
        return textos.config_uno(clave, ctx.ajustes.valor(clave), AJUSTES[clave].descripcion, si_no,
                                 AJUSTES[clave].opciones)
    antes = ctx.ajustes.valor(clave)
    nuevo: str | None
    if ctx.args[1].lower() == "quitar":
        ctx.ajustes.quitar(clave)
        nuevo = ctx.ajustes.valor(clave)
    else:
        nuevo = ctx.ajustes.poner(clave, " ".join(ctx.args[1:]))
        if nuevo is None:
            ajuste = AJUSTES[clave]
            tipo = (" o ".join(ajuste.opciones) if ajuste.tipo == "opcion"
                    else textos.CONFIG_TIPOS.get(ajuste.tipo, "un valor válido"))
            return textos.CONFIG_VALOR_MALO.format(clave=clave, tipo=tipo)
    _apuntar_cambio(ctx, clave, antes, nuevo)
    #la zona horaria se aplica en el momento
    if clave == "zona-horaria":
        tiempo.usar_zona(ctx.ajustes.valor(clave))
    if clave == "prefijo":
        return textos.config_ok(clave, nuevo, si_no) + "\n" + textos.PREFIJO_CAMBIADO.format(prefijo=nuevo)
    return textos.config_ok(clave, nuevo, si_no)


@comando("regla", solo_staff=True)
def _regla(ctx: Contexto) -> str:
    """!regla añadir texto, !regla editar 2 texto, !regla mover 3 1, !regla quitar 2 o !regla restaurar."""
    opcion = ctx.args[0].lower() if ctx.args else ""
    if opcion in ("añadir", "anadir", "poner", "nueva"):
        if not normas.anadir(ctx.db, ctx.com_id, " ".join(ctx.args[1:]), ctx.tema.carpeta):
            return textos.REGLA_NO_ANADIDA
        return textos.REGLA_ANADIDA.format(total=len(normas.lista(ctx.db, ctx.com_id, ctx.tema.carpeta)))
    if opcion in ("quitar", "borrar"):
        if len(ctx.args) < 2 or not ctx.args[1].isdigit():
            return textos.REGLA_FORMATO
        quitada = normas.quitar(ctx.db, ctx.com_id, int(ctx.args[1]), ctx.tema.carpeta)
        return textos.REGLA_QUITADA.format(texto=quitada) if quitada else textos.REGLA_NO_EXISTE
    if opcion in ("editar", "cambiar"):
        if len(ctx.args) < 3 or not ctx.args[1].isdigit():
            return textos.REGLA_FORMATO
        nuevo = " ".join(ctx.args[2:])
        if normas.editar(ctx.db, ctx.com_id, int(ctx.args[1]), nuevo, ctx.tema.carpeta) is None:
            return textos.REGLA_NO_EDITADA
        return textos.REGLA_EDITADA.format(numero=ctx.args[1], texto=" ".join(nuevo.split()))
    if opcion == "mover":
        if len(ctx.args) < 3 or not (ctx.args[1].isdigit() and ctx.args[2].isdigit()):
            return textos.REGLA_FORMATO
        if not normas.mover(ctx.db, ctx.com_id, int(ctx.args[1]), int(ctx.args[2]), ctx.tema.carpeta):
            return textos.REGLA_NO_EXISTE
        return textos.REGLA_MOVIDA.format(desde=ctx.args[1], hasta=ctx.args[2])
    if opcion == "restaurar":
        normas.restaurar(ctx.db, ctx.com_id)
        return textos.REGLAS_RESTAURADAS
    return textos.REGLA_FORMATO


@comando("chat", solo_staff=True)
def _chat(ctx: Contexto) -> str:
    """!chat: lo que hay apagado en este chat. !chat apagar casino / !chat encender casino (solo
    aquí), !chat solo juegos casino (aquí solo esas secciones) y !chat todo (como el resto)."""
    opcion = ctx.args[0].lower() if ctx.args else ""
    if opcion in ("apagar", "encender") and len(ctx.args) >= 2:
        nombre = ctx.tema.comando(apagados.normalizar(ctx.args[1]))
        encender = opcion == "encender"
        if not apagados.cambiar_chat(ctx.db, ctx.com_id, ctx.chat_id, nombre, encender):
            return textos.COMANDOS_NO_SE_PUEDE.format(nombre=nombre)
        return (textos.CHAT_ENCENDIDO if encender else textos.CHAT_APAGADO).format(nombre=nombre)
    if opcion == "solo":
        secciones_pedidas = [apagados.normalizar(s) for s in ctx.args[1:]]
        if not secciones_pedidas:
            return textos.CHAT_SOLO_USO.format(secciones=", ".join(secciones.secciones_de(ctx.tema)))
        malas = apagados.limitar_chat(ctx.db, ctx.com_id, ctx.chat_id, secciones_pedidas)
        if malas:
            return textos.CHAT_SOLO_MALAS.format(malas=", ".join(malas),
                                                 secciones=", ".join(secciones.secciones_de(ctx.tema)))
        return textos.CHAT_SOLO_OK.format(secciones=", ".join(secciones_pedidas))
    if opcion == "todo":
        apagados.limpiar_chat(ctx.db, ctx.com_id, ctx.chat_id)
        return textos.CHAT_TODO
    return textos.chat_estado(apagados.solo_chat(ctx.db, ctx.com_id, ctx.chat_id),
                              apagados.guardados_chat(ctx.db, ctx.com_id, ctx.chat_id))


@comando("comandos", solo_staff=True)
def _comandos(ctx: Contexto) -> str:
    """!comandos: lo que está encendido. !comandos apagar casino / !comandos encender casino (una
    sección de !ayuda o un comando suelto)."""
    opcion = ctx.args[0].lower() if ctx.args else ""
    if opcion in ("apagar", "encender") and len(ctx.args) >= 2:
        nombre = ctx.tema.comando(apagados.normalizar(ctx.args[1]))
        encender = opcion == "encender"
        if not apagados.cambiar(ctx.db, ctx.com_id, nombre, encender):
            return textos.COMANDOS_NO_SE_PUEDE.format(nombre=nombre)
        if encender:
            #encender un comando de una sección apagada no basta
            guardados = set(apagados.guardados(ctx.db, ctx.com_id))
            for clave in SECCIONES_AYUDA:
                if clave in guardados and nombre in apagados.comandos_de(clave):
                    return textos.COMANDOS_EN_SECCION.format(nombre=nombre, seccion=clave)
            return textos.COMANDOS_ENCENDIDO.format(nombre=nombre)
        return textos.COMANDOS_APAGADO.format(nombre=nombre)
    apagados_ahora = apagados.guardados(ctx.db, ctx.com_id)
    del_tema = secciones.secciones_de(ctx.tema)
    filas = [(clave, titulo, clave not in apagados_ahora) for clave, (titulo, _, _) in del_tema.items()]
    return textos.comandos_estado(filas, [n for n in apagados_ahora if n not in SECCIONES_AYUDA])
