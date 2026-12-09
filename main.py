"""Punto de entrada: inicia sesión y mantiene el bot conectado."""

import asyncio
import logging

import zarpa
from zarpa.utils import exceptions

from bot import version
from bot.amino import eventos
from bot.funciones.staff import mantenimiento
from bot.nucleo.ajustes import Ajustes
from bot.nucleo.config import RUTA_DB, Config, recuperar_db_mal_nombrada
from bot.nucleo.db import BaseDeDatos

#errores de inicio de sesión con un mensaje claro en vez del error largo en inglés
ERRORES_LOGIN = {
    exceptions.InvalidAccountOrPassword: "Correo o contraseña incorrectos. Revisa BOT_EMAIL y BOT_PASSWORD en .env",
    exceptions.InvalidEmail: "El correo de BOT_EMAIL no es válido. Revísalo en .env",
    exceptions.InvalidPassword: "La contraseña de BOT_PASSWORD no es válida. Revísala en .env",
    exceptions.AccountDoesntExist: "No existe ninguna cuenta con el correo de BOT_EMAIL",
    exceptions.TooManyRequests: "Demasiados intentos seguidos. Espera unos minutos y vuelve a probar",
}


def crear_cliente(config: Config, db: BaseDeDatos, apagar=None) -> zarpa.AsyncClient:
    client = zarpa.AsyncClient(
        deviceId=config.device_id,
        community_language="es",
        accept_language="es-es",
    )
    eventos.registrar(client, config, db, apagar)
    return client


async def iniciar_sesion(client, config: Config) -> None:
    try:
        await client.login(config.email, config.password)
    except tuple(ERRORES_LOGIN) as error:
        mensaje = next(m for tipo, m in ERRORES_LOGIN.items() if isinstance(error, tipo))
        raise SystemExit(mensaje) from None


async def main() -> None:
    #así se ven en consola los errores del bot y los avisos de reconexión de zarpa
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    #qué versión y qué commit arrancan: así se ve si el servidor tiene el código nuevo
    logging.info("Arrancando %s", version.descripcion())

    config = Config.desde_entorno()
    if not config.email or not config.password:
        raise SystemExit("Falta BOT_EMAIL o BOT_PASSWORD en el archivo .env")

    if config.ruta_db == RUTA_DB and (aviso := recuperar_db_mal_nombrada()):
        logging.warning(aviso)
    db = BaseDeDatos(config.ruta_db)
    #!mantenimiento lo activa para apagar el bot
    apagado = asyncio.Event()
    client = crear_cliente(config, db, apagado.set)
    try:
        await iniciar_sesion(client, config)
        print(f"Bot conectado. Device ID: {client.deviceId}")
        if not config.device_id:
            print("Guarda ese Device ID en .env como BOT_DEVICE_ID para usar siempre el mismo.")
        #si se apagó con !mantenimiento, avisa de que ha vuelto
        await mantenimiento.volver(client, db, Ajustes(db, config).si("formato"))
        #si se cae la conexión, zarpa vuelve a conectar solo, no hace falta un bucle aquí.
        #Se espera hasta que se cierre la conexión o hasta que !mantenimiento pida apagar
        conexion = asyncio.create_task(client.socket_wait())
        pedido = asyncio.create_task(apagado.wait())
        await asyncio.wait((conexion, pedido), return_when=asyncio.FIRST_COMPLETED)
        #al cancelarla, zarpa cierra la conexión; se espera a que termine de cerrarla
        for tarea in (conexion, pedido):
            tarea.cancel()
        await asyncio.gather(conexion, pedido, return_exceptions=True)
        if apagado.is_set():
            print("Bot apagado por mantenimiento.")
    finally:
        #cierra la conexión HTTP que zarpa comparte entre peticiones
        await client.close()
        db.cerrar()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot apagado.")
