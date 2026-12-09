"""!ayuda, cada sección de la ayuda, la ayuda del staff y los primeros pasos (!empezar)."""


from bot import textos
from bot.comandos.base import (
    COMANDOS,
    Contexto,
    comando,
    disponible,
    miles,
)
from bot.funciones.ayuda import secciones, tutorial


@comando("empezar")
def _empezar(ctx: Contexto) -> str:
    """Los primeros pasos con Bigotes: se marcan solos al hacerlos, y al acabar hay premio."""
    if tutorial.cobrar(ctx.db, ctx.com_id, ctx.autor_id, ctx.autor_nick, ctx.tema):
        return textos.TUTORIAL_PREMIO.format(premio=miles(tutorial.PREMIO))
    if tutorial.terminado(ctx.db, ctx.com_id, ctx.autor_id):
        return textos.TUTORIAL_HECHO
    pasos = [(paso.texto, paso.comando, hecho) for paso, hecho in tutorial.progreso(ctx.db, ctx.com_id, ctx.autor_id, ctx.tema)]
    return textos.tutorial(textos.nombre(ctx.autor_nick), pasos, miles(tutorial.PREMIO))


@comando("ayuda")
def _ayuda(ctx: Contexto) -> str:
    secciones_tema = secciones.secciones_de(ctx.tema, ctx.apagados)
    if ctx.args:
        nombre = ctx.tema.comando(ctx.args[0].lower().lstrip(textos.PREFIJO))
        #!ayuda juegos: igual que !ayuda-juegos
        if nombre in secciones_tema:
            return _seccion(ctx, nombre)
        if nombre == "staff" and ctx.es_staff:
            return _mostrar("staff", secciones.seccion_staff(ctx.tema))
        if not disponible(nombre, ctx.tema):
            return textos.NO_EN_ESTA_COMUNIDAD
        #!ayuda trivia: solo la de ese comando (con o sin el !)
        buscado = textos.PREFIJO + nombre
        listas = [filas for _, _, filas in secciones_tema.values()]
        if ctx.es_staff:
            listas.append(secciones.seccion_staff(ctx.tema)[2])
        for filas in listas:
            for fila in filas:
                #la fila puede llevar un ejemplo detrás (!cumple 15/03): cuenta el comando
                if fila[0].split(" ")[0] == buscado:
                    return textos.ayuda_comando(fila, textos.DETALLES_AYUDA.get(nombre))
        #comandos que no salen en el menú pero tienen explicación (!ayuda top-dia)
        if nombre in textos.DETALLES_AYUDA and (nombre not in COMANDOS or not COMANDOS[nombre].solo_staff
                                               or ctx.es_staff):
            return textos.ayuda_comando((buscado, ""), textos.DETALLES_AYUDA[nombre])
    return secciones.indice_de(ctx.es_staff, ctx.tema, ctx.apagados)


def _mostrar(clave: str, seccion: tuple[str, str, list[tuple[str, str]]]) -> str:
    titulo, _, filas = seccion
    return textos.ayuda_seccion(titulo, filas, textos.EXPLICACIONES.get(clave, ""))


def _seccion(ctx: Contexto, clave: str) -> str:
    """Una sección de la ayuda con los comandos que hay en esta comunidad."""
    del_tema = secciones.secciones_de(ctx.tema, ctx.apagados)
    if clave not in del_tema:
        return textos.NO_EN_ESTA_COMUNIDAD
    return _mostrar(clave, del_tema[clave])


def _registrar_ayuda(clave: str) -> None:
    """!ayuda-comunidad, !ayuda-juegos, !ayuda-eventos: cada sección con su comando."""

    def accion(ctx: Contexto) -> str:
        return _seccion(ctx, clave)

    comando(f"ayuda-{clave}")(accion)


for _clave in textos.SECCIONES_AYUDA:
    _registrar_ayuda(_clave)


@comando("ayuda-staff", solo_staff=True)
def _ayuda_staff(ctx: Contexto) -> str:
    return textos.AYUDA_STAFF
