"""Quien entra y sale de los chats y de la comunidad, las invitaciones, los borrados y los avisos de AltAmino."""

import logging
import random
import time

from bot import comandos, textos
from bot.amino import api
from bot.amino.eventos import constantes as c
from bot.amino.eventos.mensajes import Mensajes
from bot.funciones.comunidad import bienvenidas as bienvenidas_mod
from bot.funciones.comunidad import equipo
from bot.funciones.moderacion import botlog

log = logging.getLogger("bot")


class Miembros(Mensajes):
    """Quien entra y sale de los chats y de la comunidad, las invitaciones, los borrados y los avisos de AltAmino. Es una parte de Bigotes (bot/amino/eventos/bigotes.py)."""

    async def revisar_bienvenidas(self) -> None:
        """Da la bienvenida en el muro a quien ha entrado en la comunidad desde la última vez. De
        paso cuenta la gente nueva para el anti-raid."""
        ahora = time.time()
        for com_id in list(self.comunidades):
            ajustes = self.ajustes.de(com_id)
            dar_bienvenida, anti_raid = ajustes.si("bienvenida-muro"), ajustes.si("anti-raid")
            if not dar_bienvenida and not anti_raid:
                continue
            if not self.turnos.toca(("bienvenidas", com_id), c.INTERVALO_BIENVENIDAS, ahora):
                continue
            sub_client = self.client.get_community_client(int(com_id))
            #de paso, el staff queda consultado de antemano: así la bienvenida del chat no espera
            await equipo.actual(sub_client, com_id)
            perfiles = await api.miembros(sub_client, com_id, "recent", bienvenidas_mod.CANTIDAD)
            nuevos = 0
            if self.db.comunidad_vista(com_id):
                nuevos = len(self.db.miembros_no_vistos(
                    com_id, [p["uid"] for p in perfiles if p.get("uid") and p["uid"] != self.client.userId]))
            saludar = bienvenidas_mod.a_quien_saludar(self.db, com_id, perfiles, self.client.userId, ahora)
            if anti_raid:
                await self.revisar_raid(sub_client, com_id, nuevos)
            if not dar_bienvenida:
                continue
            for user_id, nick in saludar:
                if await self.ya_le_di_la_bienvenida(sub_client, com_id, user_id):
                    log.info("No repito la bienvenida en el muro de %s: ya está", textos.nombre(nick))
                    continue
                try:
                    texto = await bienvenidas_mod.mensaje(self.db, self.ajustes, sub_client, com_id, nick, en_muro=True)
                    texto = self.dar_formato(texto, com_id=com_id)
                    await api.comentar_en_muro(sub_client, com_id, user_id, texto)
                    log.info("Bienvenida en el muro de %s", textos.nombre(nick))
                except Exception as error:
                    log.warning("No pude dar la bienvenida en el muro de %s: %s", user_id, error)

    async def ya_le_di_la_bienvenida(self, sub_client, com_id, user_id: str) -> bool:
        """Si Bigotes ya comentó en el muro de esa persona. Si no se puede mirar, se da la
        bienvenida igual (como antes)."""
        try:
            comentarios = await api.comentarios_del_muro(sub_client, com_id, user_id)
        except Exception as error:
            log.warning("No pude mirar el muro de %s antes de saludar: %s", user_id, error)
            return False
        return bienvenidas_mod.ya_saludado(comentarios, self.client.userId)

    def al_borrarse(self, por_moderacion: bool):
        async def manejador(event):
            if not self.config.atiende(event.comId):
                return
            msg = event.message
            message_id = msg.messageId or (msg.data or {}).get("deletedMessageId")
            encontrado = self.registro_borrados.marcar_borrado(msg.chatId, message_id, por_moderacion)
            if self.ajustes.de(event.comId).si("botlog"):
                botlog.marcar(self.db, event.comId, msg.chatId, message_id, por_moderacion, self.db.ahora())
            #para depurar !borrados: qué ID llega y si coincide con un mensaje que vi
            log.info("Borrado en %s: tipo %s, id %s, lo tenía guardado: %s, campos: %s",
                     msg.chatId, msg.type, message_id, encontrado, sorted((msg.data or {}).keys()))
        return manejador

    async def al_entrar_alguien(self, event):
        if self.debe_ignorar(event) or not self.ajustes.de(event.comId).si("bienvenida-chat"):
            return
        if not self.limite_bienvenidas.permitir(event.message.chatId, event.message.author.userId):
            return
        texto = await bienvenidas_mod.mensaje(self.db, self.ajustes, event.sub_client, event.comId,
                                              event.message.author.nickname, en_muro=False)
        await self.enviar(event.sub_client, event.message.chatId, texto,
                          autor=(event.message.author.userId, event.message.author.nickname))

    async def al_recibir_propina(self, event):
        """Alguien da monedas al chat: Bigotes le da las gracias (!config gracias-propinas)."""
        if self.debe_ignorar(event) or not self.ajustes.de(event.comId).si("gracias-propinas"):
            return
        autor = event.message.author
        if not self.limite_propinas.permitir(event.message.chatId, autor.userId):
            return
        monedas = event.message.tippingCoins
        texto = textos.gracias_propina(textos.nombre(autor.nickname), monedas if isinstance(monedas, (int, float)) else None,
                                       random.choice(textos.GRACIAS_PROPINA))
        await self.enviar(event.sub_client, event.message.chatId, texto, autor=(autor.userId, autor.nickname))

    def apuntar_aviso(self, tipo: str):
        async def manejador(event):
            if tipo not in self.avisos_vistos:
                self.avisos_vistos.add(tipo)
                log.info("AltAmino manda avisos de tipo %s (comunidad %s)", tipo, event.comId)
        return manejador

    async def al_ser_invitado(self, event):
        """Si alguien invita a Bigotes a un chat desde la app, entra solo y saluda: en chats
        privados, de grupo o públicos de su comunidad (los privados no cuentan para el máximo)."""
        aviso = event.payload
        chat_id = aviso.chatId
        if not chat_id or event.sub_client is None:
            return
        if not self.config.atiende(event.comId):
            return
        quien = aviso.nickname or aviso.author.nickname
        #!config invitaciones: todos, solo el staff (líderes y curadores) o nadie
        modo = self.ajustes.de(event.comId).valor("invitaciones")
        es_del_staff = c.es_staff(aviso.author, self.config) or aviso.uid in self.config.staff_ids
        if modo == "nadie" or (modo == "staff" and not es_del_staff):
            log.info("No entro en el chat al que me invitó %s: aquí solo %s", textos.nombre(quien) if quien else "alguien",
                     "el staff puede invitarme" if modo == "staff" else "no acepto invitaciones")
            return
        fallo, titulo, tipo = await comandos.comunidad.entrar_en_chat(
            event.sub_client, event.comId, chat_id, comandos.comunidad.TIPOS_INVITACION)
        if fallo:
            log.info("Invitación al chat «%s» sin aceptar: %s", titulo, fallo)
            return
        if tipo == comandos.comunidad.CHAT_PRIVADO:
            log.info("Chat privado nuevo con %s", textos.nombre(quien) if quien else "alguien")
            saludo = textos.SALUDO_PRIVADO.format(nombre=f", {textos.nombre(quien)}" if quien else "")
        elif tipo == comandos.comunidad.CHAT_GRUPO:
            log.info("Me invitaron al grupo privado «%s»%s", titulo, f" ({textos.nombre(quien)})" if quien else "")
            gracias = textos.GRACIAS_GRUPO.format(nombre=textos.nombre(quien)) if quien else ""
            saludo = textos.SALUDO_GRUPO.format(gracias=gracias)
        else:
            log.info("Me invitaron al chat público «%s» y he entrado", titulo)
            saludo = (textos.SALUDO_INVITADO.format(nombre=textos.nombre(quien)) if quien
                      else textos.SALUDO_INVITADO_SIN_NOMBRE)
        await self.enviar(event.sub_client, chat_id, saludo)

    async def al_salir_alguien(self, event):
        if not self.ajustes.de(event.comId).si("despedida") or self.debe_ignorar(event):
            return
        if not self.limite_despedidas.permitir(event.message.chatId, event.message.author.userId):
            return
        await self.enviar(event.sub_client, event.message.chatId,
                          bienvenidas_mod.despedida(self.db, event.comId, event.message.author.nickname))

    async def al_fallar(self, error, event):
        log.error("%s: %s", type(error).__name__, error)
