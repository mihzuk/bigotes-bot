"""Cuándo le toca otra vez a cada tarea periódica del vigilante.

El vigilante pasa por todas sus tareas cada pocos segundos, y cada una tiene su propio ritmo (los
likes cada 5 minutos, el blog cada hora...), a veces por comunidad. En vez de una variable para
cada tarea, todas apuntan aquí cuándo se hicieron por última vez:

    if not self.turnos.toca(("likes", com_id), c.INTERVALO_LIKES, ahora):
        continue
"""

from __future__ import annotations

from collections.abc import Hashable


class Turnos:
    def __init__(self) -> None:
        self._ultima: dict[Hashable, float] = {}

    def toca(self, clave: Hashable, intervalo: float, ahora: float) -> bool:
        """True si han pasado intervalo segundos desde la última vez (y apunta que se hace ahora)."""
        if ahora - self._ultima.get(clave, float("-inf")) < intervalo:
            return False
        self._ultima[clave] = ahora
        return True

    def marcar(self, clave: Hashable, cuando: float) -> None:
        """Apunta que se hizo en ese momento; con un momento futuro, la aplaza hasta entonces."""
        self._ultima[clave] = cuando

    def olvidar(self, nombre: str | None = None) -> None:
        """Que toque ya: la tarea con ese nombre (en todas sus comunidades), o todas si no se dice."""
        for clave in list(self._ultima):
            if nombre is None or clave == nombre or (isinstance(clave, tuple) and clave[0] == nombre):
                del self._ultima[clave]
