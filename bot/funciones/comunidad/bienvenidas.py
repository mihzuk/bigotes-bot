"""Las bienvenidas (en el chat y en el muro) y la despedida, con su texto de siempre o con el
que escriba el staff de cada comunidad (!bienvenida y !despedida).

AltAmino no avisa al bot cuando alguien se une a la comunidad, así que cada pocos minutos se
mira la lista de miembros recientes (viene ordenada del más nuevo al más antiguo) y se
compara con los que ya se habían visto, guardados en la base de datos.
"""

import re

from bot import textos
from bot.funciones.comunidad import equipo, normas
from bot.nucleo import temas
from bot.nucleo.db import BaseDeDatos
from bot.nucleo.tiempo import leer_fecha_iso

#cuántos miembros recientes se miran cada vez
CANTIDAD = 25
#como mucho tantas bienvenidas por vuelta, por si entra mucha gente de golpe
MAX_POR_VUELTA = 10
#a quien entró hace más de esto no se le da la bienvenida (solo se apunta): por si la lista
#trae a alguien antiguo, que no se lleve un "bienvenido" fuera de tiempo
ANTIGUEDAD_MAXIMA = 2 * 86400


def _entro_hace(perfil: dict, ahora: float) -> float | None:
    """Segundos desde que entró en la comunidad (createdTime), o None si no se sabe."""
    creado = leer_fecha_iso(perfil.get("createdTime"))
    return None if creado is None else ahora - creado


def a_quien_saludar(db: BaseDeDatos, com_id, perfiles: list[dict], bot_id: str | None,
                    ahora: float) -> list[tuple[str, str | None]]:
    """De la lista de recientes, a quién hay que dar la bienvenida: (user_id, nick), del que
    entró antes al que entró después. Todos quedan apuntados como vistos.

    La primera vez que se mira una comunidad solo se apuntan, sin saludar a nadie.
    """
    primera_vez = not db.comunidad_vista(com_id)
    ids = [p["uid"] for p in perfiles if p.get("uid") and p["uid"] != bot_id]
    nuevos = db.miembros_no_vistos(com_id, ids)
    db.marcar_miembros_vistos(com_id, ids)
    if primera_vez:
        return []
    saludar = []
    #la lista viene del más nuevo al más antiguo: se saluda en el orden en que entraron
    for perfil in reversed(perfiles):
        uid = perfil.get("uid")
        if uid not in nuevos:
            continue
        hace = _entro_hace(perfil, ahora)
        if hace is not None and hace > ANTIGUEDAD_MAXIMA:
            continue
        saludar.append((uid, perfil.get("nickname")))
    return saludar[-MAX_POR_VUELTA:]



def ya_saludado(comentarios: list[dict], bot_id: str | None) -> bool:
    """Si en el muro de alguien ya hay un comentario de Bigotes (su bienvenida). Así no se repite
    aunque Bigotes haya perdido lo que tenía apuntado (por ejemplo, al arrancar sin su base de
    datos), que es lo que pasaba en #60."""
    return bool(bot_id) and any((c.get("author") or {}).get("uid") == bot_id for c in comentarios)

# ---------- los textos que escribe el staff ----------

#los textos que se pueden cambiar: la bienvenida del chat, la del muro y la despedida del chat
TIPOS = ("chat", "muro", "despedida")
#lo que se puede poner en el texto y Bigotes cambia al enviarlo
VARIABLES = {
    "{usuario}": "el nombre de quien entra o se va",
    "{normas}": "las normas más importantes y dónde verlas todas",
    "{staff}": "los líderes y curadores, cada grupo con su lista debajo",
    "{lideres}": "solo los líderes, uno por línea (para poner tú el título, como LÍDERES:)",
    "{curadores}": "solo los curadores, uno por línea",
}
#la despedida solo tiene a quien se va
VARIABLES_DESPEDIDA = ("{usuario}",)
MAX_LARGO = 1500
MAX_LINEAS = 25
_VARIABLE = re.compile(r"\{[^{}\s]*\}")


def _clave(tipo: str, com_id) -> str:
    return f"texto_{tipo}:{com_id}"


def personalizado(db, com_id, tipo: str) -> str | None:
    """El texto que puso el staff, o None si usa el de siempre."""
    return db.ajuste(_clave(tipo, com_id))


def fallo_del_texto(tipo: str, texto: str) -> str | None:
    """Por qué no vale un texto («largo», «lineas», «vacio» o la variable que no existe), o
    None si vale."""
    if not texto.strip():
        return "vacio"
    if len(texto) > MAX_LARGO:
        return "largo"
    if texto.count("\n") >= MAX_LINEAS:
        return "lineas"
    validas = VARIABLES_DESPEDIDA if tipo == "despedida" else tuple(VARIABLES)
    for variable in _VARIABLE.findall(texto):
        if variable not in validas:
            return variable
    return None


def poner(db, com_id, tipo: str, texto: str | None) -> str | None:
    """Guarda el texto del staff (None: vuelve al de siempre). Devuelve el fallo si no vale."""
    if texto is not None:
        fallo = fallo_del_texto(tipo, texto)
        if fallo is not None:
            return fallo
    db.guardar_ajuste(_clave(tipo, com_id), texto.strip() if texto else None)
    return None


def rellenar(texto: str, nombre: str, normas_: list[str] | None = None, enlace: str = "",
             lideres: list[str] | None = None, curadores: list[str] | None = None) -> str:
    """El texto del staff con sus variables cambiadas. Se cambian una a una (sin format), así
    unas llaves sueltas en el texto no rompen nada."""
    cambios = {
        "{usuario}": nombre,
        "{normas}": "\n".join(textos.resumen_normas(normas_ or [], enlace)),
        "{staff}": "\n".join(textos.lineas_staff(lideres or [], curadores or [])),
        "{lideres}": "\n".join(textos.nombres_en_lista(lideres or [])),
        "{curadores}": "\n".join(textos.nombres_en_lista(curadores or [])),
    }
    for variable, valor in cambios.items():
        texto = texto.replace(variable, valor)
    return texto


async def mensaje(db, ajustes, sub_client, com_id, nick: str | None, en_muro: bool) -> str:
    """La bienvenida: el texto del staff (!bienvenida) o el de siempre. en_muro elige la del muro
    (con las normas, su enlace si el staff lo puso con !config normas, y el staff actual) o la del
    chat (corta: remite a !reglas, !staff y !empezar, y no hace falta preguntar a AltAmino)."""
    propio = personalizado(db, com_id, "muro" if en_muro else "chat")
    if propio is None and not en_muro:
        return textos.bienvenida(textos.nombre(nick))
    actual = await equipo.actual(sub_client, com_id)
    de_la_comunidad = ajustes.de(com_id)
    lista_normas = normas.lista(db, com_id, temas.de(de_la_comunidad).carpeta)
    enlace = de_la_comunidad.valor("normas")
    if propio is not None:
        return rellenar(propio, textos.nombre(nick), lista_normas, enlace, actual.lideres, actual.curadores)
    return textos.bienvenida_muro(textos.nombre(nick), lista_normas, enlace, actual.lideres, actual.curadores)


def despedida(db, com_id, nick: str | None) -> str:
    """La despedida del chat: la del staff (!despedida) o la de siempre."""
    propio = personalizado(db, com_id, "despedida")
    if propio is not None:
        return rellenar(propio, textos.nombre(nick))
    return textos.DESPEDIDA.format(nombre=textos.nombre(nick))
