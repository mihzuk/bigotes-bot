"""Lo que hace Bigotes con su propia cuenta: en línea, check-in, seguir, likes, ascensos, títulos y su muro."""

import asyncio
import logging
import time

from zarpa.utils import exceptions

from bot import textos
from bot.amino import api
from bot.amino.eventos import constantes as c
from bot.amino.eventos.envio import Envio
from bot.funciones.comunidad import equipo
from bot.funciones.cuenta import ascensos, blog, checkin, likes, muro, titulos_amino
from bot.funciones.cuenta import seguir as seguir_mod
from bot.funciones.publicaciones import comandos as publicaciones
from bot.funciones.publicaciones import propias
from bot.funciones.staff import apagados
from bot.nucleo import temas

log = logging.getLogger("bot")


class Cuenta(Envio):
    """Lo que hace Bigotes con su propia cuenta: en línea, check-in, seguir, ascensos, títulos y su muro. Es una parte de Bigotes (bot/amino/eventos/bigotes.py)."""

    async def revisar_sesion(self) -> None:
        """Que la sesión de AltAmino no caduque con el bot encendido: dura un día, y al caducar
        todo lo que se pide al servidor falla hasta reiniciar. Se renueva cada RENOVAR_SESION, y
        antes si AltAmino dice que caducó o si la comprobación falla varias veces seguidas (sin
        contar los cortes de red, que zarpa ya resuelve al reconectar)."""
        ahora = time.monotonic()
        if ahora - self.ultima_revision_sesion[0] < c.INTERVALO_SESION:
            return
        self.ultima_revision_sesion[0] = ahora
        if ahora - self.ultimo_login[0] >= c.RENOVAR_SESION:
            await self.renovar_sesion(f"han pasado {c.RENOVAR_SESION // 3600} horas")
            return
        try:
            await api.comprobar_sesion(self.client)
        except exceptions.InvalidSession:
            await self.renovar_sesion("AltAmino dice que ha caducado")
            return
        except ConnectionError:
            return
        except Exception as error:
            self.fallos_sesion[0] += 1
            log.warning("No pude comprobar mi sesión (%s/%s): %s", self.fallos_sesion[0], c.FALLOS_SESION, error)
            if self.fallos_sesion[0] >= c.FALLOS_SESION:
                await self.renovar_sesion(f"{self.fallos_sesion[0]} comprobaciones fallidas seguidas")
            return
        self.fallos_sesion[0] = 0

    async def renovar_sesion(self, motivo: str) -> None:
        log.warning("Vuelvo a iniciar sesión en AltAmino: %s", motivo)
        try:
            await api.entrar(self.client, self.config.email, self.config.password)
        except Exception as error:
            log.error("No pude volver a iniciar sesión (lo reintento en %s min): %s",
                      c.INTERVALO_SESION // 60, error)
            return
        self.ultimo_login[0] = time.monotonic()
        self.fallos_sesion[0] = 0
        log.info("Sesión renovada")

    async def mantener_en_linea(self) -> None:
        """Que Bigotes salga en línea en sus comunidades mientras está encendido."""
        ahora = time.time()
        if ahora - self.ultima_presencia[0] < c.INTERVALO_PRESENCIA:
            return
        self.ultima_presencia[0] = ahora
        for com_id in list(self.comunidades):
            if not self.ajustes.de(com_id).si("en-linea"):
                continue
            try:
                await self.client.online(int(com_id))
            except Exception as error:
                log.warning("No pude marcarme en línea en %s: %s", com_id, error)
            if ahora - self.en_linea_desde.get(com_id, 0) < c.INTERVALO_EN_LINEA or not self.client.userId:
                continue
            self.en_linea_desde[com_id] = ahora
            try:
                await api.poner_en_linea(self.client.get_community_client(int(com_id)), com_id, self.client.userId)
                log.info("En línea en la comunidad %s", com_id)
            except Exception as error:
                log.warning("No pude encender el «en línea» del perfil en %s: %s", com_id, error)

    async def seguir_miembros(self) -> None:
        """Bigotes sigue a quien acaba de entrar y, poco a poco, a todos los demás miembros."""
        if not self.client.userId:
            return
        ahora = time.time()
        for com_id in list(self.comunidades):
            if not self.ajustes.de(com_id).si("seguir"):
                continue
            if ahora - self.ultima_tanda_seguir.get(com_id, 0) < c.INTERVALO_SEGUIR:
                continue
            self.ultima_tanda_seguir[com_id] = ahora
            sub_client = self.client.get_community_client(int(com_id))
            #primero los que acaban de entrar; después, una página más de los antiguos
            perfiles = await api.miembros(sub_client, com_id, "recent", seguir_mod.RECIENTES)
            posicion = seguir_mod.cursor(self.db, com_id)
            antiguos = []
            if posicion is not None:
                antiguos = await api.miembros(sub_client, com_id, "recent", seguir_mod.POR_VUELTA, posicion)
            ids = seguir_mod.a_quien_seguir(self.db, com_id, perfiles + antiguos, self.client.userId)
            #si no salió ninguno (sin conexión, AltAmino caído...), la próxima vuelta repite la página
            if ids and not await self.seguir_tanda(sub_client, com_id, ids):
                continue
            if posicion is not None:
                seguir_mod.avanzar(self.db, com_id, len(antiguos))
                if not antiguos:
                    log.info("Ya sigo a todos los miembros de la comunidad %s (%s)", com_id,
                             seguir_mod.cuantos(self.db, com_id))

    async def seguir_tanda(self, sub_client, com_id, ids: list[str]) -> bool:
        """Sigue a cada uno (AltAmino no tiene la de seguir a varios de golpe), con una pausa
        entre uno y otro. False si no salió ninguno: entonces no se apunta a nadie y se espera
        un buen rato antes de reintentar."""
        resultados = {}
        for i, uid in enumerate(ids):
            if i:
                await asyncio.sleep(c.PAUSA_SEGUIR)
            try:
                resultados[uid] = seguir_mod.fue_bien(await api.seguir(sub_client, com_id, uid))
            except Exception as error:
                log.debug("No pude seguir a %s: %s", uid, error)
                resultados[uid] = False
                if seguir_mod.no_existe(error):
                    break
        bien = [uid for uid, ok in resultados.items() if ok]
        if not bien:
            self.ultima_tanda_seguir[com_id] = time.time() + c.ESPERA_SI_FALLA_SEGUIR
            log.warning("No pude seguir a nadie en %s; lo reintento dentro de %s minutos", com_id,
                        int((c.ESPERA_SI_FALLA_SEGUIR + c.INTERVALO_SEGUIR) // 60))
            return False
        seguir_mod.apuntar(self.db, com_id, bien)
        seguir_mod.apuntar(self.db, com_id, [uid for uid, ok in resultados.items() if not ok], bien=False)
        log.info("Ahora sigo a %s de %s miembros más en %s", len(bien), len(ids), com_id)
        return True

    async def dar_likes(self) -> None:
        """Un "me gusta" a los blogs nuevos de cada comunidad (si está encendido)."""
        ahora = time.time()
        for com_id in list(self.comunidades):
            if not self.ajustes.de(com_id).si("likes-blogs"):
                continue
            if ahora - self.ultima_revision_likes.get(com_id, 0) < c.INTERVALO_LIKES:
                continue
            self.ultima_revision_likes[com_id] = ahora
            sub_client = self.client.get_community_client(int(com_id))
            blogs = await api.blogs_recientes(sub_client, com_id, likes.CANTIDAD)
            for i, blog_id in enumerate(likes.a_cuales_dar_like(self.db, com_id, blogs, self.client.userId)):
                if i:
                    await asyncio.sleep(c.PAUSA_LIKES)
                try:
                    if likes.fue_bien(await api.dar_like(sub_client, com_id, blog_id)):
                        log.info("Like a un blog nuevo en %s", com_id)
                except Exception as error:
                    log.warning("No pude dar like al blog %s: %s", blog_id, error)

    async def tener_blog_al_dia(self) -> None:
        """El blog de Bigotes: lo publica si aún no está y lo edita cuando su texto cambia."""
        ahora = time.time()
        for com_id in list(self.comunidades):
            if not self.ajustes.de(com_id).si("blog-bigotes"):
                continue
            if ahora - self.ultima_revision_blog.get(com_id, 0) < c.INTERVALO_BLOG:
                continue
            self.ultima_revision_blog[com_id] = ahora
            sub_client = self.client.get_community_client(int(com_id))
            try:
                destacados = await api.blogs_destacados(sub_client, com_id)
            except Exception as error:
                log.debug("No pude leer los destacados de %s: %s", com_id, error)
                destacados = []
            ajustes = self.ajustes.de(com_id)
            texto = blog.contenido(blog.enlace_normas(ajustes.valor("normas"), destacados, com_id),
                                   tema=temas.de(ajustes), apagados=apagados.de(self.db, com_id),
                                   prefijo=ajustes.valor("prefijo"),
                                   tag_presentacion=ajustes.valor("tag-presentacion") or None)
            toca = blog.que_toca(self.db, com_id, texto)
            blog_id, _ = blog.guardado(self.db, com_id)
            if toca == "editar" and blog_id:
                try:
                    await api.editar_blog(sub_client, com_id, blog_id, blog.TITULO, texto)
                    blog.apuntar(self.db, com_id, blog_id, texto)
                    log.info("Mi blog de %s está al día", com_id)
                    continue
                except Exception as error:
                    if not blog.no_existe(error):
                        log.warning("No pude editar mi blog en %s: %s", com_id, error)
                        continue
                    log.info("Mi blog de %s ya no existe: lo vuelvo a publicar", com_id)
                    toca = "publicar"
            if toca == "publicar" and (suyo := await self.blog_ya_publicado(sub_client, com_id, texto)):
                #ya lo tenía (se perdió el ID guardado): se edita ese en vez de publicar otro igual
                try:
                    await api.editar_blog(sub_client, com_id, suyo, blog.TITULO, texto)
                    blog.apuntar(self.db, com_id, suyo, texto)
                    log.info("Recuperé mi blog de %s en vez de publicar otro", com_id)
                except Exception as error:
                    log.warning("No pude editar mi blog recuperado en %s: %s", com_id, error)
                continue
            if toca == "publicar":
                try:
                    blog_id = await api.publicar_blog(sub_client, com_id, blog.TITULO, texto)
                except Exception as error:
                    log.warning("No pude publicar mi blog en %s: %s", com_id, error)
                    continue
                if blog_id:
                    blog.apuntar(self.db, com_id, blog_id, texto)
                    log.info("Publiqué mi blog en la comunidad %s", com_id)

    async def blog_ya_publicado(self, sub_client, com_id, texto: str) -> str | None:
        """El ID del blog de comandos si Bigotes ya lo tiene en la comunidad (mismo título o
        texto). Si AltAmino no deja mirarlo, None: mejor publicar que quedarse sin blog."""
        try:
            mias = await publicaciones.leer(sub_client, self.db, com_id, self.client.userId)
        except Exception as error:
            log.debug("No pude mirar mis publicaciones en %s: %s", com_id, error)
            return None
        repetida = propias.repetida(mias, blog.TITULO, texto)
        return repetida.blog_id if repetida else None

    async def aceptar_ascensos(self) -> None:
        """Acepta las invitaciones del staff a curador o líder (nunca a agente ni a dueño)."""
        ahora = time.time()
        for com_id in list(self.comunidades):
            if not self.ajustes.de(com_id).si("aceptar-ascensos"):
                continue
            if ahora - self.ultima_revision_ascensos.get(com_id, 0) < c.INTERVALO_ASCENSOS:
                continue
            self.ultima_revision_ascensos[com_id] = ahora
            sub_client = self.client.get_community_client(int(com_id))
            for aviso in await api.avisos_pendientes(sub_client, com_id):
                rango = ascensos.rango_aceptable(aviso)
                if rango is None:
                    if aviso.get("type") == ascensos.INVITACION:
                        log.warning("Invitación al staff que no acepto en %s: %s", com_id, aviso.get("title"))
                    continue
                try:
                    bien = ascensos.fue_bien(await api.aceptar_aviso(sub_client, com_id, aviso["noticeId"]))
                except Exception as error:
                    log.warning("No pude aceptar ser %s en %s: %s", rango, com_id, error)
                    continue
                if bien:
                    log.info("Ahora soy %s en la comunidad %s", rango, com_id)
                    equipo.olvidar()

    async def hacer_check_in(self) -> None:
        """El check-in diario de Bigotes en cada comunidad (una vez al día; si falla, mañana)."""
        for com_id in list(self.comunidades):
            if not self.ajustes.de(com_id).si("check-in"):
                continue
            if not checkin.toca(self.db, com_id):
                continue
            await checkin.hacer(self.db, self.client.get_community_client(int(com_id)), com_id)

    async def poner_titulos(self) -> None:
        """Los títulos de AltAmino ganados (si Bigotes es staff y el ajuste está encendido)."""
        await titulos_amino.poner_pendientes(self.db, lambda com_id: self.client.get_community_client(int(com_id)),
                                             lambda com_id: self.ajustes.de(com_id).si("titulos-amino"),
                                             lambda com_id, texto: temas.de(self.ajustes.de(com_id)).adaptar(texto))

    async def revisar_muro(self) -> None:
        """Contesta a los comentarios nuevos del muro de Bigotes."""
        if not self.client.userId:
            return
        ahora = time.time()
        for com_id in list(self.comunidades):
            if not self.ajustes.de(com_id).si("responder-muro"):
                continue
            if ahora - self.ultima_revision_muro.get(com_id, 0) < c.INTERVALO_MIEMBROS:
                continue
            self.ultima_revision_muro[com_id] = ahora
            sub_client = self.client.get_community_client(int(com_id))
            comentarios = await api.comentarios_del_muro(sub_client, com_id, self.client.userId)
            for comentario in muro.a_cuales_contestar(self.db, com_id, comentarios, self.client.userId):
                nick = (comentario.get("author") or {}).get("nickname")
                texto = muro.respuesta(textos.nombre(nick), carpeta=temas.de(self.ajustes.de(com_id)).carpeta)
                texto = self.dar_formato(texto, com_id=com_id)
                try:
                    await api.comentar_en_muro(sub_client, com_id, self.client.userId, texto, comentario["commentId"])
                    log.info("Contesté en mi muro a %s", textos.nombre(nick))
                except Exception as error:
                    log.warning("No pude contestar en mi muro: %s", error)
