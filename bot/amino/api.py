"""Todo lo que Bigotes le pide al servidor de AltAmino, en un solo sitio.

Todo usa la librería zarpa (mihzuk/zarpa, que nace del fork de altamino.py con los arreglos
y las funciones que faltaban, todas probadas en vivo): aquí no hay ninguna petición a mano. Se
adapta a lo que espera el resto del bot: nombres en español, el ID de la comunidad explícito y
diccionarios en vez de los objetos de la librería (de cada objeto se usa .data, la respuesta tal
cual).

Si AltAmino cambia algo, se arregla en la librería (o aquí, si es cómo lo usa Bigotes).
Todas reciben el cliente de la comunidad (sub_client) y el ID de la comunidad.
"""

from zarpa.utils import exceptions

#tipos de chat de AltAmino
CHAT_PRIVADO = 0
CHAT_GRUPO = 1
CHAT_PUBLICO = 2
#como mucho tantas páginas de 100 al pedir los chats del bot (los privados también cuentan)
PAGINAS_CHATS = 10


def es_fallo_pasajero(error: Exception) -> bool:
    """Si el error es de AltAmino y no de Bigotes: sin conexión, o una página de error HTML (502,
    503...) en vez de JSON. Se arregla solo al rato."""
    return (isinstance(error, ConnectionError)
            or type(error).__name__ in ("ContentTypeError", "InvalidResponse")
            or "unexpected mimetype" in str(error))


#la sesión (estas reciben el cliente principal, no el de una comunidad)

async def comprobar_sesion(client) -> None:
    """Pide los datos de la propia cuenta: falla con InvalidSession si la sesión ha caducado."""
    await client.get_account_info()


async def entrar(client, email: str, password: str) -> None:
    """Vuelve a iniciar sesión y reconecta el websocket con la sesión nueva (los clientes de
    las comunidades comparten la del cliente principal, así que no hay que tocarlos)."""
    await client.login(email, password)
    await client.reconnect()


#miembros

async def miembros(sub_client, com_id, tipo: str, cantidad: int = 25, desde: int = 0) -> list[dict]:
    """Perfiles de la comunidad por tipo: "recent" (los últimos en entrar, del más nuevo al más
    antiguo), "leaders" (líderes) o "curators" (curadores). desde: la posición por la que empezar."""
    return [perfil.data for perfil in await sub_client.get_all_users(tipo, desde, cantidad)]


async def seguir(sub_client, com_id, user_id: str) -> dict:
    """Bigotes empieza a seguir a alguien, como el botón "Seguir" de su perfil. Devuelve la
    respuesta tal cual (api:statuscode 0 si fue bien)."""
    return await sub_client.follow(user_id)


async def dejar_de_seguir(sub_client, com_id, user_id: str) -> dict:
    """Bigotes deja de seguir a alguien. Devuelve la respuesta tal cual."""
    return await sub_client.unfollow(user_id)


#muro y biografía

async def comentar_en_muro(sub_client, com_id, user_id: str, texto: str, responde_a: str | None = None) -> None:
    """Un comentario en el muro de un perfil. Con responde_a (el ID de otro comentario), queda
    colgado de ese comentario como respuesta."""
    await sub_client.comment_on_wall(user_id, texto, responde_a)


async def comentarios_del_muro(sub_client, com_id, user_id: str, cantidad: int = 25) -> list[dict]:
    """Los comentarios del muro de un perfil, del más nuevo al más antiguo."""
    return [comentario.data for comentario in await sub_client.get_wall_comments(user_id, "newest", 0, cantidad)]


async def leer_biografia(sub_client, com_id, user_id: str) -> str:
    """La biografía del perfil, tal cual."""
    return (await sub_client.get_user_info(user_id)).content or ""


async def poner_biografia(sub_client, com_id, user_id: str, texto: str) -> None:
    await sub_client.edit_bio(texto, user_id)


#estar en línea

async def poner_en_linea(sub_client, com_id, user_id: str, en_linea: bool = True) -> None:
    """El interruptor de "en línea" del perfil de Bigotes (el punto verde), durante un día. La
    presencia en la lista de conectados va aparte, por el websocket (client.online)."""
    await sub_client.set_online_status(en_linea, 86400)


#blogs

async def blogs_recientes(sub_client, com_id, cantidad: int = 25) -> list[dict]:
    """Las últimas publicaciones de la comunidad (blogs y publicaciones rápidas), de la más nueva
    a la más antigua."""
    return [blog.data for blog in await sub_client.get_recent_blogs(cantidad)]


async def wikis_recientes(sub_client, com_id, cantidad: int = 25) -> list[dict]:
    """Las últimas wikis de la comunidad, de la más nueva a la más antigua."""
    return [wiki.data for wiki in await sub_client.get_wikis(0, cantidad)]


async def chats_publicos(sub_client, com_id, cantidad: int = 25) -> list[dict]:
    """Los chats públicos de la comunidad (los que AltAmino recomienda primero)."""
    return [chat.data for chat in await sub_client.get_public_chats(0, cantidad)]


#lo que se oculta con el botón de moderación de la app, según lo que sea
_CAMPO_OCULTAR = {"wiki": "wikiId", "quiz": "quizId", "chat": "chatId"}


async def ocultar(sub_client, com_id, tipo: str, objeto_id: str, motivo: str) -> dict:
    """Oculta una publicación (blog, encuesta, quiz, wiki o chat público) como el staff desde la
    app; hace falta ser curador o líder. Se puede volver a mostrar desde la app."""
    return await sub_client.hide(**{_CAMPO_OCULTAR.get(tipo, "blogId"): objeto_id}, reason=motivo)


async def leer_blog(sub_client, com_id, blog_id: str) -> dict:
    """Una publicación concreta de la comunidad, tal cual la devuelve AltAmino."""
    return (await sub_client.get_blog_info(blog_id)).data


async def dar_like(sub_client, com_id, blog_id: str) -> dict:
    """Un "me gusta" a una publicación, como el corazón de la app."""
    return await sub_client.like_blog(blog_id)


async def blogs_destacados(sub_client, com_id, cantidad: int = 25) -> list[dict]:
    """Los blogs destacados por el staff (ahí suelen estar las normas)."""
    return [blog.data for blog in await sub_client.get_featured_blogs(cantidad)]


async def publicar_blog(sub_client, com_id, titulo: str, texto: str) -> str | None:
    """Publica un blog de texto y devuelve su ID (None si AltAmino no lo devuelve)."""
    respuesta = await sub_client.post_blog(titulo, texto)
    return (respuesta.get("blog") or {}).get("blogId")


async def subir_imagen(sub_client, com_id, imagen: bytes, tipo: str = "image/jpeg") -> str | None:
    """Sube una imagen a los servidores de AltAmino y devuelve su enlace (None si no lo da)."""
    return (await sub_client.upload_media(imagen, tipo)).mediaValue


async def publicar_blog_con_imagenes(sub_client, com_id, titulo: str, texto: str,
                                     imagenes: list[str]) -> str | None:
    """Publica un blog con imágenes y devuelve su ID. imagenes: los enlaces, en orden; como en la
    app, van arriba del blog y la primera es la que se ve en el feed."""
    respuesta = await sub_client.post_blog(titulo, texto, images=imagenes)
    return (respuesta.get("blog") or {}).get("blogId")


async def editar_blog(sub_client, com_id, blog_id: str, titulo: str, texto: str) -> dict:
    """Cambia el título y el texto de un blog (sin publicar otro)."""
    return await sub_client.edit_blog(blog_id, titulo, texto)


async def blogs_de(sub_client, com_id, user_id: str, cantidad: int = 25) -> list[dict]:
    """Las publicaciones de una persona en la comunidad, de la más nueva a la más antigua, con su
    texto."""
    return [blog.data for blog in await sub_client.get_user_blogs(user_id, 0, cantidad)]


async def borrar_blog(sub_client, com_id, blog_id: str) -> dict:
    """Borra un blog de Bigotes, como el botón de la app."""
    return await sub_client.delete_blog(blog_id)


#avisos del staff (invitaciones a curador o líder)

async def avisos_pendientes(sub_client, com_id) -> list[dict]:
    """Los avisos del staff que esperan respuesta de Bigotes ({"noticeId", "type", "title", ...})."""
    return [aviso.data for aviso in await sub_client.get_notices(1, comId=com_id)]


async def aceptar_aviso(sub_client, com_id, notice_id: str) -> dict:
    """Acepta un aviso, como el botón "Aceptar" de la app."""
    return await sub_client.accept_notice(notice_id, comId=com_id)


#check-in diario

async def comunidades_unidas(client, por_pagina: int = 100) -> list[str]:
    """Los IDs de todas las comunidades donde está la cuenta, sin repetir."""
    ids: list[str] = []
    inicio = 0
    while True:
        pagina = await client.get_joined_communities(inicio, por_pagina)
        ids += [str(comunidad.comId) for comunidad in pagina if comunidad.comId]
        if len(pagina) < por_pagina:
            return list(dict.fromkeys(ids))
        inicio += len(pagina)


async def check_in(sub_client, com_id, minutos_zona: int) -> dict:
    """El check-in del día en la comunidad, como el botón de la app. minutos_zona: la diferencia
    de la hora de la comunidad con la UTC, en minutos (Colombia: -300). Devuelve la respuesta
    tal cual (api:statuscode 0 si fue bien)."""
    return await sub_client.check_in(minutos_zona, comId=com_id)


async def loteria(sub_client, com_id, minutos_zona: int) -> dict:
    """La lotería del check-in (las tarjetas que salen al hacerlo), una vez al día. Devuelve la
    respuesta tal cual (lotteryLog.awardValue: lo ganado)."""
    return await sub_client.play_lottery(minutos_zona, comId=com_id)


def ya_hecho_hoy(error: Exception) -> bool:
    """Si el error del check-in o de la lotería es que hoy ya estaba hecho (desde la app u otro
    sitio): entonces no es un fallo."""
    return isinstance(error, (exceptions.AlreadyCheckedIn, exceptions.AlreadyPlayedLottery))


#monedas

async def monedero(cliente) -> dict:
    """El monedero de la cuenta de Bigotes. Es global, no de una comunidad: por eso recibe el
    cliente general, no el de la comunidad."""
    return (await cliente.get_wallet_info()).data.get("wallet") or {}


#chats

async def chats_del_bot(sub_client, com_id, tipos: tuple[int, ...] | None = None) -> list[dict]:
    """Los chats donde está el bot ({"threadId", "type", "latestActivityTime", ...}). Con tipos,
    solo esos. AltAmino los da de 100 en 100, así que se piden por páginas."""
    chats: list[dict] = []
    vistos: set[str] = set()
    for pagina in range(PAGINAS_CHATS):
        lista = [chat.data for chat in await sub_client.get_my_chats(pagina * 100, 100)]
        for chat in lista:
            if chat.get("threadId") and chat["threadId"] not in vistos:
                vistos.add(chat["threadId"])
                chats.append(chat)
        if len(lista) < 100:
            break
    if tipos is not None:
        chats = [c for c in chats if c.get("type") in tipos]
    return chats


async def chats_recientes(sub_client, com_id, cantidad: int = 25) -> list[dict]:
    """Los chats del bot con actividad más reciente (una sola página), con su latestActivityTime."""
    return [chat.data for chat in await sub_client.get_my_chats(0, cantidad)]


async def abrir_chat_privado(sub_client, com_id, user_id: str, texto: str) -> str | None:
    """Abre un chat privado con alguien, con un primer mensaje. Devuelve el ID del chat."""
    return (await sub_client.start_chat([user_id], texto, CHAT_PRIVADO)).chatId


async def historial(sub_client, com_id, chat_id: str, cantidad: int = 100) -> list[dict]:
    """Los últimos mensajes de un chat, del más nuevo al más antiguo."""
    return [mensaje.data for mensaje in await sub_client.get_chat_messages(chat_id, cantidad)]


async def enviar_nota_de_voz(sub_client, com_id, chat_id: str, audio: bytes,
                            reply_id: str | None = None) -> None:
    """Una nota de voz: audio AAC en ADTS, como el que graba la app."""
    await sub_client.send_voice(chat_id, audio, reply_id)


async def enviar_imagen(sub_client, com_id, chat_id: str, texto: str, imagen: bytes,
                        reply_id: str | None = None, menciones: list[str] | None = None) -> None:
    """Una imagen JPEG y un texto en el mismo mensaje."""
    await sub_client.send_image(chat_id, imagen, texto, reply_id, menciones)


#moderación (Bigotes tiene que ser curador o líder)

async def borrar_mensaje(sub_client, com_id, chat_id: str, message_id: str, motivo: str) -> dict:
    """Borra el mensaje de cualquiera como staff, con su motivo (queda en el registro de AltAmino)."""
    return await sub_client.delete_message(chat_id, message_id, asStaff=True, reason=motivo)


async def borrar_mensaje_propio(sub_client, com_id, chat_id: str, message_id: str) -> dict:
    """Borra un mensaje del propio bot (no hace falta ser staff)."""
    return await sub_client.delete_message(chat_id, message_id)


def id_de_mensaje(respuesta) -> str | None:
    """El ID del mensaje que acaba de mandarse (el resp.Message que devuelve la librería al
    enviar; AltAmino lo da dentro de «message» y la librería ya lo saca de ahí)."""
    mensaje_id = getattr(respuesta, "messageId", None)
    return mensaje_id if isinstance(mensaje_id, str) else None


async def datos_chat(sub_client, com_id, chat_id: str) -> dict:
    """Un chat tal cual lo da AltAmino: title, author (el anfitrión: uid y nickname) y
    extensions.coHost (los IDs de los coanfitriones)."""
    return (await sub_client.get_chat(chat_id)).data


async def anuncio_del_chat(sub_client, com_id, chat_id: str, texto: str | None) -> None:
    """Pone el anuncio del chat, fijado arriba, o lo quita con None. Bigotes tiene que ser
    anfitrión o coanfitrión (probado en vivo)."""
    await sub_client.edit_chat(chat_id, announcement=texto or "", pinAnnouncement=bool(texto))


async def fondo_del_chat(sub_client, com_id, chat_id: str, imagen: str) -> None:
    """Cambia el fondo del chat para todos. La imagen tiene que estar subida a AltAmino (el
    enlace de una imagen del chat vale). Bigotes tiene que ser anfitrión o coanfitrión (probado
    en vivo)."""
    await sub_client.set_chat_background(chat_id, imagen)


async def que_es_enlace(cliente, enlace: str) -> dict:
    """A qué apunta un enlace de AltAmino: comId, objectType (0 perfil, 1 blog, 2 wiki, 12 chat)
    y objectId. Recibe el cliente general (los enlaces no son de una comunidad)."""
    info = await cliente.get_from_link(enlace)
    return {"comId": info.comId, "objectType": info.objectType, "objectId": info.objectId}


async def leer_wiki(sub_client, com_id, wiki_id: str) -> dict:
    """Una entrada del catálogo de la comunidad, tal cual la devuelve AltAmino."""
    return (await sub_client.get_wiki_info(wiki_id)).data


async def solo_lectura(sub_client, com_id, chat_id: str, activar: bool) -> dict:
    """Pone un chat en solo lectura (nadie más que el anfitrión y los coanfitriones puede
    escribir) o lo quita. Bigotes tiene que ser anfitrión o coanfitrión de ese chat: ser curador
    no basta (probado en vivo el 2026-12-01)."""
    return await sub_client.set_view_only(chat_id, activar)


#rankings

async def ranking(sub_client, com_id, tipo: int, cantidad: int) -> list[dict]:
    """El ranking nativo de la comunidad (rankingType de AltAmino: 1 día, 2 semana, 3 reputación,
    4 check-in, 5 quiz)."""
    return [perfil.data for perfil in await sub_client.get_leaderboard(tipo, 0, cantidad, comId=com_id)]


#lo nuevo de la app de AltAmino: el aspecto de Bigotes (color del nombre, efecto y nota del
#perfil) y los personajes de rol. Estas funciones de la librería usan la comunidad del
#sub_client: com_id se recibe como en las demás, pero no hace falta pasarlo

async def cosmeticos(sub_client, com_id) -> dict:
    """El aspecto de Bigotes en la comunidad: nameStyle ({"colors": [...]}), profileEffect y el
    effectCatalog con los efectos que puede ponerse ({"effectId", "label"})."""
    return await sub_client.get_cosmetics()


async def color_del_nombre(sub_client, com_id, colores: list[str] | None) -> dict:
    """Uno o dos colores (#RRGGBB) para el nombre de Bigotes; None vuelve al normal. Sin
    AltAmino+ solo valen los colores que trae la app."""
    return await sub_client.set_name_color(colores)


async def efecto_de_perfil(sub_client, com_id, efecto: str | None) -> dict:
    """Pone un efecto del effectCatalog en el perfil de Bigotes, o lo quita con None."""
    return await sub_client.set_profile_effect(efecto)


async def nota_de_perfil(sub_client, com_id) -> dict | None:
    """La nota del perfil de Bigotes (text, expiresAt), o None si no tiene."""
    return await sub_client.get_profile_note()


async def poner_nota(sub_client, com_id, texto: str | None, horas: int = 0) -> dict:
    """Una nota corta en el perfil de Bigotes, como un estado; horas: cuánto dura (0: se queda).
    None la quita."""
    return await sub_client.set_profile_note(texto, hours=horas)


async def personajes(sub_client, com_id) -> list[dict]:
    """Los personajes de rol de Bigotes en la comunidad ({"personaId", "name"...})."""
    return await sub_client.get_personas()


async def crear_personaje(sub_client, com_id, nombre: str, bio: str = "") -> str | None:
    """Crea un personaje de rol de Bigotes y devuelve su personaId."""
    personaje = await sub_client.create_persona(nombre, bio)
    return personaje.get("personaId")


async def hablar_como(sub_client, com_id, chat_id: str, texto: str, personaje_id: str) -> str | None:
    """Manda un mensaje como uno de los personajes de Bigotes. AltAmino solo lo deja en los
    privados y en los chats con el modo rol encendido. Devuelve el ID del mensaje."""
    return id_de_mensaje(await sub_client.send_message_as_persona(chat_id, texto, personaje_id))


async def modo_rol(sub_client, com_id, chat_id: str, activar: bool) -> dict:
    """Enciende o apaga el modo rol de un chat (los miembros hablan como sus personajes). Solo
    puede el anfitrión del chat."""
    return await sub_client.set_rpg_mode(chat_id, activar)
