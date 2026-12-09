"""Las tareas que se repiten cada pocos segundos o minutos: sorteos, recordatorios, cumpleaños, eventos, jefes...."""

import asyncio
import logging
import os
import time

from bot import comandos, textos
from bot import version as version_bot
from bot.amino import api
from bot.amino.eventos import constantes as c
from bot.amino.eventos.cuenta import Cuenta
from bot.amino.eventos.miembros import Miembros
from bot.funciones.clanes import clanes as clanes_mod
from bot.funciones.comunidad import cumpleanos
from bot.funciones.cuenta import blog as blog_mod
from bot.funciones.eventos import agenda, curiosidades, resumen
from bot.funciones.eventos import retos as retos_mod
from bot.funciones.eventos import sorteos as sorteos_mod
from bot.funciones.jefes import jefes as jefes_mod
from bot.funciones.juegos import externo
from bot.funciones.staff import apagados
from bot.funciones.staff import textos as textos_staff
from bot.funciones.temporada import temporada
from bot.nucleo import copias, limpieza, temas, tiempo

log = logging.getLogger("bot")


class Vigilante(Miembros, Cuenta):
    """Las tareas que se repiten cada pocos segundos o minutos: sorteos, recordatorios, cumpleaños, eventos, jefes.... Es una parte de Bigotes (bot/amino/eventos/bigotes.py)."""

    async def revisar_sorteos(self) -> None:
        """Sortea los que ya han terminado y anuncia a los ganadores en su chat."""
        for sorteo in self.db.sorteos_vencidos(int(time.time())):
            resultado = sorteos_mod.resolver(self.db, sorteo)
            if resultado is None:
                continue
            respuesta = comandos.resultado_sorteo(sorteo, resultado)
            try:
                sub_client = self.client.get_community_client(int(sorteo.com_id))
                await self.enviar(sub_client, sorteo.chat_id, respuesta.texto,
                             mentionUserIds=respuesta.menciones or None)
            except Exception as error:
                log.error("No pude anunciar el sorteo %s: %s", sorteo.id, error)

    async def revisar_recordatorios(self) -> None:
        """Manda los recordatorios que ya tocan, mencionando a quien los pidió."""
        for recordatorio in self.db.recordatorios_vencidos(int(time.time())):
            #lo marco antes de enviarlo: si el envío falla, mejor perder uno que mandarlo en bucle
            if not self.db.marcar_recordatorio_enviado(recordatorio.id):
                continue
            respuesta = comandos.aviso_recordatorio(recordatorio)
            try:
                sub_client = self.client.get_community_client(int(recordatorio.com_id))
                await self.enviar(sub_client, recordatorio.chat_id, respuesta.texto,
                             mentionUserIds=respuesta.menciones)
            except Exception as error:
                log.error("No pude mandar el recordatorio %s: %s", recordatorio.id, error)

    async def revisar_cumpleanos(self) -> None:
        """Felicita, en el chat donde lo guardaron, a quien cumple años hoy."""
        ahora = tiempo.ahora()
        if ahora.hour < c.HORA_CUMPLEANOS:
            return
        hoy = ahora.date()
        for cumple in self.db.cumples_sin_felicitar(hoy.year):
            if not cumpleanos.es_hoy(cumple.dia, cumple.mes, hoy):
                continue
            #como los recordatorios: lo marco antes, para no felicitar en bucle si falla el envío
            if not self.db.marcar_felicitado(cumple.com_id, cumple.user_id, hoy.year):
                continue
            respuesta = comandos.felicitacion(cumple)
            try:
                sub_client = self.client.get_community_client(int(cumple.com_id))
                await self.enviar(sub_client, cumple.chat_id, respuesta.texto,
                             mentionUserIds=respuesta.menciones)
                log.info("Felicité el cumpleaños de %s", textos.nombre(cumple.nickname))
            except Exception as error:
                log.error("No pude felicitar el cumpleaños de %s: %s", cumple.user_id, error)

    async def revisar_agenda(self) -> None:
        """Los avisos de los eventos: un día antes, una hora antes y al empezar."""
        for evento, nivel in agenda.avisos_pendientes(self.db):
            respuesta = comandos.aviso_evento(self.db, evento, nivel)
            try:
                sub_client = self.client.get_community_client(int(evento.com_id))
                await self.enviar(sub_client, evento.chat_id, respuesta.texto,
                             mentionUserIds=respuesta.menciones or None)
            except Exception as error:
                log.error("No pude avisar del evento %s: %s", evento.id, error)

    async def hacer_copia(self) -> None:
        """Una copia de seguridad de la base de datos al día (solo si se guarda en un archivo)."""
        if self.config.ruta_db == ":memory:":
            return
        carpeta = copias.carpeta_de_copias(self.config.ruta_db)
        if copias.hecha_hoy(carpeta, tiempo.hoy().isoformat()):
            return
        #una vez al día, antes de la copia: que los datos no crezcan sin fin
        borradas = limpieza.limpiar(self.db, tiempo.hoy())
        if borradas:
            log.info("Limpieza diaria: %s filas que ya no servían", borradas)
        ruta = copias.copia_de_hoy(self.db, carpeta, tiempo.hoy().isoformat())
        if ruta:
            log.info("Copia de seguridad hecha: %s", ruta)
        datos = os.path.dirname(os.path.abspath(self.config.ruta_db))
        ocupado = limpieza.tamano_carpeta(datos)
        if ocupado > c.AVISO_DISCO:
            log.warning("La carpeta %s ocupa %s MB (aviso a partir de %s MB): revisa copias/ y modelos/",
                        datos, ocupado // 2**20, c.AVISO_DISCO // 2**20)

    async def revisar_versiones(self) -> None:
        """Avisa en los chats elegidos con !novedades cuando sale una versión de Minecraft."""
        chats = self.db.ajustes_que_empiezan(comandos.CLAVE_NOVEDADES)
        ahora = time.time()
        if not chats or not self.turnos.toca("versiones", c.INTERVALO_VERSIONES, ahora):
            return
        estable, snapshot = await externo.ultimas_versiones()
        avisos = []
        for tipo, version in (("estable", estable), ("snapshot", snapshot)):
            if not version:
                continue
            anterior = self.db.ajuste(f"mc_{tipo}")
            self.db.guardar_ajuste(f"mc_{tipo}", version)
            #la primera vez solo se apunta: no se avisa de lo que ya había
            if anterior is not None and anterior != version:
                avisos.append(textos.version_nueva(tipo, version))
        for aviso in avisos:
            for clave, chat_id in chats.items():
                com_id = clave.removeprefix(comandos.CLAVE_NOVEDADES)
                try:
                    await self.enviar(self.client.get_community_client(int(com_id)), chat_id, aviso)
                except Exception as error:
                    log.error("No pude avisar de la versión nueva en %s: %s", chat_id, error)

    async def revisar_novedades_bigotes(self) -> None:
        chats = self.db.ajustes_que_empiezan(comandos.CLAVE_NOVEDADES_BIGOTES)
        activos = []
        for clave, chat_id in chats.items():
            com_id = clave.removeprefix(comandos.CLAVE_NOVEDADES_BIGOTES)
            if self.ajustes.de(com_id).si("novedades-bigotes"):
                activos.append((com_id, chat_id))
        ahora = time.time()
        if not activos or not self.turnos.toca("novedades_bigotes", c.INTERVALO_NOVEDADES_BIGOTES, ahora):
            return

        cambios = None
        for com_id, chat_id in activos:
            clave_version = comandos.CLAVE_VERSION_NOVEDADES_BIGOTES + com_id
            anterior = self.db.ajuste(clave_version)
            if anterior is None:
                self.db.guardar_ajuste(clave_version, version_bot.VERSION)
                continue
            if anterior == version_bot.VERSION:
                continue
            if cambios is None:
                version_changelog, cambios = blog_mod.novedades(
                    categorias=frozenset({"novedades", "arreglos"}),
                )
                if version_changelog != version_bot.VERSION:
                    log.warning("El CHANGELOG no coincide con la versión %s de Bigotes", version_bot.VERSION)
                    return
            if not cambios:
                self.db.guardar_ajuste(clave_version, version_bot.VERSION)
                continue
            try:
                sub_client = self.client.get_community_client(int(com_id))
                await self.enviar(sub_client, chat_id, textos_staff.novedades_bigotes(version_bot.VERSION, cambios))
            except Exception as error:
                log.error("No pude avisar de las novedades de Bigotes en %s: %s", chat_id, error)
                continue
            self.db.guardar_ajuste(clave_version, version_bot.VERSION)

    async def publicar_resumen(self) -> None:
        """Cada domingo por la tarde, el resumen de la semana en los chats elegidos."""
        for com_id, chat_id in resumen.toca_publicar(self.db):
            if "resumen" in apagados.de(self.db, com_id):
                continue
            try:
                sub_client = self.client.get_community_client(int(com_id))
                foto = await self.foto_del_bot(sub_client, com_id) if self.ajustes.de(com_id).si("tarjetas") else None
                respuesta = await comandos.mensaje_resumen(self.db, com_id, sub_client, foto,
                                                           self.ajustes.de(com_id).si("tarjetas"),
                                                           temas.de(self.ajustes.de(com_id)).clave)
                if isinstance(respuesta, comandos.Respuesta) and respuesta.imagen:
                    await self.enviar_imagen(sub_client, chat_id, textos.PIE_TOP.format(
                        subtitulo=textos.SUBTITULO_RESUMEN), respuesta.imagen)
                    texto = respuesta.texto
                else:
                    texto = respuesta
                await self.enviar(sub_client, chat_id, texto)
                log.info("Resumen semanal publicado en la comunidad %s", com_id)
            except Exception as error:
                log.error("No pude publicar el resumen semanal: %s", error)

    async def revisar_retos(self) -> None:
        """Cada lunes: los resultados del reto de la semana pasada y el tema del nuevo."""
        for resultados, nuevo in retos_mod.toca(self.db, carpeta_de=lambda com_id: temas.de(self.ajustes.de(com_id)).carpeta,
                                                encendido=lambda com_id: "desafio" not in apagados.de(self.db, com_id)):
            sub_client = self.client.get_community_client(int(nuevo.com_id))
            for resultado in resultados:
                try:
                    await self.contestar(sub_client, resultado.reto.chat_id, comandos.actividades.anuncio_reto(resultado))
                except Exception as error:
                    log.error("No pude anunciar el final del reto: %s", error)
            try:
                await self.enviar(sub_client, nuevo.chat_id, textos.reto_nuevo(nuevo.tema, retos_mod.PREMIO_GANADOR))
                log.info("Reto semanal en la comunidad %s: %s", nuevo.com_id, nuevo.tema)
            except Exception as error:
                log.error("No pude anunciar el reto nuevo: %s", error)

    async def publicar_dato(self) -> None:
        """Cada día a mediodía, el dato curioso en los chats elegidos."""
        for com_id, chat_id in curiosidades.toca_publicar(self.db):
            if "dato" in apagados.de(self.db, com_id):
                continue
            try:
                await self.enviar(self.client.get_community_client(int(com_id)), chat_id,
                             textos.dato(curiosidades.del_dia(carpeta=temas.de(self.ajustes.de(com_id)).carpeta),
                                        del_dia=True))
            except Exception as error:
                log.error("No pude publicar el dato del día: %s", error)

    async def revisar_encadenadas(self) -> None:
        """Las palabras encadenadas sin palabra nueva en un minuto: gana el último que acertó."""
        for chat_id, partida in self.encadenadas.caducadas():
            try:
                await self.enviar(self.client.get_community_client(int(partida.com_id)), chat_id,
                             comandos.juegos.fin_encadenada(partida))
            except Exception as error:
                log.error("No pude cerrar la palabra encadenada de %s: %s", chat_id, error)

    async def revisar_adivinanzas(self) -> None:
        """Las pistas de "adivina el mob" y, si nadie acierta, cuál era."""
        for chat_id, partida, fin in self.adivinanzas.revisar():
            try:
                await self.enviar(self.client.get_community_client(int(partida.com_id)), chat_id,
                             comandos.coleccion.aviso_adivina(partida, fin))
            except Exception as error:
                log.error("No pude dar la pista en %s: %s", chat_id, error)

    async def mantener_salas(self) -> None:
        """Las salas de proyección: avisa a AltAmino de que Bigotes sigue en ellas, pone el
        siguiente vídeo cuando acaba uno y cierra las que llevan mucho rato quietas (y lo anuncia)."""
        for suceso in await self.salas.mantener(self.client):
            if suceso.siguiente is not None:
                texto = textos.SIGUIENTE_SOLO.format(titulo=suceso.siguiente.titulo)
            else:
                texto = textos.SALA_CERRADA_PAUSA if suceso.cerrada == "pausa" else textos.SALA_CERRADA_INACTIVA
            try:
                await self.enviar(self.client.get_community_client(int(suceso.sala.com_id)), suceso.sala.chat_id,
                             texto)
            except Exception as error:
                log.error("No pude avisar en la sala de %s: %s", suceso.sala.chat_id, error)

    async def revisar_partidas(self) -> None:
        """Las partidas en las que alguien lleva 5 minutos sin mover: pierde quien tenía el turno."""
        for chat_id, partida in self.partidas.caducadas():
            try:
                texto = comandos.mesa.caducada(self.db, partida.com_id, partida)
                await self.enviar(self.client.get_community_client(int(partida.com_id)), chat_id, texto)
            except Exception as error:
                log.error("No pude cerrar la partida abandonada de %s: %s", chat_id, error)

    async def cerrar_temporadas(self) -> None:
        """Al empezar un mes, el podio de la temporada anterior: en el chat del resumen semanal o,
        si no hay, en el de los jefes (si tampoco, los premios se dan igual, sin anunciarlo)."""
        for cierre in temporada.cerrar_pendientes(self.db):
            chat_id = resumen.chat(self.db, cierre.com_id) or jefes_mod.chat(self.db, cierre.com_id)
            log.info("Temporada %s cerrada en la comunidad %s", cierre.temporada, cierre.com_id)
            #el mejor clan de la temporada también se lleva su premio
            ganador = clanes_mod.premiar_temporada(self.db, cierre.com_id, cierre.temporada)
            anuncios = []
            if cierre.podio:
                anuncios.append(comandos.temporada.anuncio_cierre(cierre))
            if ganador is not None:
                anuncios.append(comandos.clanes.anuncio_ganador(*ganador, cierre.temporada))
            if not chat_id:
                continue
            for anuncio in anuncios:
                try:
                    await self.contestar(self.client.get_community_client(int(cierre.com_id)), chat_id, anuncio)
                except Exception as error:
                    log.error("No pude anunciar el final de la temporada: %s", error)

    async def revisar_jefes(self) -> None:
        """Los jefes: los que aparecen solos, el resumen de los golpes y los que se escapan."""
        for suceso in jefes_mod.revisar(self.db, self.actividad, c.INTERVALO_VIGILANCIA,
                                        carpeta_de=lambda com_id: temas.de(self.ajustes.de(com_id)).carpeta,
                                        encendido=lambda com_id: "jefe" not in apagados.de(self.db, com_id)):
            combate = suceso.combate
            try:
                sub_client = self.client.get_community_client(int(combate.com_id))
                tarjetas = self.ajustes.de(combate.com_id).si("tarjetas") and isinstance(suceso, jefes_mod.Aparicion)
                foto = await self.foto_del_bot(sub_client, combate.com_id) if tarjetas else None
                tema = temas.de(self.ajustes.de(combate.com_id)).clave
                respuesta = await comandos.jefes.anuncio(suceso, foto, tarjetas, self.db.ahora(), tema)
                await self.contestar(sub_client, combate.chat_id, respuesta)
                if isinstance(suceso, jefes_mod.Aparicion):
                    log.info("Ha aparecido %s en %s", combate.jefe.nombre, combate.chat_id)
            except Exception as error:
                log.error("No pude anunciar lo del jefe en %s: %s", combate.chat_id, error)

    def tareas(self) -> tuple:
        """Lo que hace el vigilante en cada vuelta, por este orden."""
        return (self.revisar_sesion, self.mantener_en_linea, self.revisar_sorteos, self.revisar_recordatorios,
                self.revisar_cumpleanos, self.revisar_bienvenidas, self.revisar_versiones,
                self.revisar_novedades_bigotes, self.revisar_agenda, self.revisar_muro, self.publicar_resumen,
                self.revisar_retos, self.publicar_dato, self.revisar_partidas, self.revisar_encadenadas,
                self.revisar_adivinanzas, self.mantener_salas, self.revisar_jefes, self.cerrar_temporadas,
                self.poner_titulos, self.hacer_check_in, self.seguir_miembros, self.aceptar_ascensos,
                self.dar_likes, self.tener_blog_al_dia, self.abrir_chats_silenciados, self.revisar_publicaciones,
                self.revisar_botlog,
                self.hacer_copia)

    async def vigilar(self) -> None:
        #sorteos y recordatorios están en la base de datos, así que esto sigue funcionando
        #tras un reinicio: lo que venció con el bot apagado se resuelve al volver a encenderlo
        while True:
            await asyncio.sleep(c.INTERVALO_VIGILANCIA)
            await self.dar_una_vuelta()

    async def dar_una_vuelta(self) -> None:
        """Hace cada tarea del vigilante. Si AltAmino falla (sin conexión o una página de error),
        no se avisa una vez por tarea: sale un solo aviso con las que fallaron, como mucho cada
        ESPERA_AVISO_SERVIDOR segundos."""
        pasajeros = []
        for revisar in self.tareas():
            try:
                await revisar()
            except Exception as error:
                if api.es_fallo_pasajero(error):
                    pasajeros.append(revisar.__name__)
                else:
                    log.error("Fallo en %s: %s", revisar.__name__, error)
        if pasajeros and self.turnos.toca("aviso_servidor", c.ESPERA_AVISO_SERVIDOR, time.time()):
            log.warning("AltAmino no responde bien (sin conexión o página de error); lo reintento. Fallaron: %s",
                        ", ".join(pasajeros))
