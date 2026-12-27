"""Cada mensaje que llega: comandos, juegos, trivia, niveles, AFK y logros."""

import asyncio
import inspect
import logging
import time

from zarpa.objects.resp.event import Event

from bot import comandos, textos
from bot.amino import api, fotos
from bot.amino.eventos import constantes as c
from bot.amino.eventos.publicaciones import Publicaciones
from bot.comandos.base import Respondido
from bot.dibujo.estilo import mencion
from bot.funciones.comunidad import logros, personas
from bot.funciones.eventos import resumen
from bot.funciones.staff import apagados
from bot.funciones.temporada import temporada
from bot.funciones.utilidades import afk, tags
from bot.funciones.utilidades import ia as ia_mod
from bot.nucleo import prefijos, temas
from bot.nucleo.tiempo import escribir_duracion, leer_fecha_iso

#mediaType de AltAmino de las imágenes
IMAGEN = 100

log = logging.getLogger("bot")


class Mensajes(Publicaciones):
    """Cada mensaje que llega: comandos, juegos, trivia, niveles, AFK y logros. Es una parte de Bigotes (bot/amino/eventos/bigotes.py)."""

    async def revisar_nivel(self, event, autor) -> None:
        """Si el autor ha subido de nivel en AltAmino desde la última vez, lo anuncio."""
        nivel = autor.level
        #si el mensaje no trae el nivel, lo consulto, pero como mucho cada pocos minutos por persona
        if nivel is None and self.limite_consultas.permitir(event.comId, autor.userId):
            perfil = await self.consultar_perfil(event.sub_client, autor.userId)
            nivel = getattr(perfil, "level", None)
        if nivel is None:
            return
        try:
            nivel = int(nivel)
        except (TypeError, ValueError):
            return
        anterior = self.db.actualizar_nivel(event.comId, autor.userId, nivel)
        #la primera vez que veo a alguien solo apunto su nivel, no lo anuncio
        if anterior is not None and nivel > anterior and self.ajustes.de(event.comId).si("avisos-nivel"):
            nombre = textos.nombre(autor.nickname)
            await self.enviar(event.sub_client, event.message.chatId,
                              textos.SUBIDA_NIVEL.format(nombre=nombre, nivel=nivel), autor=(autor.userId, autor.nickname))

    async def _revisar_nivel_segundo_plano(self, event, autor) -> None:
        """Actualiza el nivel sin retrasar el procesamiento del mensaje o su comando."""
        try:
            await self.revisar_nivel(event, autor)
        except Exception:
            log.exception("No pude revisar el nivel de %s", autor.userId)

    def repetido(self, message_id: str | None) -> bool:
        if not message_id:
            return False
        if message_id in self.ids_vistos:
            return True
        if len(self.ultimos_ids) == self.ultimos_ids.maxlen:
            self.ids_vistos.discard(self.ultimos_ids[0])
        self.ultimos_ids.append(message_id)
        self.ids_vistos.add(message_id)
        return False

    def debe_ignorar(self, event) -> bool:
        #ignoro mis propios mensajes (para no responderme en bucle), los de otras comunidades
        #y los eventos que no tienen comunidad
        if event.message.author.userId == self.client.userId:
            return True
        if not self.config.atiende(event.comId):
            return True
        if event.sub_client is None:
            return True
        #los escritos antes de encender el bot
        escrito = leer_fecha_iso(event.message.createdTime)
        if escrito is not None and escrito < self.estado["encendido_desde"] - c.MARGEN_ARRANQUE:
            return True
        return self.repetido(event.message.messageId)

    def respondido_de(self, msg) -> Respondido | None:
        """El mensaje al que responde este, si responde a alguno."""
        respondido = msg.replyMessage if isinstance(msg.replyMessage, dict) else None
        if not respondido:
            return None
        autor = respondido.get("author") or {}
        return Respondido(user_id=autor.get("uid") or respondido.get("uid"), nickname=autor.get("nickname"),
                          texto=respondido.get("content"), message_id=respondido.get("messageId"),
                          imagen=respondido.get("mediaValue") if respondido.get("mediaType") == IMAGEN else None)

    async def anunciar_logros(self, event, chat_id: str, autor) -> None:
        """Si con este mensaje (o el comando que pedía) alguien ha conseguido un logro, se anuncia."""
        #se consiguen y se cobran siempre; el aviso en el chat, si la comunidad lo quiere
        avisar = self.ajustes.de(event.comId).si("avisos-logros")
        try:
            tema = temas.de(self.ajustes.de(event.comId))
            for logro in logros.revisar(self.db, str(event.comId), autor.userId, tema):
                if avisar:
                    await self.enviar(event.sub_client, chat_id, textos.logro_desbloqueado(
                        textos.nombre(autor.nickname), logro.nombre, logro.descripcion),
                        autor=(autor.userId, autor.nickname))
            #igual con los premios del pase de temporada
            cobrados = temporada.cobrar_pase(self.db, str(event.comId), autor.userId, autor.nickname)
            for mensaje in comandos.temporada.cobros(textos.nombre(autor.nickname), cobrados) if avisar else []:
                await self.enviar(event.sub_client, chat_id, mensaje, autor=(autor.userId, autor.nickname))
        except Exception as error:
            log.warning("No pude revisar los logros de %s: %s", autor.userId, error)

    async def revisar_afk(self, event, msg, autor, separado) -> None:
        """Quien vuelve deja de estar AFK (salvo con el propio !afk), y quien menciona a alguien AFK
        se entera de que no está."""
        com_id = str(event.comId)
        if separado is None or separado[0] != "afk":
            vuelta = afk.volver(self.db, com_id, autor.userId)
            if vuelta is not None:
                ausencia, quienes = vuelta
                await self.enviar(event.sub_client, msg.chatId, textos.afk_vuelta(
                    textos.nombre(autor.nickname), escribir_duracion(time.time() - ausencia.desde),
                    [textos.nombre(q) for q in quienes]), autor=(autor.userId, autor.nickname))
        for user_id in self.menciones_de(msg):
            ausente = afk.ausencia(self.db, com_id, user_id)
            if ausente is None or user_id == autor.userId:
                continue
            afk.apuntar_mencion(self.db, com_id, user_id, autor.nickname)
            #una vez por minuto como mucho por persona y chat, para no repetirlo en cada mensaje
            if self.limite_afk.permitir(msg.chatId, user_id):
                conocido = self.db.usuario(com_id, user_id)
                motivo = f": {ausente.motivo}" if ausente.motivo else ""
                await self.enviar(event.sub_client, msg.chatId, textos.AFK_AVISO.format(
                    nombre=textos.nombre(conocido.nickname if conocido else None),
                    hace=escribir_duracion(time.time() - ausente.desde), motivo=motivo))

    def menciones_de(self, msg) -> list[str]:
        """A quién se refiere el mensaje: los mencionados o, si no menciona a nadie, el autor del
        mensaje al que responde (así !perfil o !abrazar valen respondiendo a alguien)."""
        menciones = list(msg.mentionUserIds or [])
        if menciones:
            return menciones
        respondido = msg.replyMessage if isinstance(msg.replyMessage, dict) else {}
        autor = (respondido.get("author") or {}).get("uid") or respondido.get("uid")
        #si responde a un mensaje de Bigotes o a uno suyo, no cuenta
        if autor and autor not in (self.client.userId, msg.author.userId):
            return [autor]
        return []

    async def al_avisar_mensaje(self, event):
        """La notificación de un mensaje de chat. Solo importa si lleva un enlace: esos mensajes
        no llegan por el websocket (AltAmino corta la conexión al mandarlos), así que se buscan en
        el historial del chat y se atienden como cualquier otro. Los que ya llegaron se saltan."""
        aviso = event.data.get("payload") or {}
        chat_id = aviso.get("tid")
        texto = (aviso.get("aps") or {}).get("message") or ""
        if not chat_id or not c.ENLACE_EN_AVISO.search(texto):
            return
        if aviso.get("uid") == self.client.userId:
            return
        if event.sub_client is None or not self.config.atiende(event.comId):
            return
        #primero se da tiempo al websocket, por si esta vez sí lo manda
        await asyncio.sleep(c.ESPERA_MENSAJE_PERDIDO)
        await self.recuperar_del_historial(event.sub_client, event.comId, chat_id)

    async def vigilar_conexion(self) -> None:
        """Cada segundo, si el websocket se reconectó, busca lo que se perdió en el corte."""
        while True:
            await asyncio.sleep(1)
            try:
                if self.revisar_conexion():
                    await self.recuperar_tras_reconectar()
            except Exception as error:
                log.error("Fallo al buscar mensajes perdidos tras reconectar: %s", error)

    def revisar_conexion(self) -> bool:
        """Si el websocket es otro que la última vez (AltAmino lo cortó y la librería volvió a
        conectar). Lo mira el vigilante cada segundo."""
        actual = getattr(self.client, "connection", None)
        if actual is None:
            return False
        anterior, self.conexion_vista = self.conexion_vista, actual
        return anterior is not None and actual is not anterior

    async def recuperar_tras_reconectar(self) -> None:
        """Tras un corte del websocket, los mensajes de ese rato se pierden (los que llevan un
        enlace, siempre: AltAmino corta al mandarlos). Se buscan en el historial de los chats
        donde se estaba hablando."""
        ahora = time.time()
        #los chats donde se estaba hablando, según lo que ha visto Bigotes...
        candidatos = {chat_id: (cuando, com_id) for chat_id, (com_id, cuando) in self.chats_recientes.items()
                      if cuando >= ahora - c.CHATS_ACTIVOS_SEGUNDOS}
        #...y según AltAmino: tras un reinicio Bigotes aún no ha visto nada, y el mensaje perdido
        #puede ser el primero de su chat
        for comunidad in self.config.comunidades or tuple(self.comunidades):
            try:
                chats = await api.chats_recientes(self.client.get_community_client(int(comunidad)), comunidad)
            except Exception as error:
                log.warning("No pude ver los chats recientes de %s: %s", comunidad, error)
                continue
            for chat in chats:
                cuando = leer_fecha_iso(chat.get("latestActivityTime")) or 0
                if chat.get("threadId") and cuando >= ahora - c.ANTIGUEDAD_RECUPERABLE:
                    anterior = candidatos.get(chat["threadId"], (0, int(comunidad)))
                    candidatos[chat["threadId"]] = (max(cuando, anterior[0]), anterior[1])
        activos = sorted(((cuando, chat_id, com_id) for chat_id, (cuando, com_id) in candidatos.items()),
                         reverse=True)[:c.CHATS_A_REVISAR]
        if activos:
            log.info("Reconectado: miro si se perdió algún mensaje en %s chats", len(activos))
        for _, chat_id, com_id in activos:
            sub_client = self.client.get_community_client(com_id)
            await self.recuperar_del_historial(sub_client, com_id, chat_id)

    async def recuperar_del_historial(self, sub_client, com_id, chat_id: str) -> int:
        """Atiende los mensajes recientes de un chat que no llegaron por el websocket. Los que ya
        se vieron se saltan. Devuelve cuántos atendió."""
        try:
            recientes = await api.historial(sub_client, com_id, chat_id, c.MENSAJES_A_RECUPERAR)
        except Exception as error:
            log.warning("No pude mirar el historial de %s: %s", chat_id, error)
            return 0
        limite = time.time() - c.ANTIGUEDAD_RECUPERABLE
        recuperados = 0
        #del más antiguo al más nuevo, para atenderlos en orden
        for datos in reversed(recientes):
            if datos.get("messageId") in self.ids_vistos:
                continue
            if datos.get("type", 0) != 0 or datos.get("mediaType", 0) != 0:
                continue
            escrito = leer_fecha_iso(datos.get("createdTime"))
            if escrito is None or escrito < limite:
                continue
            recuperados += 1
            mensaje = {**datos, "threadId": datos.get("threadId") or chat_id}
            await self.al_recibir_mensaje(Event({"ndcId": com_id, "chatMessage": mensaje}, self.client))
        if recuperados:
            log.info("Recuperados %s mensajes perdidos del historial de %s", recuperados, chat_id)
        return recuperados

    async def al_recibir_mensaje(self, event):
        if self.debe_ignorar(event):
            return
        await self.procesar_mensaje(event)
        #los logros se miran al final, cuando ya se ha respondido al mensaje
        await self.anunciar_logros(event, event.message.chatId, event.message.author)

    def _lanzar_tarea_imagen(self, corrutina) -> None:
        """Ejecuta revisión/clasificación de imágenes en segundo plano sin bloquear el websocket."""
        if len(self.tareas_imagenes) >= c.MAX_TAREAS_IMAGENES:
            corrutina.close()
            if self.turnos.toca("aviso_cola_imagenes", c.ESPERA_LIMITE_IMAGENES, time.time()):
                log.warning("Cola de imágenes llena (%s tareas); omito revisión de una imagen",
                            len(self.tareas_imagenes))
            return

        async def ejecutar():
            try:
                await corrutina
            except Exception:
                log.exception("Fallo inesperado procesando una imagen para moderación")

        tarea = asyncio.create_task(ejecutar())
        self.tareas_imagenes.add(tarea)
        tarea.add_done_callback(self.tareas_imagenes.discard)

    async def esperar_tareas_imagenes(self) -> None:
        """Espera a que terminen las tareas de moderación de imágenes en marcha (para las pruebas)."""
        while self.tareas_imagenes:
            await asyncio.gather(*list(self.tareas_imagenes))

    async def al_recibir_imagen(self, event):
        """Vigila ráfagas y, si se configura, clasifica imágenes en segundo plano sin conservar su contenido."""
        if self.debe_ignorar(event):
            return
        ajustes = self.ajustes.de(event.comId)
        vigilar_rafagas = ajustes.si("anti-raid-imagenes")
        clasificar = ajustes.si("anti-raid-imagenes-clasificar")
        if not vigilar_rafagas and not clasificar:
            return
        autor = event.message.author
        if c.es_staff(autor, self.config):
            return
        if not autor.userId:
            log.warning("Anti-raid de imágenes: llegó un mensaje sin ID de autor en %s", event.message.chatId)
            return
        com_id = str(event.comId)
        if autor.role is not None:
            if len(self.no_staff_imagenes) >= 2000:
                self.no_staff_imagenes.clear()
            self.no_staff_imagenes[(com_id, autor.userId)] = time.monotonic()
        if vigilar_rafagas:
            limite = int(ajustes.numero("anti-raid-imagenes-limite"))
            segundos = int(ajustes.numero("anti-raid-imagenes-segundos"))
            autores_minimos = int(ajustes.numero("anti-raid-imagenes-autores"))
            rafaga = self.vigilancia_raid_imagenes.contar(
                com_id, event.message.chatId, autor.userId, event.message.messageId,
                limite, segundos, autores_minimos)
            if rafaga is not None:
                self._lanzar_tarea_imagen(
                    self.revisar_raid_imagenes(event, *rafaga, limite, segundos, autores_minimos))
        if clasificar:
            self._lanzar_tarea_imagen(self.revisar_contenido_imagen(event, autor))

    async def procesar_mensaje(self, event):
        """Atiende un mensaje, por este orden (tests/amino/test_precedencia.py lo comprueba):

        1. se cuenta (estadísticas, nivel, borrados) y pasa por el automod y el AFK
        2. si hay una trivia en marcha y es una respuesta, se queda ahí
        3. si no es un comando: un movimiento de un juego en marcha o, si mencionan a Bigotes, su IA
        4. un comando que no existe: un tag del staff
        5. un comando
        """
        msg = event.message
        autor = msg.author
        await self.contar(event, msg, autor)
        await self.revisar_automod(event, msg, autor)
        ajustes = self.ajustes.de(event.comId)
        prefijo = ajustes.valor("prefijo")
        if (not ajustes.cambiado("prefijo") and self.colisiones_prefijo.respuesta_a_comando(
                event.comId, msg.chatId, msg.messageId, autor.userId, self.client.userId,
                msg.replyMessage, time.time())):
            nuevo = prefijos.siguiente(prefijo)
            ajustes.poner("prefijo", nuevo)
            await self.enviar(event.sub_client, msg.chatId,
                              textos.PREFIJO_AUTOMATICO.format(prefijo=nuevo))
            log.info("Posible choque de prefijo en %s; Bigotes cambia a %s", event.comId, nuevo)
            return
        #el comando con el prefijo de la comunidad (!config prefijo) pasa a «!»; con otro, es de
        #otro bot y no es para Bigotes (pero cuenta igual para la trivia o el ahorcado)
        contenido = prefijos.a_interno(msg.content, prefijo)
        separado = comandos.separar(contenido)
        if separado is not None:
            self.colisiones_prefijo.registrar(event.comId, msg.chatId, msg.messageId, autor.userId,
                                              msg.content, prefijo, time.time())
        await self.revisar_afk(event, msg, autor, separado)
        if await self.atender_trivia(event, msg, autor):
            return
        if separado is None:
            if msg.content and await self.atender_juegos(event, msg, autor):
                return
            await self.atender_mencion(event, msg, autor)
            return
        #los alias del tema de esta comunidad (!anillos es !esmeraldas en Sonic)
        separado = (temas.de(self.ajustes.de(event.comId)).comando(separado[0]), separado[1])
        if separado[0] not in comandos.COMANDOS:
            await self.atender_tag(event, msg, autor, separado[0])
            return
        inicio = time.perf_counter()
        try:
            await self.atender_comando(event, msg, autor, separado, contenido)
        finally:
            log.debug("Comando %s en %s: %.0f ms", separado[0], event.comId,
                      (time.perf_counter() - inicio) * 1000)

    async def contar(self, event, msg, autor) -> None:
        """Todo mensaje cuenta, sea lo que sea: estadísticas, actividad, nivel y registro de borrados."""
        self.db.registrar_mensaje(event.comId, autor.userId, autor.nickname)
        resumen.contar_mensaje(self.db, event.comId, autor.userId, autor.nickname)
        self.actividad.registrar(msg.chatId, autor.userId)
        #por si se corta el websocket: dónde se estaba hablando, para buscar lo perdido
        self.chats_recientes[msg.chatId] = (event.comId, time.time())
        if str(event.comId) not in self.comunidades:
            #así quien monta su Bigotes ve el ID que poner en BOT_COMUNIDAD_ID
            log.info("Trabajando en la comunidad %s", event.comId)
            self.comunidades.add(str(event.comId))
        if autor.level is None:
            asyncio.create_task(self._revisar_nivel_segundo_plano(event, autor))
        else:
            #con el nivel en el evento no hay consulta externa ni espera de red
            await self.revisar_nivel(event, autor)
        #lo recuerdo un rato por si lo borran (solo en memoria)
        self.registro_borrados.guardar(msg.chatId, msg.messageId,
                                  textos.nombre(autor.nickname), msg.content)
        #con !botlog, también en la base de datos unas horas
        self.guardar_en_botlog(event.comId, msg, autor)
        #para que las tarjetas salgan antes: la foto de quien escribe y la de Bigotes se van
        #descargando en segundo plano, y cuando alguien pida !perfil o !top ya están listas
        if self.ajustes.de(event.comId).si("tarjetas"):
            fotos.precargar(getattr(autor, "icon", None))
            asyncio.create_task(self.precargar_foto_bot(event.sub_client, event.comId))

    async def atender_trivia(self, event, msg, autor) -> bool:
        """Si hay una trivia en marcha y el mensaje es una respuesta. True si se ha quedado con él."""
        partida = self.trivia.activa(msg.chatId)
        if partida is None:
            return False
        resultado = self.trivia.responder(msg.chatId, autor.userId, msg.content)
        log.info("Trivia en %s: %s escribió %r (correcta: %s) -> %s", msg.chatId,
                 autor.nickname, msg.content, partida.letra_correcta, resultado)
        if resultado is True:
            if partida.tarea:
                partida.tarea.cancel()
            total = self.db.sumar_acierto_trivia(event.comId, autor.userId, autor.nickname)
            temporada.sumar(self.db, event.comId, autor.userId, autor.nickname, "trivia")
            await self.enviar(event.sub_client, msg.chatId, textos.TRIVIA_ACIERTO.format(
                nombre=textos.nombre(autor.nickname), letra=partida.letra_correcta.upper(),
                respuesta=partida.correcta, total=total), autor=(autor.userId, autor.nickname))
            return True
        if resultado is False:
            #aviso del fallo, para que se sepa que su respuesta contó
            await self.enviar(event.sub_client, msg.chatId, textos.TRIVIA_FALLO.format(
                nombre=textos.nombre(autor.nickname)), autor=(autor.userId, autor.nickname), replyId=msg.messageId)
            return True
        return False

    async def atender_juegos(self, event, msg, autor) -> bool:
        """Un movimiento de una partida, el blackjack, la encadenada, adivina el mob o una letra
        del ahorcado. True si algún juego se ha quedado con el mensaje."""
        respuesta_juego = comandos.mesa.jugar_mensaje(self.db, self.partidas, str(event.comId), msg.chatId,
                                                      autor.userId, msg.content, self.ajustes.de(event.comId).si("tarjetas"))
        if respuesta_juego is None:
            respuesta_juego = comandos.casino.jugar_blackjack(self.db, self.blackjack, str(event.comId), msg.chatId,
                                                              autor.userId, autor.nickname, msg.content)
        if respuesta_juego is None:
            respuesta_juego = comandos.juegos.jugar_encadenada(self.encadenadas, msg.chatId, autor.userId,
                                                               autor.nickname, msg.content)
        if respuesta_juego is None:
            respuesta_juego = comandos.coleccion.jugar_adivina(self.db, self.adivinanzas, msg.chatId, autor.userId,
                                                               autor.nickname, msg.content)
        if respuesta_juego is None:
            respuesta_juego = comandos.mesa.letra_ahorcado(self.ahorcados, msg.chatId, autor.nickname, msg.content)
        if respuesta_juego is not None:
            await self.contestar(event.sub_client, msg.chatId, respuesta_juego, autor=(autor.userId, autor.nickname))
            return True
        return False

    async def atender_mencion(self, event, msg, autor) -> None:
        """Si etiquetan o escriben el nombre de Bigotes, contesta. Gasta el anti-spam."""
        mencionado = self.client.userId in (msg.mentionUserIds or []) or ia_mod.menciona_a_bigotes(msg.content)
        #«@Bigotes prefijo»: con qué empiezan sus comandos aquí, aunque el staff lo haya cambiado
        if mencionado and "prefijo" in (msg.content or "").lower():
            prefijo = self.ajustes.de(event.comId).valor("prefijo")
            await self.enviar(event.sub_client, msg.chatId, textos.PREFIJO_AQUI.format(prefijo=prefijo),
                              replyId=msg.messageId)
            return
        if mencionado and self.ajustes.de(event.comId).si("ia") and msg.content:
            self.limite_comandos.espera = self.ajustes.numero("espera")
            if not self.limite_comandos.permitir(msg.chatId, autor.userId):
                return
            pregunta = ia_mod.limpiar_pregunta(msg.content, "Bigotes")
            if pregunta:
                await self.escribiendo(event.comId, msg.chatId)
                texto = await ia_mod.charlar(
                    self.db, self.ajustes.de(event.comId), self.cerebro, str(event.comId), msg.chatId, autor.userId, autor.nickname,
                    pregunta)
                if texto:
                    respuesta = f"{mencion(textos.nombre(autor.nickname))} {texto}"
                    await self.enviar(event.sub_client, msg.chatId, respuesta,
                                      replyId=msg.messageId, mentionUserIds=[autor.userId])

    async def atender_tag(self, event, msg, autor, nombre: str) -> None:
        """Un comando que no existe puede ser un tag del staff (!ip-server...)."""
        texto_tag = tags.obtener(self.db, str(event.comId), nombre)
        if texto_tag and self.limite_comandos.permitir(msg.chatId, autor.userId):
            #lo que escribió el staff va tal cual (solo centrado)
            await self.enviar(event.sub_client, msg.chatId, texto_tag, destacando=False)

    async def atender_comando(self, event, msg, autor, separado, contenido: str | None = None) -> None:
        """Un comando: anti-spam, quién es staff, el contexto y la respuesta."""
        #anti-spam: si el usuario acaba de usar un comando en este chat, no le contesto
        self.limite_comandos.espera = self.ajustes.numero("espera")
        if not self.limite_comandos.permitir(msg.chatId, autor.userId):
            return
        staff = c.es_staff(autor, self.config)
        #si el mensaje no trae el rol del autor, lo miro en su perfil (solo para comandos de staff)
        cmd = comandos.COMANDOS[separado[0]]
        if not staff and autor.role is None and (cmd.solo_staff or cmd.mira_staff):
            try:
                perfil = await event.sub_client.get_user_info(autor.userId)
                staff = c.es_staff(perfil, self.config)
            except Exception as error:
                log.warning("No pude ver el rol de %s: %s", autor.userId, error)
        ctx = self.crear_contexto(event, msg, autor, staff)
        #para los comandos que escriben en otro chat (como !unete, que saluda al entrar)
        ctx.enviar_a = lambda chat_id, texto, menciones=None: self.enviar(
            event.sub_client, chat_id, texto, mentionUserIds=menciones or None)
        ctx.respondido = self.respondido_de(msg)
        #para firmar las tarjetas con la foto de Bigotes (solo en los comandos que dibujan una)
        con_tarjeta = self.ajustes.de(event.comId).si("tarjetas") and (separado[0] in c.COMANDOS_CON_TARJETA or separado[0].startswith("top"))
        tarea_escribiendo = None
        if con_tarjeta or separado[0] in c.COMANDOS_LENTOS:
            #la señal de typing corre junto con las consultas que el comando ya necesita
            tarea_escribiendo = asyncio.create_task(self.escribiendo(event.comId, msg.chatId))
        if con_tarjeta:
            ctx.foto_bot = await self.foto_del_bot(event.sub_client, event.comId)
        #"!perfil Alex": el nick sin mención se busca y cuenta como si se le hubiera mencionado
        contenido = contenido or msg.content
        if cmd.persona and not ctx.menciones:
            encontrado = await personas.resolver(self.db, event.sub_client, event.comId, contenido)
            if encontrado is not None:
                contenido, user_id = encontrado
                ctx.menciones = [user_id]
        #comandos como !perfil necesitan el nivel y la reputación de AltAmino
        if comandos.COMANDOS[separado[0]].perfil_nativo:
            objetivo = comandos.objetivo_perfil(ctx.menciones, autor.userId)
            if objetivo != self.client.userId:
                ctx.perfil_nativo = await self.consultar_perfil(event.sub_client, objetivo)
        if tarea_escribiendo is not None:
            await tarea_escribiendo
        respuesta = comandos.responder(contenido, ctx)
        #los comandos que preguntan a AltAmino (como !top) hay que esperarlos
        if inspect.isawaitable(respuesta):
            respuesta = await respuesta
        if not respuesta:
            return
        self.estado["comandos_respondidos"] += 1
        await self.contestar(event.sub_client, msg.chatId, respuesta, msg.messageId,
                             autor=(autor.userId, autor.nickname))
        self.programar_finales(event.sub_client, msg.chatId)

    def crear_contexto(self, event, msg, autor, staff: bool) -> comandos.Contexto:
        """Todo lo que el comando necesita saber del mensaje y del bot."""
        return comandos.Contexto(
            args=[],
            autor_id=autor.userId,
            autor_nick=autor.nickname,
            com_id=str(event.comId),
            db=self.db,
            es_staff=staff,
            es_dueno=autor.userId in self.config.staff_ids,
            menciones=self.menciones_de(msg),
            bot_id=self.client.userId,
            encendido_desde=self.estado["encendido_desde"],
            comandos_respondidos=int(self.estado["comandos_respondidos"]),
            chat_id=msg.chatId,
            borrados=self.registro_borrados,
            trivia=self.trivia,
            encuestas=self.encuestas,
            sub_client=event.sub_client,
            tarjetas=self.ajustes.de(event.comId).si("tarjetas"),
            ajustes=self.ajustes.de(event.comId),
            tema=temas.de(self.ajustes.de(event.comId)),
            apagados=apagados.de(self.db, event.comId),
            apagados_chat=apagados.del_chat(self.db, event.comId, msg.chatId),
            propuestas=self.propuestas,
            partidas=self.partidas,
            ahorcados=self.ahorcados,
            blackjack=self.blackjack,
            encadenadas=self.encadenadas,
            adivinanzas=self.adivinanzas,
            salas=self.salas,
            ia=self.cerebro,
            actividad=self.actividad,
            cliente=self.client,
            apagar=self.apagar,
        )

    def programar_finales(self, sub_client, chat_id: str) -> None:
        """Si el comando ha empezado una trivia o una encuesta, programa su final por tiempo."""
        partida = self.trivia.activa(chat_id)
        if partida is not None and partida.tarea is None:
            partida.tarea = asyncio.create_task(self.fin_trivia(sub_client, chat_id, partida))
        #las encuestas también se cierran solas al acabar el tiempo
        encuesta = self.encuestas.activa(chat_id)
        if encuesta is not None and encuesta.tarea is None:
            encuesta.tarea = asyncio.create_task(self.fin_encuesta(sub_client, chat_id, encuesta))


    async def fin_encuesta(self, sub_client, chat_id: str, encuesta) -> None:
        await asyncio.sleep(c.DURACION_ENCUESTA)
        if self.encuestas.cerrar(chat_id, encuesta, cancelar_tarea=False):
            await self.enviar(sub_client, chat_id, textos.resultados(
                encuesta.pregunta, encuesta.opciones, encuesta.recuento(), final=True))

    async def fin_trivia(self, sub_client, chat_id: str, partida) -> None:
        await asyncio.sleep(c.TIEMPO_TRIVIA)
        if self.trivia.terminar(chat_id, partida):
            await self.enviar(sub_client, chat_id, textos.TRIVIA_TIEMPO.format(
                letra=partida.letra_correcta.upper(), respuesta=partida.correcta))
