"""Los pasos para crear y actualizar las tablas."""

#cada vez que cambie la estructura de las tablas, se añade un paso aquí y nunca se borran los viejos
MIGRACIONES = [
    """
    CREATE TABLE usuarios (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        primera_vez INTEGER NOT NULL,
        ultimo_mensaje INTEGER NOT NULL,
        mensajes INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #2: el último nivel nativo de AltAmino que vio el bot, para anunciar cuando alguien sube
    "ALTER TABLE usuarios ADD COLUMN nivel INTEGER;",
    #3: aciertos en la trivia de Minecraft
    "ALTER TABLE usuarios ADD COLUMN aciertos_trivia INTEGER NOT NULL DEFAULT 0;",
    #4: sorteos y sus participantes (se guardan para que un reinicio no los pierda)
    """
    CREATE TABLE sorteos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        chat_id TEXT NOT NULL,
        premio TEXT NOT NULL,
        autor_id TEXT NOT NULL,
        ganadores INTEGER NOT NULL,
        termina INTEGER NOT NULL,
        abierto INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE participantes (
        sorteo_id INTEGER NOT NULL REFERENCES sorteos(id),
        user_id TEXT NOT NULL,
        nickname TEXT,
        PRIMARY KEY (sorteo_id, user_id)
    );
    """,
    #5: recordatorios (también se guardan para sobrevivir a un reinicio)
    """
    CREATE TABLE recordatorios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        chat_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        texto TEXT NOT NULL,
        cuando INTEGER NOT NULL,
        enviado INTEGER NOT NULL DEFAULT 0
    );
    """,
    #6: miembros de la comunidad que ya se han visto, para dar la bienvenida solo a los nuevos
    """
    CREATE TABLE miembros_vistos (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        visto INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #7: cumpleaños (día y mes, nunca el año) y el chat donde se felicita
    """
    CREATE TABLE cumpleanos (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        dia INTEGER NOT NULL,
        mes INTEGER NOT NULL,
        chat_id TEXT NOT NULL,
        felicitado_anio INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #8: puntos de agradecimiento entre miembros (!gracias) y quién se los dio cada día
    """
    ALTER TABLE usuarios ADD COLUMN gracias INTEGER NOT NULL DEFAULT 0;
    CREATE TABLE gracias_dadas (
        com_id TEXT NOT NULL,
        de_id TEXT NOT NULL,
        para_id TEXT NOT NULL,
        dia TEXT NOT NULL,
        PRIMARY KEY (com_id, de_id, para_id, dia)
    );
    """,
    #9: quién no quiere recibir roleplay de quién (!bloquear)
    """
    CREATE TABLE roleplay_bloqueos (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        bloqueado_id TEXT NOT NULL,
        PRIMARY KEY (com_id, user_id, bloqueado_id)
    );
    """,
    #10: matrimonios (!casarse). Una fila por cada miembro de la pareja
    """
    CREATE TABLE parejas (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        pareja_id TEXT NOT NULL,
        pareja_nick TEXT,
        desde INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #11: ajustes sueltos (clave -> valor), como la última versión de Minecraft vista
    #y los chats donde se avisa de las versiones nuevas
    """
    CREATE TABLE ajustes (
        clave TEXT PRIMARY KEY,
        valor TEXT
    );
    """,
    #12: economía: esmeraldas de cada uno, sus materiales, los tiempos de espera y el !diario
    """
    ALTER TABLE usuarios ADD COLUMN esmeraldas INTEGER NOT NULL DEFAULT 0;
    CREATE TABLE inventario (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        material TEXT NOT NULL,
        cantidad INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id, material)
    );
    CREATE TABLE esperas (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        accion TEXT NOT NULL,
        hasta INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id, accion)
    );
    CREATE TABLE diario (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        ultimo TEXT NOT NULL,
        racha INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #13: economía, etapas 2 y 3: herramientas, compras de la tienda (título y mascota puestos),
    #ofertas del mercado y misiones del día
    """
    ALTER TABLE usuarios ADD COLUMN titulo TEXT;
    ALTER TABLE usuarios ADD COLUMN mascota TEXT;
    CREATE TABLE herramientas (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        herramienta TEXT NOT NULL,
        PRIMARY KEY (com_id, user_id, herramienta)
    );
    CREATE TABLE compras (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        articulo TEXT NOT NULL,
        PRIMARY KEY (com_id, user_id, articulo)
    );
    CREATE TABLE ofertas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        vendedor_id TEXT NOT NULL,
        vendedor_nick TEXT,
        material TEXT NOT NULL,
        cantidad INTEGER NOT NULL,
        precio INTEGER NOT NULL,
        creada INTEGER NOT NULL
    );
    CREATE TABLE misiones (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        dia TEXT NOT NULL,
        clave TEXT NOT NULL,
        progreso INTEGER NOT NULL DEFAULT 0,
        cobrada INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, user_id, dia, clave)
    );
    """,
    #14: eventos de la comunidad (!evento) y quién va (!voy). avisos: 0 ninguno, 1 el del día
    #antes, 2 el de la hora antes, 3 el de empezar
    """
    CREATE TABLE eventos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        chat_id TEXT NOT NULL,
        titulo TEXT NOT NULL,
        cuando INTEGER NOT NULL,
        creador_id TEXT NOT NULL,
        avisos INTEGER NOT NULL DEFAULT 0,
        cancelado INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE eventos_asistentes (
        evento_id INTEGER NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        PRIMARY KEY (evento_id, user_id)
    );
    """,
    #15: utilidades: quién está AFK (y quién le buscó), respuestas propias del staff (!tag),
    #citas guardadas (!cita) y sugerencias (!sugerir)
    """
    CREATE TABLE afk (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        motivo TEXT,
        desde INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id)
    );
    CREATE TABLE afk_menciones (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        de_nick TEXT,
        cuando INTEGER NOT NULL
    );
    CREATE TABLE tags (
        com_id TEXT NOT NULL,
        nombre TEXT NOT NULL,
        texto TEXT NOT NULL,
        autor_id TEXT NOT NULL,
        creado INTEGER NOT NULL,
        PRIMARY KEY (com_id, nombre)
    );
    CREATE TABLE citas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        texto TEXT NOT NULL,
        guardada_por TEXT NOT NULL,
        creada INTEGER NOT NULL
    );
    CREATE TABLE sugerencias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        chat_id TEXT NOT NULL,
        texto TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'pendiente',
        creada INTEGER NOT NULL
    );
    """,
    #16: comentarios del muro de Bigotes que ya ha visto (para contestar solo a los nuevos)
    """
    CREATE TABLE muro_vistos (
        com_id TEXT NOT NULL,
        comment_id TEXT NOT NULL,
        visto INTEGER NOT NULL,
        PRIMARY KEY (com_id, comment_id)
    );
    """,
    #17: mensajes de cada miembro por semana (para el resumen semanal). semana: "2026-W48"
    """
    CREATE TABLE actividad_semanal (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        semana TEXT NOT NULL,
        nickname TEXT,
        mensajes INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, user_id, semana)
    );
    """,
    #18: logros desbloqueados por cada miembro (el catálogo está en bot/datos/logros.json)
    """
    CREATE TABLE logros (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        clave TEXT NOT NULL,
        cuando INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id, clave)
    );
    """,
    #19: cuántas preguntas ha hecho cada persona a la IA cada día (para el límite diario)
    """
    CREATE TABLE ia_uso (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        dia TEXT NOT NULL,
        usos INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, user_id, dia)
    );
    """,
    #20: el reto semanal de construcción: el tema de cada semana, las entregas y los votos
    """
    CREATE TABLE retos (
        com_id TEXT NOT NULL,
        semana TEXT NOT NULL,
        tema TEXT NOT NULL,
        chat_id TEXT NOT NULL,
        cerrado INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, semana)
    );
    CREATE TABLE reto_entregas (
        com_id TEXT NOT NULL,
        semana TEXT NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        enlace TEXT NOT NULL,
        entregada INTEGER NOT NULL,
        PRIMARY KEY (com_id, semana, user_id)
    );
    CREATE TABLE reto_votos (
        com_id TEXT NOT NULL,
        semana TEXT NOT NULL,
        votante_id TEXT NOT NULL,
        autor_id TEXT NOT NULL,
        PRIMARY KEY (com_id, semana, votante_id)
    );
    """,
    #21: lo que cada uno lleva puesto en su perfil: una fila por ranura (titulo, mascota, fondo,
    #marco, insignia1..3, favorito). Se copian aquí el título y la mascota de usuarios; esas dos
    #columnas ya no se usan, pero no se borran porque DROP COLUMN falla en los SQLite antiguos
    """
    CREATE TABLE equipado (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        ranura TEXT NOT NULL,
        clave TEXT NOT NULL,
        PRIMARY KEY (com_id, user_id, ranura)
    );
    INSERT INTO equipado (com_id, user_id, ranura, clave)
        SELECT com_id, user_id, 'titulo', titulo FROM usuarios WHERE titulo IS NOT NULL;
    INSERT INTO equipado (com_id, user_id, ranura, clave)
        SELECT com_id, user_id, 'mascota', mascota FROM usuarios WHERE mascota IS NOT NULL;
    """,
    #22: colección de mobs (!explorar): cuántos tiene cada uno de cada mob (normales y
    #brillantes), cuántas exploraciones pagó cada día y los intercambios que esperan respuesta
    #(uno por persona que lo recibe; caducan solos)
    """
    CREATE TABLE coleccion (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        mob TEXT NOT NULL,
        cantidad INTEGER NOT NULL DEFAULT 0,
        brillantes INTEGER NOT NULL DEFAULT 0,
        primera INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id, mob)
    );
    CREATE TABLE exploraciones_pagadas (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        dia TEXT NOT NULL,
        veces INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id, dia)
    );
    CREATE TABLE intercambios (
        com_id TEXT NOT NULL,
        para_id TEXT NOT NULL,
        para_nick TEXT,
        de_id TEXT NOT NULL,
        de_nick TEXT,
        da TEXT NOT NULL,
        pide TEXT NOT NULL,
        caduca INTEGER NOT NULL,
        PRIMARY KEY (com_id, para_id)
    );
    """,
    #23: jefes comunitarios: cada combate (estado: activo, vencido o escapado), el daño que hizo
    #cada uno y los golpes que aún no se han contado en el chat (se anuncian juntos)
    """
    CREATE TABLE jefes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        chat_id TEXT NOT NULL,
        jefe TEXT NOT NULL,
        vida_max INTEGER NOT NULL,
        vida INTEGER NOT NULL,
        aparece INTEGER NOT NULL,
        termina INTEGER NOT NULL,
        ultimo_contraataque INTEGER NOT NULL,
        estado TEXT NOT NULL DEFAULT 'activo'
    );
    CREATE TABLE jefe_luchadores (
        jefe_id INTEGER NOT NULL REFERENCES jefes(id),
        user_id TEXT NOT NULL,
        nickname TEXT,
        dano INTEGER NOT NULL DEFAULT 0,
        ultimo_golpe INTEGER NOT NULL DEFAULT 0,
        aturdido_hasta INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (jefe_id, user_id)
    );
    CREATE TABLE jefe_golpes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        jefe_id INTEGER NOT NULL REFERENCES jefes(id),
        nickname TEXT,
        dano INTEGER NOT NULL,
        critico INTEGER NOT NULL
    );
    """,
    #24: Bigotes como mascota de la comunidad: cómo está en cada comunidad (de 0 a 100, se
    #guarda el valor y cuándo, y lo que ha bajado desde entonces se calcula al leerlo) y cuántas
    #veces le ha cuidado cada miembro
    """
    CREATE TABLE gatito (
        com_id TEXT PRIMARY KEY,
        comida REAL NOT NULL,
        animo REAL NOT NULL,
        pelo REAL NOT NULL,
        cuando INTEGER NOT NULL
    );
    CREATE TABLE gatito_cuidados (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        veces INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #25: la granja: lo que hay plantado en cada parcela de cada uno y cuándo estará listo, y
    #cuántas veces ha cosechado cada uno (para los logros)
    """
    CREATE TABLE granja (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        parcela INTEGER NOT NULL,
        cultivo TEXT NOT NULL,
        listo INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id, parcela)
    );
    CREATE TABLE granja_cosechas (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        veces INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #26: lo que ha regalado cada uno cada día con !dar (en esmeraldas; los materiales cuentan
    #por lo que valen), para el límite diario
    """
    CREATE TABLE regalado (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        dia TEXT NOT NULL,
        valor INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id, dia)
    );
    """,
    #27: temporadas (una por mes, "2026-12"): los puntos de cada uno, hasta qué premio del pase
    #ha cobrado, y el podio de cada temporada ya cerrada
    """
    CREATE TABLE temporada_puntos (
        com_id TEXT NOT NULL,
        temporada TEXT NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        puntos INTEGER NOT NULL DEFAULT 0,
        cobrado INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, temporada, user_id)
    );
    CREATE TABLE temporada_podio (
        com_id TEXT NOT NULL,
        temporada TEXT NOT NULL,
        puesto INTEGER NOT NULL,
        user_id TEXT,
        nickname TEXT,
        puntos INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, temporada, puesto)
    );
    """,
    #28: clanes: cada clan (con su banco, que solo sube), quién es de cuál (cada uno, de uno
    #como mucho) y las invitaciones que esperan respuesta (una por persona; caducan solas)
    """
    CREATE TABLE clanes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        nombre TEXT NOT NULL,
        lider_id TEXT NOT NULL,
        banco INTEGER NOT NULL DEFAULT 0,
        creado INTEGER NOT NULL
    );
    CREATE UNIQUE INDEX clanes_nombre ON clanes (com_id, nombre COLLATE NOCASE);
    CREATE TABLE clan_miembros (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        clan_id INTEGER NOT NULL REFERENCES clanes(id),
        nickname TEXT,
        donado INTEGER NOT NULL DEFAULT 0,
        desde INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id)
    );
    CREATE TABLE clan_invitaciones (
        com_id TEXT NOT NULL,
        para_id TEXT NOT NULL,
        clan_id INTEGER NOT NULL REFERENCES clanes(id),
        caduca INTEGER NOT NULL,
        PRIMARY KEY (com_id, para_id)
    );
    CREATE TABLE clan_ganadores (
        com_id TEXT NOT NULL,
        temporada TEXT NOT NULL,
        clan_id INTEGER,
        nombre TEXT,
        PRIMARY KEY (com_id, temporada)
    );
    """,
    #29: mensajes por hora del día (hora de la comunidad) de cada semana, para !estadisticas
    """
    CREATE TABLE actividad_horas (
        com_id TEXT NOT NULL,
        semana TEXT NOT NULL,
        hora INTEGER NOT NULL,
        mensajes INTEGER NOT NULL,
        PRIMARY KEY (com_id, semana, hora)
    );
    """,
    #30: la expedición en marcha de cada uno (!expedicion): la zona, los encuentros que le han
    #tocado (en JSON), por cuál va y el botín que lleva (en JSON; se entrega al volver)
    """
    CREATE TABLE expediciones (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        zona TEXT NOT NULL,
        encuentros TEXT NOT NULL,
        paso INTEGER NOT NULL DEFAULT 0,
        botin TEXT NOT NULL DEFAULT '{}',
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #31: títulos de AltAmino (los de colores del perfil) que Bigotes tiene que poner: se apuntan
    #al ganarlos y se ponen cuando Bigotes es staff y el ajuste titulos-amino está encendido
    """
    CREATE TABLE titulos_amino (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        titulo TEXT NOT NULL,
        color TEXT NOT NULL,
        puesto INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, user_id, titulo)
    );
    """,
    #32: a quién ha pedido seguir Bigotes en cada comunidad (bien: si AltAmino lo aceptó), para
    #no volver a pedirlo
    """
    CREATE TABLE seguidos (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        cuando INTEGER NOT NULL,
        bien INTEGER NOT NULL DEFAULT 1,
        PRIMARY KEY (com_id, user_id)
    );
    """,
    #33: moderación. El registro de todo (reportes, avisos del automod, acciones del staff), las
    #palabras prohibidas y los sitios a los que se puede enlazar
    """
    CREATE TABLE moderacion (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        nickname TEXT,
        tipo TEXT NOT NULL,
        motivo TEXT NOT NULL DEFAULT '',
        texto TEXT,
        por_id TEXT,
        por_nick TEXT,
        chat_id TEXT,
        cuando INTEGER NOT NULL
    );
    CREATE INDEX moderacion_persona ON moderacion (com_id, user_id);
    CREATE TABLE filtro_palabras (
        com_id TEXT NOT NULL,
        palabra TEXT NOT NULL,
        PRIMARY KEY (com_id, palabra)
    );
    CREATE TABLE enlaces_permitidos (
        com_id TEXT NOT NULL,
        dominio TEXT NOT NULL,
        PRIMARY KEY (com_id, dominio)
    );
    """,
    #34: los blogs de la comunidad que Bigotes ya ha visto (para dar like solo a los nuevos)
    """
    CREATE TABLE blogs_vistos (
        com_id TEXT NOT NULL,
        blog_id TEXT NOT NULL,
        visto INTEGER NOT NULL,
        PRIMARY KEY (com_id, blog_id)
    );
    """,
    #35: !botlog: lo que se escribe en los chats (unas horas) y lo que se borró
    """
    CREATE TABLE botlog_mensajes (
        com_id TEXT NOT NULL,
        chat_id TEXT NOT NULL,
        message_id TEXT NOT NULL,
        autor_id TEXT NOT NULL,
        autor TEXT NOT NULL,
        texto TEXT NOT NULL,
        enviado INTEGER NOT NULL,
        PRIMARY KEY (com_id, message_id)
    );
    CREATE INDEX botlog_mensajes_chat ON botlog_mensajes (com_id, chat_id, enviado);
    CREATE TABLE botlog_borrados (
        com_id TEXT NOT NULL,
        chat_id TEXT NOT NULL,
        message_id TEXT NOT NULL,
        autor_id TEXT NOT NULL,
        autor TEXT NOT NULL,
        texto TEXT NOT NULL,
        enviado INTEGER NOT NULL,
        borrado INTEGER NOT NULL,
        por_moderacion INTEGER NOT NULL,
        avisado INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (com_id, message_id)
    );
    CREATE INDEX botlog_borrados_chat ON botlog_borrados (com_id, chat_id, enviado);
    CREATE TABLE botlog_avisos (
        com_id TEXT NOT NULL,
        chat_id TEXT NOT NULL,
        message_id TEXT NOT NULL,
        enviado INTEGER NOT NULL,
        PRIMARY KEY (com_id, message_id)
    );
    CREATE INDEX botlog_avisos_enviado ON botlog_avisos (com_id, enviado);
    """,
    #36: fichas de rol (!ficha): los personajes de cada miembro, con sus datos (JSON: [[campo, valor]])
    """
    CREATE TABLE fichas (
        com_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        clave TEXT NOT NULL,
        nombre TEXT NOT NULL,
        campos TEXT NOT NULL DEFAULT '[]',
        creada INTEGER NOT NULL,
        PRIMARY KEY (com_id, user_id, clave)
    );
    CREATE INDEX fichas_clave ON fichas (com_id, clave);
    """,
    #37: las publicaciones (blogs, encuestas, quizzes, wikis y chats públicos) que el automod ya
    #ha revisado; clave: "tipo:id"
    """
    CREATE TABLE publicaciones_vistas (
        com_id TEXT NOT NULL,
        clave TEXT NOT NULL,
        visto INTEGER NOT NULL,
        PRIMARY KEY (com_id, clave)
    );
    """,
]
