"""El automod, el anti-raid y el registro de mensajes borrados (!botlog)."""

import asyncio
import hashlib
import logging
import time

from bot import textos
from bot.amino import api, fotos
from bot.amino.eventos import constantes as c
from bot.amino.eventos.envio import Envio
from bot.funciones.moderacion import botlog
from bot.funciones.moderacion import moderacion as moderacion_mod
from bot.nucleo import tiempo

log = logging.getLogger("bot")


def _sin_permiso_moderacion(error: Exception) -> bool:
    texto = f"{type(error).__name__} {error}".lower()
    return any(p in texto for p in ("actionnotallowed", "forbidden", "permission", "no access", "403"))


class Moderacion(Envio):
    """El automod, el anti-raid y !botlog. Es una parte de Bigotes (bot/amino/eventos/bigotes.py)."""

    def guardar_en_botlog(self, com_id, msg, autor) -> None:
        """Con !botlog encendido, cada mensaje con texto se guarda unas horas por si lo borran."""
        if self.ajustes.de(com_id).si("botlog"):
            botlog.guardar(self.db, com_id, msg.chatId, msg.messageId, autor.userId,
                           textos.nombre(autor.nickname), msg.content, self.db.ahora())

    async def revisar_botlog(self) -> None:
        """Cada pocos minutos, en las comunidades con !botlog: borra lo caducado, mira el historial
        de los chats con mensajes guardados y avisa en el registro de los borrados. Con !botlog
        apagado, se asegura de que no quede nada guardado."""
        ahora = time.time()
        for com_id in list(self.comunidades):
            ajustes = self.ajustes.de(com_id)
            if not ajustes.si("botlog"):
                if com_id not in self.botlog_vacio:
                    botlog.borrar_todo(self.db, com_id)
                    self.botlog_vacio.add(com_id)
                continue
            self.botlog_vacio.discard(com_id)
            if ahora - self.ultima_revision_botlog.get(com_id, 0) < c.INTERVALO_BOTLOG:
                continue
            self.ultima_revision_botlog[com_id] = ahora
            sub_client = self.client.get_community_client(int(com_id))
            momento = self.db.ahora()
            horas = botlog.horas(ajustes.valor("botlog-horas"))
            botlog.limpiar(self.db, com_id, horas, momento)
            await self.borrar_avisos_caducados(sub_client, com_id, horas, momento)
            await self.buscar_borrados(sub_client, com_id, momento)
            await self.avisar_borrados(sub_client, com_id)

    async def borrar_avisos_caducados(self, sub_client, com_id, horas: int, momento: int) -> None:
        """Los avisos del registro que ya pasaron las horas se borran también del chat. Si no se
        puede (ya no existe, o AltAmino falla), se olvida igual: no se guarda nada para siempre."""
        for chat_id, message_id in botlog.avisos_caducados(self.db, com_id, horas, momento):
            try:
                await api.borrar_mensaje_propio(sub_client, com_id, chat_id, message_id)
            except Exception as error:
                log.debug("Botlog: no pude borrar el aviso %s: %s", message_id, error)
            botlog.olvidar_aviso(self.db, com_id, message_id)

    async def buscar_borrados(self, sub_client, com_id, momento: int) -> None:
        chats = botlog.chats_a_revisar(self.db, com_id)
        if not chats:
            return
        try:
            vigilados = {chat["threadId"] for chat in await api.chats_del_bot(sub_client, com_id, botlog.TIPOS_CHAT)}
        except Exception as error:
            log.warning("Botlog: no pude ver mis chats en %s: %s", com_id, error)
            return
        #lo de los chats privados (o de los que ya no estoy) no se guarda
        botlog.olvidar_chats(self.db, com_id, [chat_id for chat_id in chats if chat_id not in vigilados])
        for chat_id in chats:
            if chat_id not in vigilados:
                continue
            try:
                mensajes = await api.historial(sub_client, com_id, chat_id, botlog.MENSAJES_HISTORIAL)
            except Exception as error:
                log.debug("Botlog: no pude leer el historial de %s: %s", chat_id, error)
                continue
            nuevos = botlog.revisar_historial(self.db, com_id, chat_id, mensajes, momento)
            if nuevos:
                log.info("Botlog: %s mensajes borrados en %s", len(nuevos), chat_id)

    async def avisar_borrados(self, sub_client, com_id) -> None:
        """Manda al chat del registro los borrados que aún no se han contado (unos pocos cada vez)."""
        registro = moderacion_mod.chat_modlog(self.db, com_id)
        if not registro:
            return
        borrados = botlog.sin_avisar(self.db, com_id, botlog.POR_AVISO + 1)
        if not borrados:
            return
        quedan = botlog.cuantos_sin_avisar(self.db, com_id) - botlog.POR_AVISO
        borrados = borrados[:botlog.POR_AVISO]
        filas = [(tiempo.fecha(b.enviado, "%H:%M"), b.autor, await self.titulo_de_chat(sub_client, b.chat_id),
                  b.por_moderacion, b.texto) for b in borrados]
        try:
            enviados = await self.enviar(sub_client, registro, textos.aviso_borrados(filas, max(quedan, 0)))
        except Exception as error:
            log.warning("Botlog: no pude avisar en el registro de %s: %s", com_id, error)
            return
        botlog.marcar_avisados(self.db, com_id, borrados)
        botlog.apuntar_avisos(self.db, com_id, registro, enviados or [], self.db.ahora())

    async def titulo_de_chat(self, sub_client, chat_id: str) -> str:
        if chat_id not in self.titulos_chat:
            try:
                chat = await sub_client.get_chat(chat_id)
                self.titulos_chat[chat_id] = getattr(chat, "title", None) or "un chat"
            except Exception:
                return "un chat"
        return self.titulos_chat[chat_id]

    async def revisar_raid(self, sub_client, com_id, nuevos: int) -> None:
        """Si entra demasiada gente nueva en poco tiempo, avisa al staff (y, si está encendido,
        pone los chats públicos en solo lectura unos minutos)."""
        cuantos = self.vigilancia_raid.contar(com_id, nuevos, int(self.ajustes.de(com_id).numero("anti-raid-limite")))
        if cuantos is None:
            return
        log.warning("Anti-raid: %s personas nuevas en %s", cuantos, com_id)
        moderacion_mod.apuntar(self.db, com_id, "-", None, moderacion_mod.RAID, f"{cuantos} personas nuevas")
        silenciados = 0
        minutos = int(self.ajustes.de(com_id).numero("anti-raid-minutos")) or 10
        if self.ajustes.de(com_id).si("anti-raid-silencio"):
            silenciados = await self.silenciar_chats(sub_client, com_id, minutos)
        modlog = moderacion_mod.chat_modlog(self.db, com_id)
        if modlog:
            try:
                await self.enviar(sub_client, modlog, textos.aviso_raid(cuantos, moderacion_mod.RAID_VENTANA // 60,
                                                                   silenciados, minutos))
            except Exception as error:
                log.warning("No pude avisar al staff del anti-raid: %s", error)

    async def silenciar_chats(self, sub_client, com_id, minutos: int) -> int:
        """Pone en solo lectura los chats públicos más activos (menos el del staff). Devuelve en
        cuántos lo consiguió. El vigilante los abre otra vez al pasar los minutos (se guardan en
        la base de datos, así un reinicio no deja ningún chat cerrado)."""
        try:
            chats = moderacion_mod.chats_para_silenciar(await api.chats_del_bot(sub_client, com_id),
                                                         self.client.userId)
        except Exception as error:
            log.warning("Anti-raid: no pude ver mis chats: %s", error)
            return 0
        modlog = moderacion_mod.chat_modlog(self.db, com_id)
        hasta = time.time() + minutos * 60
        hechos = 0
        for chat_id in chats:
            if chat_id == modlog:
                continue
            try:
                await self.enviar(sub_client, chat_id, textos.SILENCIO_RAID)
                await api.solo_lectura(sub_client, com_id, chat_id, True)
                moderacion_mod.silenciar(self.db, com_id, chat_id, hasta)
                hechos += 1
            except Exception as error:
                log.warning("Anti-raid: no pude poner en solo lectura %s: %s", chat_id, error)
            await asyncio.sleep(c.PAUSA_SILENCIO)
        log.warning("Anti-raid: %s chats en solo lectura %s minutos", hechos, minutos)
        return hechos

    async def silenciar_chat_por_imagenes(self, sub_client, com_id, chat_id: str, minutos: int) -> bool:
        """Pone en solo lectura el chat afectado, si es público y Bigotes puede cerrarlo."""
        if chat_id == moderacion_mod.chat_modlog(self.db, com_id):
            return False
        try:
            chat = await api.datos_chat(sub_client, com_id, chat_id)
        except Exception as error:
            log.warning("Anti-raid de imágenes: no pude consultar el chat %s: %s", chat_id, error)
            return False
        if chat.get("type") != api.CHAT_PUBLICO or not moderacion_mod.puede_cerrar(chat, self.client.userId):
            return False
        if (chat.get("extensions") or {}).get("viewOnly"):
            return False
        try:
            await api.solo_lectura(sub_client, com_id, chat_id, True)
        except Exception as error:
            log.warning("Anti-raid de imágenes: no pude poner en solo lectura %s: %s", chat_id, error)
            return False
        moderacion_mod.silenciar(self.db, com_id, chat_id, time.time() + minutos * 60)
        try:
            await self.enviar(sub_client, chat_id, textos.SILENCIO_RAID_IMAGENES)
        except Exception as error:
            log.warning("Anti-raid de imágenes: no pude avisar en %s: %s", chat_id, error)
        return True

    async def revisar_contenido_imagen(self, event, autor) -> None:
        """Clasifica una imagen, aplica solo la acción optativa y muy conservadora configurada."""
        async with self.cupo_imagenes:
            contenido = await fotos.descargar_imagen_moderacion(event.message.mediaValue)
            if contenido is None:
                return
            resultado = await self.clasificador_imagenes.clasificar(contenido)
        if resultado is None:
            return
        #de la imagen solo hace falta su huella (para el ban): no se guarda mientras se modera
        huella = hashlib.sha256(contenido).hexdigest()
        del contenido
        com_id = str(event.comId)
        chat_id = event.message.chatId
        ajustes = self.ajustes.de(com_id)
        accion = ajustes.valor("anti-raid-imagenes-accion")
        umbrales = {"borrar": 0.8, "advertir": 0.9, "strike": 0.97,
                    "expulsar": 0.995, "banear": 0.999}
        umbral = umbrales.get(accion, 1.0)

        #si el evento no traía rol, comprueba si es staff antes de apuntar o avisar;
        #para cualquier castigo automático reconfirma siempre el perfil actual
        perfil = None
        if autor.role is None or accion != "avisar":
            perfil = await self.consultar_perfil(event.sub_client, autor.userId)
            if perfil is not None:
                if c.es_staff(perfil, self.config):
                    return
                if len(self.no_staff_imagenes) >= 2000:
                    self.no_staff_imagenes.clear()
                self.no_staff_imagenes[(com_id, autor.userId)] = time.monotonic()

        motivo = f"{resultado.etiqueta} ({resultado.confianza:.0%}); mensaje {event.message.messageId or 'sin ID'}"
        accion_realizada = "solo aviso"
        confirmaciones = 0
        if accion == "banear":
            confirmaciones = self.vigilancia_raid_imagenes.confirmar_imagen_nsfw(
                com_id, autor.userId, event.message.messageId, resultado.confianza,
                huella, umbral)
        listo = resultado.confianza >= umbral and (accion != "banear" or confirmaciones >= 2)

        if accion != "avisar":
            if not event.message.messageId:
                log.warning("No apliqué acción automática a %s: el mensaje no traía ID", autor.userId)
                accion_realizada = "sin acción automática; el mensaje no traía ID"
            elif perfil is None:
                log.warning("No apliqué acción automática a %s: rol desconocido", autor.userId)
                accion_realizada = "sin acción automática; no pude verificar el rol del autor"
            else:
                borrado_ok = False
                try:
                    await api.borrar_mensaje(event.sub_client, com_id, chat_id, event.message.messageId,
                                             "Imagen clasificada como " + resultado.etiqueta)
                    borrado_ok = True
                except Exception as error:
                    log.warning("No pude borrar la imagen de %s: %s", autor.userId, error)

                if accion == "borrar":
                    accion_realizada = (
                        "mensaje borrado" if borrado_ok
                        else "no pude borrar el mensaje (¿sigo siendo curador?)"
                    )
                elif not listo:
                    prefijo = "mensaje borrado; " if borrado_ok else "no pude borrar el mensaje; "
                    if accion == "banear":
                        accion_realizada = (
                            f"{prefijo}sin castigo automático; evidencia de ban {confirmaciones}/2 "
                            "imágenes distintas con confianza ≥99,9% en 15 min"
                        )
                    else:
                        accion_realizada = (
                            f"{prefijo}solo aviso adicional (por debajo del umbral de {accion})"
                        )
                else:
                    motivo_accion = f"Bigotes: imagen {resultado.etiqueta} ({resultado.confianza:.0%})"
                    prefijo = "mensaje borrado; " if borrado_ok else "no pude borrar el mensaje; "
                    if accion == "banear":
                        try:
                            await event.sub_client.ban_user(autor.userId)
                            accion_realizada = f"{prefijo}cuenta baneada de la comunidad"
                        except Exception as error:
                            log.warning("No pude banear a %s en %s: %s", autor.userId, com_id, error)
                            accion_realizada = f"{prefijo}no se pudo completar el ban; requiere revisión del staff"
                    elif accion == "expulsar":
                        try:
                            await event.sub_client.kick(autor.userId, chat_id, True)
                            accion_realizada = f"{prefijo}expulsado del chat"
                        except Exception as error:
                            log.warning("No pude expulsar a %s de %s: %s", autor.userId, chat_id, error)
                            accion_realizada = f"{prefijo}no se pudo completar la expulsión; requiere revisión del staff"
                    elif accion == "strike":
                        try:
                            await event.sub_client.strike(autor.userId, time=1, title="Imagen explícita",
                                                          reason=motivo_accion)
                            accion_realizada = f"{prefijo}strike comunitario de 1 hora"
                        except Exception as error:
                            log.warning("No pude aplicar strike a %s en %s: %s", autor.userId, com_id, error)
                            accion_realizada = f"{prefijo}no se pudo completar el strike; requiere revisión del staff"
                    elif accion == "advertir":
                        try:
                            await event.sub_client.warn(autor.userId, reason=motivo_accion)
                            accion_realizada = f"{prefijo}advertencia comunitaria"
                        except Exception as error:
                            log.warning("No pude advertir a %s en %s: %s", autor.userId, com_id, error)
                            accion_realizada = f"{prefijo}no se pudo completar la advertencia; requiere revisión del staff"
        moderacion_mod.apuntar(self.db, com_id, autor.userId, autor.nickname, moderacion_mod.IMAGEN,
                               f"{motivo}; acción: {accion_realizada}", chat_id=chat_id)
        modlog = moderacion_mod.chat_modlog(self.db, com_id)
        if not modlog:
            log.warning("Clasificación de imágenes en %s: configura !modlog aquí para avisar al staff", com_id)
            return
        chat = await self.titulo_de_chat(event.sub_client, chat_id)
        try:
            await self.enviar(
                event.sub_client, modlog,
                textos.aviso_imagen_clasificada(
                    textos.nombre(autor.nickname), chat, event.message.messageId, resultado, accion_realizada))
        except Exception as error:
            log.warning("No pude avisar al staff de una imagen clasificada en %s: %s", chat_id, error)

    async def revisar_raid_imagenes(self, event, cuantos: int, autores: int, message_ids: list[str],
                                    autores_ids: list[str], limite: int, segundos: int,
                                    autores_minimos: int) -> None:
        """Alerta de una ráfaga de imágenes; borrar y pausar son optativos y configurables."""
        com_id = str(event.comId)
        chat_id = event.message.chatId
        ahora = time.monotonic()
        staff_detectado: set[str] = set()
        for uid in autores_ids:
            visto = self.no_staff_imagenes.get((com_id, uid))
            if visto is not None and ahora - visto < moderacion_mod.ESPERA_AVISO:
                continue
            perfil = await self.consultar_perfil(event.sub_client, uid)
            if perfil is not None:
                if c.es_staff(perfil, self.config):
                    staff_detectado.add(uid)
                else:
                    if len(self.no_staff_imagenes) >= 2000:
                        self.no_staff_imagenes.clear()
                    self.no_staff_imagenes[(com_id, uid)] = ahora
        if staff_detectado:
            revisada = self.vigilancia_raid_imagenes.quitar_autores(
                com_id, chat_id, staff_detectado, limite, segundos, autores_minimos)
            if revisada is None:
                return
            cuantos, autores, message_ids, autores_ids = revisada
        ajustes = self.ajustes.de(com_id)
        uids = ", ".join(autores_ids[:10])
        if len(autores_ids) > 10:
            uids += f" y {len(autores_ids) - 10} más"
        motivo = f"{cuantos} imágenes de {autores} cuentas en {segundos} s (UID: {uids})"
        moderacion_mod.apuntar(self.db, com_id, "-", None, moderacion_mod.RAID, motivo, chat_id=chat_id)
        silenciado = False
        minutos = int(ajustes.numero("anti-raid-minutos")) or 10
        if ajustes.si("anti-raid-silencio"):
            silenciado = await self.silenciar_chat_por_imagenes(
                event.sub_client, com_id, chat_id, minutos)
        borrados = 0
        if ajustes.si("anti-raid-imagenes-borrar"):
            for message_id in message_ids[-moderacion_mod.RAID_IMAGENES_MAX_BORRADO:]:
                try:
                    await api.borrar_mensaje(
                        event.sub_client, com_id, chat_id, message_id,
                        "Ráfaga de imágenes: revisión automática de Bigotes")
                    borrados += 1
                except Exception as error:
                    log.warning("Anti-raid de imágenes: no pude borrar %s en %s: %s",
                                message_id, chat_id, error)
                    if _sin_permiso_moderacion(error):
                        break
        log.warning("Anti-raid de imágenes en %s: %s; pausa=%s; borrados=%s",
                    chat_id, motivo, silenciado, borrados)
        modlog = moderacion_mod.chat_modlog(self.db, com_id)
        if not modlog:
            log.warning("Anti-raid de imágenes en %s: configura !modlog aquí para avisar al staff", com_id)
            return
        try:
            chat = await api.datos_chat(event.sub_client, com_id, chat_id)
            titulo = chat.get("title") or "un chat"
        except Exception as error:
            log.warning("Anti-raid de imágenes: no pude obtener el nombre del chat %s: %s", chat_id, error)
            titulo = "un chat"
        try:
            await self.enviar(
                event.sub_client, modlog,
                textos.aviso_raid_imagenes(cuantos, autores, autores_ids, segundos, titulo,
                                           borrados, silenciado, minutos if silenciado else 0))
        except Exception as error:
            log.warning("No pude avisar al staff del anti-raid de imágenes: %s", error)

    async def abrir_chats_silenciados(self) -> None:
        """Quita la solo lectura de los chats cerrados por un raid cuando pasa su tiempo."""
        for com_id, chat_id in moderacion_mod.silencios_vencidos(self.db, time.time()):
            sub_client = self.client.get_community_client(int(com_id))
            try:
                await api.solo_lectura(sub_client, com_id, chat_id, False)
            except Exception as error:
                log.warning("Anti-raid: no pude abrir otra vez %s: %s", chat_id, error)
                continue
            moderacion_mod.quitar_silencio(self.db, com_id, chat_id)
            try:
                await self.enviar(sub_client, chat_id, textos.FIN_SILENCIO)
            except Exception as error:
                log.debug("No pude avisar de que %s está abierto: %s", chat_id, error)

    async def revisar_automod(self, event, msg, autor) -> None:
        """El automod: si el mensaje parece saltarse alguna norma, avisa al staff en el chat de
        !modlog (y, si está encendido, se lo recuerda a quien escribió). Si Bigotes es curador y
        está encendido, además borra el mensaje y saca del chat a las cuentas nuevas que hacen
        spam. Nunca toca al staff."""
        if not self.ajustes.de(event.comId).si("automod") or c.es_staff(autor, self.config):
            return
        com_id = str(event.comId)
        activos = {f for f in moderacion_mod.FILTROS if self.ajustes.de(com_id).si(f"automod-{f}")}
        faltas = moderacion_mod.revisar(
            msg.content or "", len(msg.mentionUserIds or []), activos,
            moderacion_mod.palabras_prohibidas(self.db, com_id) if moderacion_mod.PALABRAS in activos else [],
            moderacion_mod.sitios_permitidos(self.db, com_id) if moderacion_mod.ENLACES in activos else [])
        if moderacion_mod.FLOOD in activos:
            flood = self.vigilancia_flood.revisar(msg.chatId, autor.userId, msg.content or "")
            if flood is not None:
                faltas.append(flood)
        if not faltas:
            return
        #el mensaje no siempre trae el rol: antes de hacer nada, se mira si es staff
        perfil = None
        if autor.role is None:
            perfil = await self.consultar_perfil(event.sub_client, autor.userId)
            if perfil is not None and c.es_staff(perfil, self.config):
                return
        nombre = textos.nombre(autor.nickname)
        motivo = ", ".join(textos.NOMBRES_FILTRO.get(f.filtro, f.filtro) for f in faltas)
        acciones = []
        if self.ajustes.de(com_id).si("automod-borrar") and moderacion_mod.hay_que_borrar(faltas) and msg.messageId:
            try:
                await api.borrar_mensaje(event.sub_client, com_id, msg.chatId, msg.messageId,
                                         textos.MOTIVO_BORRADO.format(motivo=motivo))
                acciones.append(textos.BORRADO)
            except Exception as error:
                log.warning("Automod: no pude borrar el mensaje de %s: %s", nombre, error)
                acciones.append(textos.NO_PUDE_BORRAR)
        if (self.ajustes.de(com_id).si("automod-expulsar") and moderacion_mod.hay_que_expulsar(faltas)
                and self.expulsiones.permitir(msg.chatId, autor.userId)):
            if perfil is None:
                perfil = await self.consultar_perfil(event.sub_client, autor.userId)
            if perfil is not None and moderacion_mod.es_cuenta_nueva(getattr(perfil, "createdTime", None),
                                                                     time.time()):
                try:
                    await event.sub_client.kick(autor.userId, msg.chatId, True)
                    acciones.append(textos.EXPULSADO)
                    log.info("Automod: saqué del chat %s a la cuenta nueva %s", msg.chatId, nombre)
                except Exception as error:
                    log.warning("Automod: no pude sacar del chat a %s: %s", nombre, error)
                    acciones.append(textos.NO_PUDE_EXPULSAR)
        #de lo mismo, como mucho un aviso cada pocos minutos por persona (el mensaje se borra igual)
        nuevas = [f for f in faltas if self.avisos_automod.permitir(com_id, autor.userId, f.filtro)]
        if not nuevas and textos.EXPULSADO not in acciones:
            return
        for falta in nuevas:
            moderacion_mod.apuntar(self.db, com_id, autor.userId, autor.nickname, moderacion_mod.AUTOMOD,
                                   textos.NOMBRES_FILTRO.get(falta.filtro, falta.filtro)
                                   + (f": {falta.detalle}" if falta.detalle else ""),
                                   msg.content, chat_id=msg.chatId)
        log.info("Automod: %s en %s (%s)%s", nombre, msg.chatId, ", ".join(f.filtro for f in faltas),
                 f" -> {', '.join(acciones)}" if acciones else "")
        modlog = moderacion_mod.chat_modlog(self.db, com_id)
        if modlog:
            try:
                chat = await event.sub_client.get_chat(msg.chatId)
                titulo = getattr(chat, "title", None) or "un chat privado"
            except Exception:
                titulo = "un chat"
            try:
                await self.enviar(event.sub_client, modlog, textos.aviso_automod(
                    nombre, titulo, [(f.filtro, f.detalle) for f in nuevas or faltas], msg.content, acciones))
            except Exception as error:
                log.warning("No pude avisar al staff del automod: %s", error)
        if self.ajustes.de(com_id).si("automod-recordar") and nuevas:
            #si el mensaje ya está borrado, no se le puede responder
            try:
                await self.enviar(event.sub_client, msg.chatId,
                             textos.RECORDATORIOS[nuevas[0].filtro].format(nombre=nombre),
                             replyId=None if textos.BORRADO in acciones else msg.messageId)
            except Exception as error:
                log.warning("No pude recordarle la norma a %s: %s", nombre, error)
