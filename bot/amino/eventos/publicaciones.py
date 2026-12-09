"""El automod de lo que se publica fuera de los chats (blogs, encuestas, quizzes, wikis y chats
públicos): ver bot/funciones/moderacion/publicaciones.py para qué se mira y hasta dónde llega."""

import hashlib
import logging
import time
from types import SimpleNamespace

from bot import textos
from bot.amino import api, fotos
from bot.amino.eventos import constantes as c
from bot.amino.eventos.moderacion import Moderacion
from bot.funciones.moderacion import moderacion as moderacion_mod
from bot.funciones.moderacion import publicaciones as pub
from bot.funciones.moderacion.imagenes import ResultadoImagen

log = logging.getLogger("bot")

#lo que se pone de título en el strike de AltAmino
TITULO_STRIKE = "Publicación contra las normas"


class Publicaciones(Moderacion):
    async def revisar_publicaciones(self) -> None:
        """Mira las publicaciones nuevas de cada comunidad con automod-publicaciones encendido."""
        ahora = time.time()
        for com_id in list(self.comunidades):
            if not self.ajustes.de(com_id).si("automod-publicaciones"):
                continue
            if not self.turnos.toca(("publicaciones", com_id), c.INTERVALO_PUBLICACIONES, ahora):
                continue
            sub_client = self.client.get_community_client(int(com_id))
            recientes = [pub.desde_blog(d) for d in await api.blogs_recientes(sub_client, com_id, pub.CANTIDAD)]
            recientes += [pub.desde_wiki(d) for d in await api.wikis_recientes(sub_client, com_id, pub.CANTIDAD)]
            recientes += [pub.desde_chat(d) for d in await api.chats_publicos(sub_client, com_id, pub.CANTIDAD)]
            for publicacion in pub.nuevas(self.db, com_id, [p for p in recientes if p], self.client.userId):
                try:
                    await self.moderar_publicacion(sub_client, com_id, publicacion)
                except Exception as error:
                    log.error("No pude revisar la publicación %s de %s: %s", publicacion.clave, com_id, error)

    async def moderar_publicacion(self, sub_client, com_id: str, publicacion: pub.Publicacion) -> None:
        """Revisa una publicación nueva y hace lo que diga automod-publicaciones-accion."""
        if c.es_staff(SimpleNamespace(userId=publicacion.autor_id, role=publicacion.autor_rol), self.config):
            return
        ajustes = self.ajustes.de(com_id)
        accion = ajustes.valor("automod-publicaciones-accion")
        nueva = moderacion_mod.es_cuenta_nueva(publicacion.autor_entro, time.time())
        motivos: list[str] = []
        hasta = pub.AVISAR

        activos = {f for f in pub.FILTROS_TEXTO if ajustes.si(f"automod-{f}")}
        faltas = pub.revisar_texto(
            publicacion, activos,
            moderacion_mod.palabras_prohibidas(self.db, com_id) if moderacion_mod.PALABRAS in activos else [],
            moderacion_mod.sitios_permitidos(self.db, com_id) if moderacion_mod.ENLACES in activos else [])
        if faltas:
            motivos += [textos.NOMBRES_FILTRO.get(f.filtro, f.filtro).capitalize() + (f": {f.detalle}" if f.detalle else "")
                        for f in faltas]
            hasta = pub.mas_dura(hasta, pub.tope(accion, pub.TOPE_TEXTO))

        if publicacion.imagenes and ajustes.si("anti-raid-imagenes-clasificar"):
            grave = await self._imagen_mas_grave(com_id, publicacion, accion)
            if grave is not None:
                resultado, pruebas = grave
                motivos.append(f"Imagen: posible {resultado.etiqueta} ({resultado.confianza:.0%})")
                hasta = pub.mas_dura(hasta, pub.accion_por_imagen(accion, resultado.confianza, pruebas))

        oleada = self.oleadas_publicaciones.apuntar(
            com_id, publicacion, nueva, int(ajustes.numero("automod-publicaciones-limite")))
        if oleada is not None or self.oleadas_publicaciones.marcado(com_id, publicacion.autor_id):
            motivos.append(textos.OLEADA.capitalize())
            #un ban por oleada, solo a cuentas nuevas (las de un raid suelen serlo)
            hasta = pub.mas_dura(hasta, pub.tope(accion, pub.BANEAR if nueva else pub.STRIKE))
        if oleada is not None:
            await self._avisar_oleada(sub_client, com_id, oleada, publicacion, accion)
        if not motivos:
            return

        hecho = await self._aplicar(sub_client, com_id, publicacion, hasta, ", ".join(motivos))
        moderacion_mod.apuntar(self.db, com_id, publicacion.autor_id, publicacion.autor, moderacion_mod.PUBLICACION,
                               f"{publicacion.tipo} {publicacion.objeto_id}: {', '.join(motivos)}; acción: {hecho}",
                               publicacion.titulo)
        log.info("Automod de publicaciones: %s %s de %s (%s) -> %s", publicacion.tipo, publicacion.objeto_id,
                 textos.nombre(publicacion.autor), ", ".join(motivos), hecho)
        await self._al_modlog(sub_client, com_id, textos.aviso_publicacion(
            publicacion.tipo, textos.nombre(publicacion.autor), publicacion.titulo, motivos, hecho))

    async def _imagen_mas_grave(self, com_id: str, publicacion: pub.Publicacion,
                                accion: str) -> tuple[ResultadoImagen, int] | None:
        """La imagen más preocupante de la publicación y, si se puede llegar a banear, cuántas
        imágenes distintas de esa cuenta lo confirman. Las imágenes se miran en memoria."""
        grave: tuple[ResultadoImagen, int] | None = None
        for numero, enlace in enumerate(publicacion.imagenes):
            async with self.cupo_imagenes:
                contenido = await fotos.descargar_imagen_moderacion(enlace)
                if contenido is None:
                    continue
                resultado = await self.clasificador_imagenes.clasificar(contenido)
            huella = hashlib.sha256(contenido).hexdigest()
            del contenido
            if resultado is None:
                continue
            pruebas = 0
            if accion == pub.BANEAR:
                pruebas = self.vigilancia_raid_imagenes.confirmar_imagen_nsfw(
                    com_id, publicacion.autor_id, f"{publicacion.tipo}:{publicacion.objeto_id}:{numero}",
                    resultado.confianza, huella, pub.UMBRALES_IMAGEN[pub.BANEAR])
            if grave is None or resultado.confianza > grave[0].confianza:
                grave = (resultado, max(pruebas, grave[1] if grave else 0))
            elif pruebas > grave[1]:
                grave = (grave[0], pruebas)
        return grave

    async def _aplicar(self, sub_client, com_id: str, publicacion: pub.Publicacion, hasta: str, motivo: str) -> str:
        """Oculta la publicación y sanciona a su autor hasta donde toque; dice qué pasó."""
        if hasta == pub.AVISAR:
            return textos.SOLO_AVISO
        #antes de tocar nada se mira el perfil de ahora (el rol de la publicación puede ser viejo)
        perfil = await self.consultar_perfil(sub_client, publicacion.autor_id)
        if perfil is None:
            return textos.SIN_VERIFICAR
        if c.es_staff(perfil, self.config):
            return textos.SOLO_AVISO
        hecho = [await self._ocultar(sub_client, com_id, publicacion.tipo, publicacion.objeto_id, motivo)]
        if hasta in (pub.ADVERTIR, pub.STRIKE, pub.BANEAR):
            hecho.append(await self._sancionar(sub_client, hasta, publicacion.autor_id, None,
                                               f"Bigotes: {motivo}", titulo=TITULO_STRIKE))
        return "; ".join(hecho)

    async def _ocultar(self, sub_client, com_id: str, tipo: str, objeto_id: str, motivo: str) -> str:
        try:
            await api.ocultar(sub_client, com_id, tipo, objeto_id, textos.MOTIVO_OCULTAR.format(motivo=motivo))
        except Exception as error:
            log.warning("No pude ocultar %s %s: %s", tipo, objeto_id, error)
            return textos.NO_PUDE_OCULTAR
        return textos.OCULTA.format(tipo=textos.NOMBRES_PUBLICACION.get(tipo, tipo).capitalize())

    async def _avisar_oleada(self, sub_client, com_id: str, oleada: pub.Oleada, publicacion: pub.Publicacion,
                             accion: str) -> None:
        """Avisa de una oleada y, si la acción no es solo avisar, oculta lo que ya habían publicado
        esas cuentas en la ventana (la publicación de ahora la oculta _aplicar)."""
        ocultas = 0
        if accion != pub.AVISAR:
            for tipo, objeto_id in oleada.publicaciones:
                if (tipo, objeto_id) == publicacion.clave:
                    continue
                if await self._ocultar(sub_client, com_id, tipo, objeto_id, textos.OLEADA) != textos.NO_PUDE_OCULTAR:
                    ocultas += 1
        motivo = (f"{'raid' if oleada.raid else 'flood'} de publicaciones: {oleada.cuantas} en "
                  f"{pub.VENTANA // 60} min (UID: {', '.join(oleada.autores[:10])})")
        moderacion_mod.apuntar(self.db, com_id, "-", None, moderacion_mod.RAID, motivo)
        log.warning("Automod de publicaciones en %s: %s; ocultas=%s", com_id, motivo, ocultas)
        await self._al_modlog(sub_client, com_id, textos.aviso_oleada_publicaciones(
            oleada.raid, oleada.cuantas, list(oleada.autores), ocultas))

    async def _al_modlog(self, sub_client, com_id: str, texto: str) -> None:
        modlog = moderacion_mod.chat_modlog(self.db, com_id)
        if not modlog:
            log.warning("Automod de publicaciones en %s: configura !modlog aquí para avisar al staff", com_id)
            return
        try:
            await self.enviar(sub_client, modlog, texto)
        except Exception as error:
            log.warning("No pude avisar al staff de una publicación: %s", error)
