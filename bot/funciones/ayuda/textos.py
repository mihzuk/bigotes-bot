"""La ayuda: el menú por secciones, la sección del staff y los detalles de cada comando."""

from bot.dibujo.estilo import (
    CIERRE_MENU,
    LINEA_VACIA,
    VIÑETA,
    bloque,
    centrado,
    encabezado,
    fila_menu,
    seccion,
    seccion_menu,
)
from bot.funciones.comunidad.presentaciones import PREPARACIONES_AL_DIA as PREPARACIONES
from bot.textos.base import NOMBRE_BOT, P

#la ayuda va por secciones, cada una con su comando: !ayuda-comunidad, !ayuda-juegos...
#clave -> (título, de qué va, filas (comando, descripción corta))
SECCIONES_AYUDA = {
    "comunidad": ("Comunidad", "reglas, perfiles, cumpleaños y rankings", [
        (f"{P}reglas", "las reglas de la comunidad"),
        (f"{P}staff", "quién es el staff"),
        (f"{P}logros", "tus insignias"),
        (f"{P}perfil", "tu tarjeta, o la de @alguien"),
        (f"{P}cumple 15/03", "apunto tu cumple y te felicito"),
        (f"{P}seguir", "te sigo en AltAmino"),
        (f"{P}cumples", "los cumpleaños de esta semana"),
        (f"{P}gracias @alguien", "le das un punto de gracias"),
        (f"{P}unete enlace", "me llevas a otro chat"),
        (f"{P}top-gracias", "los más agradecidos"),
        (f"{P}top-rep", "los de más reputación"),
        (f"{P}top-actividad", "los más activos de la semana"),
        (f"{P}top-check", "los de más días de check-in"),
        (f"{P}top-quiz", "los mejores en los quizzes"),
        (f"{P}temporada", "tus puntos del mes y sus premios"),
        (f"{P}clan", "tu clan: crear, invitar, donar..."),
        (f"{P}clanes", "la clasificación de clanes"),
    ]),
    "juegos": ("Juegos", "trivia, ship, ruleta y más", [
        (f"{P}trivia", "preguntas del tema de la comunidad"),
        (f"{P}juegos", "ajedrez, damas, dominó, ocho loco..."),
        (f"{P}reto 3raya @alguien", "le retas a una partida"),
        (f"{P}ahorcado", "adivina palabras del tema"),
        (f"{P}encadenada", "cada palabra empieza por la última letra"),
        (f"{P}queprefieres", "un dilema para votar"),
        (f"{P}top-trivia", "los que más aciertan"),
        (f"{P}ship @a @b", "¿hacen buena pareja?"),
        (f"{P}8ball pregunta", "te responde mi bola mágica"),
        (f"{P}ruleta", "a ver qué te toca"),
        (f"{P}server dirección", "¿está encendido ese servidor?"),
        (f"{P}wiki algo", "lo busco en la wiki"),
        (f"{P}nether x y z", "dónde poner el portal"),
        (f"{P}dado", "tiro un dado con la patita"),
        (f"{P}consejo", "un consejo curioso"),
        (f"{P}creeper", "...ssssss"),
    ]),
    "roleplay": ("Roleplay", "abrazos, regalos y más", [
        (f"{P}abrazar @alguien", "un abrazo"),
        (f"{P}acariciar @alguien", "como a un lobo"),
        (f"{P}chocar @alguien", "chocad esos cinco"),
        (f"{P}saludar @alguien", "hola desde una torre"),
        (f"{P}regalar @alguien", "un regalo sorpresa"),
        (f"{P}pastel @alguien", "compartid un pastel"),
        (f"{P}proteger @alguien", "fuera, monstruos"),
        (f"{P}domesticar @alguien", "un hueso y listo"),
        (f"{P}golpear @alguien", "con espada de madera"),
        (f"{P}empujar @alguien", "al lago, con cariño"),
        (f"{P}flecha @alguien", "de juguete, tranquilo"),
        (f"{P}bola @alguien", "una bola de nieve"),
        (f"{P}bailar", "sin mención; también llorar, dormir, comer..."),
        (f"{P}casarse @alguien", "le pides matrimonio"),
        (f"{P}bloquear @alguien", "que no te haga roleplay"),
        (f"{P}ficha", "las fichas de tus personajes de rol"),
    ]),
    "economia": ("Economía", "esmeraldas, diario y tienda", [
        (f"{P}diario", "esmeraldas gratis cada día"),
        (f"{P}minar", "piedra, hierro, diamantes..."),
        (f"{P}pescar", "peces y alguna sorpresa"),
        (f"{P}talar", "troncos y manzanas"),
        (f"{P}granja", "tus parcelas y las semillas"),
        (f"{P}plantar trigo", "lo recoges en unas horas"),
        (f"{P}cosechar", "recoge lo que esté listo"),
        (f"{P}expedicion mina", "una aventura (o nether, o end)"),
        (f"{P}inventario", "lo que llevas encima"),
        (f"{P}vender diamante 2", "vendes materiales (o todo)"),
        (f"{P}recetas", "lo que se puede craftear"),
        (f"{P}craftear palos", "fabricas herramientas y más"),
        (f"{P}misiones", "tus misiones de hoy"),
        (f"{P}esmeraldas", "tu saldo o el de @alguien"),
        (f"{P}top-esmeraldas", "los más ricos"),
    ]),
    "casino": ("Casino", "tragaperras, rasca, rueda y blackjack", [
        (f"{P}rueda", "gratis una vez al día"),
        (f"{P}tragaperras 10", "apuestas 10 y tiras"),
        (f"{P}rasca", "un cartón por 20 esmeraldas"),
        (f"{P}blackjack 50", "apuestas 50 contra Bigotes"),
    ]),
    "tienda": ("Tienda y mercado", "títulos, mascotas y comercio", [
        (f"{P}tienda", "títulos y mascotas a la venta"),
        (f"{P}comprar lobo", "compras algo de la tienda"),
        (f"{P}mascota", "tu mascota hace algo"),
        (f"{P}dar @alguien 50", "le regalas 50 esmeraldas"),
        (f"{P}mercado", "compra y vende a otros"),
    ]),
    "coleccion": ("Colección de mobs", "explora y colecciona todos los mobs", [
        (f"{P}explorar", "sal a buscar mobs"),
        (f"{P}coleccion", "tu álbum o el de @alguien"),
        (f"{P}mob creeper", "la ficha de ese mob"),
        (f"{P}liberar zombi 2", "cambias repetidos por esmeraldas"),
        (f"{P}intercambiar @alguien", "os cambiáis mobs"),
        (f"{P}favorito creeper", "sale en tu perfil"),
        (f"{P}adivina", "el chat adivina qué mob es"),
        (f"{P}top-coleccion", "los mejores coleccionistas"),
    ]),
    "bigotes": ("Bigotes", "cuida al gato de la comunidad", [
        (f"{P}gatito", "cómo está Bigotes"),
        (f"{P}alimentar", "dale un pescado"),
        (f"{P}jugar", "juega con él"),
        (f"{P}cepillar", "déjale el pelo brillante"),
    ]),
    "jefes": ("Jefes", "lucha con todo el chat contra los jefes", [
        (f"{P}atacar", "pégale al jefe del chat"),
        (f"{P}jefe", "su vida y quién va ganando"),
        (f"{P}top-jefes", "los mejores cazajefes"),
    ]),
    "perfil": ("Tu perfil", "fondos, marcos, insignias y títulos", [
        (f"{P}perfil", "tu tarjeta"),
        (f"{P}tienda fondos", "paisajes para tu tarjeta"),
        (f"{P}tienda marcos", "marcos para tu foto"),
        (f"{P}vistazo fondo oceano", "te lo pruebas antes de comprar"),
        (f"{P}fondo", "cambia el fondo de tu tarjeta"),
        (f"{P}marco", "cambia el marco de tu foto"),
        (f"{P}titulo", "el título que sale bajo tu nombre"),
        (f"{P}insignias", "elige las 3 que se ven"),
        (f"{P}armario", "todo lo que tienes"),
    ]),
    "utilidades": ("Utilidades", "charla, afk, citas, sugerencias y tags", [
        (f"{P}bigotes pregunta", "charla conmigo"),
        (f"{P}version", "versión actual de Bigotes"),
        (f"{P}ping", "si estoy despierto y cuánto tardo"),
        (f"{P}uptime", "cuánto llevo encendido"),
        (f"{P}coas", "anfitrión y coanfitriones del chat"),
        (f"{P}enlace https://...", "te digo qué hay en ese enlace"),
        (f"{P}afk motivo", "aviso de que no estás"),
        (f"{P}cita", "respondiendo a un mensaje, lo guardo"),
        (f"{P}sugerir idea", "se la mando al staff"),
        (f"{P}tags", "respuestas que creó el staff"),
    ]),
    "salas": ("Sala de proyección", "vídeos y música de YouTube", [
        (f"{P}proyectar", "abre la sala del chat"),
        (f"{P}poner canción", "la busco en YouTube y la pongo"),
        (f"{P}cola", "lo que suena y lo que viene"),
        (f"{P}quitar 2", "quita ese vídeo de la cola"),
        (f"{P}siguiente", "pasa al siguiente vídeo"),
        (f"{P}pausa", "pausa el vídeo"),
        (f"{P}reanudar", "sigue donde se quedó"),
    ]),
    "voz": ("Voz de Bigotes", "notas de voz con lo que escribas", [
        (f"{P}voz texto", "te lo digo en una nota de voz"),
        (f"{P}voces", "las voces que tengo"),
    ]),
    "eventos": ("Eventos", "encuestas, sorteos y recordatorios", [
        (f"{P}encuesta", "pregunta / opción / opción: abre una"),
        (f"{P}votar 2", "votas en la encuesta del chat"),
        (f"{P}participar", "apúntate al sorteo del chat"),
        (f"{P}recordar 30m texto", "te lo recuerdo pasado ese tiempo"),
        (f"{P}eventos", "lo que viene en la comunidad"),
        (f"{P}voy", "apúntate al próximo evento"),
        (f"{P}resumen", "lo mejor de la semana"),
        (f"{P}desafio", "el reto creativo de la semana"),
        (f"{P}entregar enlace", "entregas tu creación al reto"),
        (f"{P}entregas", "las de esta semana"),
        (f"{P}votarreto 2", "votas una entrega (fin de semana)"),
        (f"{P}dato", "un dato curioso del tema"),
    ]),
}
#solo para líderes y curadores
SECCION_STAFF = ("Staff", "herramientas para moderar", [
    (f"{P}estado", "cómo estoy funcionando"),
    (f"{P}estadisticas", "cómo va la comunidad esta semana"),
    (f"{P}monedas", "mis monedas de AltAmino"),
    (f"{P}check-in", "el check-in y la lotería de hoy, ya"),
    (f"{P}aspecto", "mi color, efecto y nota del perfil"),
    (f"{P}rol activar", "el modo rol del chat (desactivar lo apaga)"),
    (f"{P}narrar texto", "lo cuento como el narrador"),
    (f"{P}anuncio texto", "lo fijo como anuncio del chat"),
    (f"{P}fondo-chat", "respondiendo a una imagen, la pongo de fondo"),
    (f"{P}borrados", "mensajes borrados del chat"),
    (f"{P}sorteo 30m premio", "abre un sorteo"),
    (f"{P}sortear", "termina el sorteo ya"),
    (f"{P}salir", "me voy de este chat"),
    (f"{P}chats", "mis chats (y salir de los que sobren)"),
    (f"{P}modlog aquí", "los avisos de moderación llegan aquí"),
    (f"{P}botlog aquí", "los mensajes borrados llegan aquí"),
    (f"{P}historial @alguien", "sus avisos y sanciones automáticas"),
    (f"{P}filtro", "añadir o quitar palabras prohibidas"),
    (f"{P}enlaces", "permitir o quitar sitios"),
    (f"{P}novedades aquí", "aviso de versiones nuevas del juego"),
    (f"{P}novedades-bigotes aquí", "aviso de versiones nuevas de Bigotes"),
    (f"{P}mantenimiento motivo", "aviso en mis chats y me apago"),
    (f"{P}jefe aquí", "los jefes salen en este chat"),
    (f"{P}config", "mis ajustes, por apartados"),
    (f"{P}presentacion", "preparo mi blog de presentación"),
    (f"{P}publicaciones", "ver o borrar lo que publiqué"),
    (f"{P}regla", "añadir, editar o quitar normas"),
    (f"{P}bienvenida", "el texto de bienvenida (chat y muro)"),
    (f"{P}despedida", "el texto de despedida"),
    (f"{P}comandos", "apagar o encender secciones y comandos"),
    (f"{P}chat", "lo mismo, pero solo en este chat"),
    (f"{P}evento 5/12 18:00 título", "creas un evento"),
    (f"{P}sugerencias", "las pendientes (o aquí)"),
    (f"{P}sugerencia aceptar 3", "respondes a una (o rechazar 3)"),
    (f"{P}desafio aquí", "el reto semanal en este chat"),
    (f"{P}dato aquí", "el dato del día en este chat"),
])

#más detalles de cada comando, para !ayuda <comando>
DETALLES_AYUDA = {
    "chat": f"{P}chat (staff) es como {P}comandos pero solo para el chat donde lo escribes: {P}chat apagar casino, "
            f"{P}chat encender casino, {P}chat solo juegos casino (aquí solo esas secciones, para un chat de juegos) "
            f"y {P}chat todo (como el resto de la comunidad). {P}chat solo dice cómo está.",
    "seguir": f"{P}seguir: Bigotes te sigue en AltAmino. {P}dejar-de-seguir lo deshace. Solo a quien lo pide: "
              f"seguir a todos los miembros solo, el staff lo enciende con {P}config seguir si.",
    "voz": f"{P}voz y un texto lo digo en una nota de voz (hasta 200 letras). Con otra voz: {P}voz ardilla "
           f"hola; {P}voces las enseña. No digo groserías, insultos, palabras prohibidas ni enlaces, y cada "
           f"persona espera un minuto entre notas. El staff la enciende con {P}config voz si.",
    "proyectar": f"{P}proyectar abre la sala de proyección del chat (entra desde el chat para verla). "
                 f"{P}proyectar y una canción la abre y la pone. {P}proyectar cerrar la cierra (quien la abrió "
                 f"o el staff). Tengo que ser anfitrión o coanfitrión del chat. El staff la enciende con {P}config salas si.",
    "poner": f"{P}poner y el nombre de una canción o vídeo lo busca en YouTube y lo pone en la sala (si no hay "
             f"sala, la abre). También vale el enlace. Si ya suena algo, va a la cola y empieza solo al "
             f"acabar el anterior. Si no suena nada en 3 minutos (o 10 en pausa), la sala se cierra sola.",
    "quitar": f"{P}quitar 2 quita el vídeo número 2 de {P}cola. Solo quien lo puso o el staff.",
    "bienvenida": f"{P}bienvenida (staff) enseña cómo está. {P}bienvenida chat y el texto cambia la del chat, "
                  f"y {P}bienvenida muro la del muro. Puedes usar {{usuario}}, {{normas}}, {{staff}} (o {{lideres}} y {{curadores}} por separado), y "
                  f"varias líneas. {P}bienvenida probar te la enseña y {P}bienvenida restaurar vuelve a la de "
                  f"siempre. Se apaga con {P}config bienvenida-chat no.",
    "comandos": f"{P}comandos (staff) enseña qué secciones están encendidas. {P}comandos apagar casino "
                f"apaga una sección entera y {P}comandos apagar ruleta, un comando suelto: no salen en "
                f"{P}ayuda ni se pueden usar en esta comunidad. {P}comandos encender casino lo vuelve a "
                "encender. Los comandos del staff no se apagan.",
    "despedida": f"{P}despedida texto ¡Hasta pronto, {{usuario}}! (staff) cambia la despedida del chat. "
                 f"{P}despedida probar la enseña y {P}despedida restaurar vuelve a la de siempre. Se enciende "
                 f"con {P}config despedida si.",
    #la primera línea va sin código: ayuda_comando le pone [C] delante
    "modlog": f"{P}modlog aquí: los avisos de moderación (texto, raids e imágenes) llegan a este "
              f"chat; {P}modlog no lo quita.\n"
              "[I]Mejor un chat privado del staff.\n"
              "[CU]Qué vigilo\n"
              f"{VIÑETA} los mensajes: {P}ayuda automod\n"
              f"{VIÑETA} las imágenes: {P}ayuda imagenes",
    "automod": f"El automod vigila los mensajes. Enciéndelo con {P}config automod si y elige los "
               "filtros: palabras, enlaces, flood, menciones y mayúsculas.\n"
               "[CU]Qué hago al detectar algo\n"
               f"{VIÑETA} {P}config automod-borrar si: borro el mensaje\n"
               f"{VIÑETA} {P}config automod-expulsar si: echo a las cuentas nuevas que hagan flood o "
               "pongan enlaces no permitidos\n"
               "[CU]Oleadas de cuentas\n"
               f"{VIÑETA} {P}config anti-raid si: aviso si entran muchas cuentas nuevas de golpe\n"
               f"{VIÑETA} {P}config anti-raid-silencio si: además pongo en solo lectura los chats "
               "públicos donde soy anfitrión o coanfitrión\n"
               "[CU]Blogs, encuestas, quizzes, wikis y chats públicos\n"
               f"{VIÑETA} {P}config automod-publicaciones si: reviso lo nuevo cada 2 min (texto, imágenes "
               "y oleadas de publicaciones)\n"
               f"{VIÑETA} automod-publicaciones-accion: avisar, ocultar, advertir, strike o banear; por el "
               "texto, como mucho strike\n"
               f"{VIÑETA} todo esto y las imágenes están en {P}config publicaciones",
    "imagenes": f"Dos guardias, que se encienden en {P}config:\n"
                "[CU]Ráfagas\n"
                f"{VIÑETA} anti-raid-imagenes si: aviso si llegan 6 imágenes de 2 cuentas en 30 s "
                "(cuento cuántas, no qué son)\n"
                f"{VIÑETA} anti-raid-imagenes-borrar si: borro hasta 50 de esa ráfaga\n"
                "[CU]Contenido NSFW/NSFL\n"
                f"{VIÑETA} anti-raid-imagenes-clasificar si: miro cada imagen\n"
                f"{VIÑETA} anti-raid-imagenes-accion: avisar, borrar, advertir, strike de 1 h, "
                "expulsar o banear; desde advertir también borro la imagen (≥80%)\n"
                f"{VIÑETA} el ban pide dos imágenes distintas de la misma cuenta, ambas ≥99,9%, "
                "en 15 min\n"
                "[CB]Ojo\n"
                "[I]No es fiable al 100%: puede omitir imágenes o marcar alguna sana. Empieza en "
                "avisar y mira el modlog antes de subir a banear.\n"
                "[I]Borrar pide curador o líder; sancionar, líder. Nunca toco a cuentas del staff.\n"
                "[I]Tras cada reinicio descargo un modelo de unos 106 MiB. Las imágenes se miran en "
                "memoria (hasta 4 fotogramas de un GIF): no se guardan ni salen a ningún servicio.",
    "botlog": f"{P}botlog aquí (staff): guardo unas horas lo que se escribe en los chats de grupo y "
              "públicos donde estoy y, cuando alguien borra un mensaje, lo cuento en este chat (el mismo "
              f"registro de {P}modlog). {P}botlog horas 12 cambia cuánto lo guardo (de 1 a 24); pasadas "
              "esas horas lo borro todo, también mis avisos de este chat. "
              f"{P}botlog apagar lo apaga y borra todo lo guardado. Los chats privados no se guardan.",
    "historial": f"{P}historial @alguien (staff): avisos de texto, clasificaciones NSFW/NSFL y acciones "
                 "automáticas anotadas por Bigotes. AltAmino conserva además sus advertencias, strikes y "
                 "baneos en el historial nativo de moderación.",
    "filtro": f"{P}filtro añadir palabra, {P}filtro quitar palabra o {P}filtro (staff). Vale una frase. "
              "Las detecta aunque las escriban con tildes, números (h0l4) o letras repetidas.",
    "enlaces": f"{P}enlaces permitir youtube.com, {P}enlaces quitar youtube.com o {P}enlaces (staff): los "
               "sitios a los que se puede enlazar sin que salte el automod.",
    "desafio": f"Cada lunes hay un tema creativo. Entrega hasta el viernes con {P}entregar y el enlace a "
            f"tu blog o foto; el fin de semana se vota con {P}votarreto y el número ({P}entregas las muestra). "
            "Quien gane se lleva 300 esmeraldas y el título «Artista de la semana», y todo el que "
            f"participe gana 25. Staff: {P}desafio aquí, {P}desafio no y {P}desafio tema texto.",
    "dato": f"Un dato curioso del tema de la comunidad. Con {P}dato aquí (staff), uno cada día a mediodía en ese chat.",
    "wiki": f"{P}wiki ajolote busca en la Minecraft Wiki en español y te da el resumen con el enlace.",
    "nether": f"{P}nether 800 64 -240 pasa coordenadas de la Superficie al Nether (se divide entre 8). "
              f"{P}superficie hace lo contrario. La altura es opcional.",
    "superficie": f"{P}superficie 100 64 -30 pasa coordenadas del Nether a la Superficie (se multiplica por 8).",
    "bigotes": f"Pregúntame lo que quieras ({P}bigotes cómo hago un portal) o menciona a Bigotes. "
               "Contesto con IA, así que puedo equivocarme; hay un límite de preguntas al día. "
               f"{P}bigotes olvidar borra lo que recuerdo de esta charla.",
    "perfil": f"Con {P}perfil ves tu ficha. Con {P}perfil @alguien, la suya. "
              f"{P}perfil texto la da escrita.",
    "top": f"Rankings: {P}top-rep, {P}top-actividad (semana), {P}top-dia, {P}top-semana, "
           f"{P}top-check, {P}top-quiz, {P}top-trivia y {P}top-mensajes. {P}top solo es "
           "la reputación.",
    "top-actividad": "Los más activos de la semana en AltAmino. Para hoy: " + f"{P}top-dia.",
    "top-mensajes": "Los que más mensajes han escrito con Bigotes delante.",
    "top-quiz": "Sale cuando haya quizzes en la comunidad.",
    "trivia": "Responde con la letra (a, b, c, d) o con la respuesta. Solo vale tu primer "
              f"intento y hay 30 segundos. Por temas: {P}trivia historia, por ejemplo "
              "(cada comunidad tiene los suyos).",
    "encuesta": f"{P}encuesta ¿Mejor estación? / Verano / Invierno. De 2 a 6 opciones.",
    "votar": f"{P}votar 2 o {P}votar desierto. {P}resultados para ver cómo va y {P}cerrar "
             "para acabarla (quien la creó o el staff).",
    "participar": f"Te apunta al sorteo abierto. {P}sorteo te dice el premio y cuánto falta.",
    "recordar": f"{P}recordar 30m regar el trigo. {P}recordatorios para ver los tuyos y "
                f"{P}olvidar 1 para quitar uno. El tiempo puede ser 30m, 2h, 1d o 1h30m.",
    "sorteo": f"{P}sorteo 30m Un rango. Para varios ganadores: {P}sorteo 2h 3 Tres rangos.",
    "cumple": f"{P}cumple 15/03 guarda tu cumpleaños (solo el día y el mes) y ese día te "
              f"felicito en este chat. {P}cumple te dice cuál tengo apuntado y {P}cumple borrar "
              "lo quita.",
    "cumples": "Los cumpleaños de hoy y de los próximos 7 días.",
    "tragaperras": f"{P}tragaperras 50 apuesta 50 esmeraldas (de 5 a 1.000; sin número, 10). Tres iguales "
                   "pagan mucho, una pareja recupera algo y tres bombas... explotan.",
    "blackjack": f"{P}blackjack 50 y luego escribe pedir o plantarse. Bigotes se planta en 17; un "
                 "blackjack paga 3 a 2.",
    "rueda": "Gratis una vez al día (se reinicia a medianoche): de 10 a 250 esmeraldas.",
    "reto": f"{P}reto 3raya @alguien (o conecta4), con apuesta opcional: {P}reto 3raya @alguien 50. "
            f"Se contesta con {P}acepto o {P}rechazo. Se mueve escribiendo en el chat; {P}tablero lo "
            f"enseña y {P}rendirse abandona. Si alguien tarda 5 minutos en mover, pierde.",
    "acepto": f"Acepta el reto que te han hecho en este chat. {P}rechazo lo rechaza.",
    "rechazo": "Rechaza el reto que te han hecho (o retira el tuyo).",
    "tablero": "Enseña el tablero de la partida de este chat y a quién le toca.",
    "rendirse": "Abandona la partida: gana tu rival y se lleva la apuesta.",
    "ahorcado": f"Juega todo el chat: escribe una letra para probarla, o {P}resolver y la palabra. "
                "Seis vidas.",
    "resolver": f"{P}resolver gato prueba la palabra entera del ahorcado. Fallar quita una vida.",
    "logros": f"Insignias que se consiguen solas: escribiendo, acertando la trivia, recibiendo gracias, "
              f"juntando esmeraldas... {P}logros @alguien enseña las suyas.",
    "resumen": f"Lo mejor de la semana hasta ahora. El staff elige dónde se publica cada domingo por "
               f"la tarde con {P}resumen aquí ({P}resumen no lo quita).",
    "afk": f"{P}afk comiendo te marca como ausente. Si alguien te menciona, le aviso; al escribir "
           "otra vez, vuelves y te digo quién te buscó.",
    "version": f"{P}version muestra la versión instalada de Bigotes.",
    "cita": f"Responde a un mensaje con {P}cita para guardarlo. {P}cita sola saca una al azar y "
            f"{P}cita @alguien, una suya. El staff borra con {P}cita borrar 3.",
    "presentacion": (
        f"{P}presentacion preparar lee las preguntas del blog del tag configurado con "
        f"{P}config tag-presentacion (o el del código que añadas, lo último del enlace) y crea una vista previa donde las "
        "contesto yo, con mi foto y dos imágenes blancas detrás. La IA recibe las preguntas y los "
        f"títulos, no las respuestas largas ni las imágenes. El staff la revisa con {P}presentacion ver, "
        f"la publica como un blog nuevo del feed con {P}presentacion publicar o la descarta con "
        f"{P}presentacion cancelar. Me presento una sola vez por comunidad y preparo "
        f"{PREPARACIONES} vistas previas al día como mucho. Requiere {P}config ia si."
    ),
    "publicaciones": (
        f"{P}publicaciones enseña lo que he publicado en la comunidad (lo miro en AltAmino, así que "
        f"sale aunque alguien lo haya tocado desde la app). {P}publicaciones borrar 2 borra la segunda: "
        "primero te pido confirmación. Si era mi presentación, puedo volver a presentarme. Antes de "
        "publicar algo, miro mis blogs y no repito uno con el mismo título o el mismo texto."
    ),
    "sugerir": f"{P}sugerir un evento de parkour manda tu idea al staff. Te aviso cuando la miren.",
    "tags": f"Respuestas que crea el staff: {P}tag crear nombre texto y luego {P}nombre. "
            f"{P}tag borrar nombre lo quita.",
    "sugerencias": f"{P}sugerencias aquí hace que las nuevas lleguen a este chat. {P}sugerencias "
                   f"enseña las pendientes y {P}sugerencia aceptar 3 o rechazar 3 (con una nota) responde.",
    "eventos": f"Los próximos eventos con su número. Apúntate con {P}voy y el número, o {P}voy solo "
               f"para el próximo de este chat. {P}novoy para borrarte. Te aviso un día antes, una hora "
               "antes y al empezar.",
    "voy": f"{P}voy 3 te apunta al evento 3; {P}voy solo, al próximo de este chat. {P}novoy para borrarte.",
    "evento": f"{P}evento 5/12 18:00 Torneo de construcción crea un evento en este chat (con la hora de "
              f"la comunidad). {P}evento borrar 3 lo cancela y avisa a los apuntados.",
    "regla": f"{P}regla añadir texto pone una norma nueva, {P}regla editar 2 texto cambia la segunda, "
             f"{P}regla mover 3 1 sube la tercera al primer puesto, {P}regla quitar 2 quita la segunda y "
             f"{P}regla restaurar vuelve a las de siempre. Salen en {P}reglas y en la bienvenida. El "
             f"enlace al blog de normas se pone con {P}config normas.",
    "config": f"{P}config enseña los apartados y {P}config moderacion (o comunidad, bienvenidas, bigotes, "
              f"automatico, ia) los ajustes de uno. {P}config tarjetas cuenta para qué sirve, {P}config "
              f"tarjetas no lo cambia y {P}config tarjetas quitar lo deja como estaba. {P}config buscar muro "
              f"encuentra ajustes, {P}config restaurar bienvenidas deja un apartado como venía y {P}config "
              f"historial dice quién cambió qué. Cada comunidad tiene los suyos.",
    "mantenimiento": f"{P}mantenimiento actualizando funciones: aviso en mis chats, pongo el aviso "
                     "en mi biografía y me apago. Al encenderme otra vez, aviso de que he vuelto.",
    "diario": "Una vez al día. Si vienes días seguidos, la racha te da más esmeraldas.",
    "minar": f"Consigues materiales y luego hay que esperar 10 minutos. Igual con {P}pescar y "
             f"{P}talar. Véndelos con {P}vender.",
    "inventario": f"Tus esmeraldas y materiales, y lo que vale cada cosa. También {P}bolsa. "
                  f"Con @alguien, el suyo.",
    "recetas": f"Lo que se craftea y con qué. Las herramientas mejoran {P}minar, {P}pescar o "
               f"{P}talar para siempre: dan más y mejores cosas.",
    "craftear": f"{P}craftear palos (con 1 tronco), {P}craftear pico de hierro... Mira "
                f"{P}recetas para ver qué necesitas.",
    "misiones": "Tres misiones cada día, distintas para cada uno. Al completarlas ganas "
                "esmeraldas sin hacer nada más.",
    "comprar": f"{P}comprar lobo, {P}comprar leyenda o {P}comprar fondo oceano. Lo que compras se "
               f"pone solo; con {P}titulo, {P}mascota, {P}fondo y {P}marco cambias entre los que tengas.",
    "titulo": f"{P}titulo enseña los tuyos. {P}titulo leyenda se pone ese y {P}titulo quitar lo quita.",
    "expedicion": f"{P}expedicion mina (o nether, o end) te lleva de aventura: 3 encuentros y en cada uno "
                  f"eliges a o b con {P}elegir. El botín se entrega al volver; si algo sale mal, vuelves "
                  "con la mitad. Al Nether hace falta espada de hierro y al End, de diamante.",
    "elegir": f"Durante una {P}expedicion, elige lo que haces: {P}elegir a o {P}elegir b.",
    "granja": f"Tienes 3 parcelas. Planta con {P}plantar trigo (las semillas cuestan esmeraldas), espera "
              f"unas horas y recoge con {P}cosechar. Lo cosechado se vende con {P}vender.",
    "plantar": f"{P}plantar trigo, patatas, zanahorias, calabaza o sandía, en la primera parcela libre. "
               f"Cuanto más tarda, más vale. Mira las semillas en {P}granja.",
    "cosechar": f"Recoge todo lo que esté listo en tu {P}granja y lo guarda en tu {P}inventario.",
    "clan": f"{P}clan crear Los Valientes funda un clan (1.000 esmeraldas). El jefe invita con {P}clan "
            f"invitar @alguien (se contesta con {P}aceptar) y echa con {P}clan expulsar @alguien. "
            f"{P}clan donar 100 pone esmeraldas en el banco: sube el nivel y caben más miembros (no se "
            f"pueden sacar). {P}clan salir para irte. {P}clan @alguien enseña el clan de otro.",
    "clanes": "Los clanes compiten con los puntos de temporada de sus miembros. Al acabar el mes, cada "
              "miembro del mejor clan gana 300 esmeraldas.",
    "temporada": "Cada mes es una temporada: jugar da puntos (trivia, jefes, la colección, misiones, "
                 "cosechas, cuidar a Bigotes, el reto semanal) y con ellos cobras los premios del pase. Al "
                 "acabar el mes, el podio gana esmeraldas y los puntos vuelven a cero.",
    "gatito": "Bigotes es la mascota de toda la comunidad: tiene comida, ánimo y pelo, que bajan con "
              f"las horas. Si entre todos le tenéis feliz, el {P}diario de todos da un 20 % más.",
    "alimentar": f"Le das a Bigotes un pescado de tu inventario (sácalos con {P}pescar). Cada cuidado "
                 "se puede hacer una vez cada 2 horas y Bigotes te da 5 esmeraldas.",
    "jugar": "Juegas con Bigotes y le sube el ánimo. Una vez cada 2 horas.",
    "cepillar": "Cepillas a Bigotes y le brilla el pelo. Una vez cada 2 horas.",
    "atacar": f"Cuando aparece un jefe, todos le atacan con {P}atacar (una vez cada 30 segundos). Las "
              f"espadas pegan más fuerte y el escudo a veces para sus golpes: mira las {P}recetas. Hay 15 "
              "minutos para vencerlo; el botín se reparte según el daño de cada uno.",
    "jefe": f"{P}jefe enseña el jefe de este chat, su vida y quién va ganando. Staff: {P}jefe aquí elige "
            f"el chat donde aparecen solos (hasta 2 al día, si hay ambiente), {P}jefe no lo quita y "
            f"{P}jefe invocar (o {P}jefe invocar dragón) saca uno ahora.",
    "explorar": f"Sales a explorar y te encuentras un mob, que se queda en tu colección. Gratis cada "
                f"3 horas; si no quieres esperar, {P}explorar pagar cuesta 60 esmeraldas (hasta 10 veces al "
                "día). Hay mobs comunes, poco comunes, raros, épicos y legendarios, y a veces salen "
                "brillantes. Si los consigues todos, título y marco exclusivos.",
    "coleccion": f"Tu álbum de mobs, o el de otro con {P}coleccion @alguien. {P}top-coleccion, los mejores.",
    "adivina": "Enseño la cara de un mob a medias y quien primero escriba su nombre en el chat gana 15 "
               "esmeraldas. Cada 20 segundos doy una pista; al minuto, digo cuál era.",
    "mob": f"{P}mob warden enseña su ficha: rareza, dónde vive, un dato curioso y si lo tienes.",
    "liberar": f"{P}liberar zombi suelta un zombi repetido a cambio de esmeraldas ({P}liberar zombi 3 o "
               f"{P}liberar zombi todos). Siempre te quedas uno, y los brillantes no se liberan.",
    "intercambiar": f"{P}intercambiar @alguien creeper por enderman le ofrece tu creeper por su "
                    f"enderman. Tiene 2 minutos para {P}aceptar o {P}rechazar.",
    "favorito": f"{P}favorito creeper pone a tu mob favorito en tu tarjeta de {P}perfil. "
                f"{P}favorito quitar lo quita.",
    "fondo": f"{P}fondo enseña los tuyos. {P}fondo oceano se pone ese y {P}fondo quitar vuelve al "
             f"fondo de tu perfil de AltAmino. Se compran en la {P}tienda fondos.",
    "marco": f"{P}marco enseña los tuyos. {P}marco oro se pone ese y {P}marco quitar lo quita. "
             f"Se compran en la {P}tienda marcos.",
    "insignias": f"Tus insignias son tus {P}logros. En la tarjeta se ven 3: las últimas que "
                 f"conseguiste, o las que elijas con {P}insignias cerebrito artesano constante. "
                 f"{P}insignias auto vuelve a las últimas.",
    "armario": "Todo lo que tienes para tu perfil: títulos, mascotas, fondos y marcos. Lo puesto "
               "lleva ✓.",
    "vistazo": f"{P}vistazo fondo oceano o {P}vistazo marco oro: te enseño tu tarjeta con eso "
               "puesto, para que lo veas antes de comprarlo.",
    "mascota": f"{P}mascota hace que tu mascota haga algo. {P}mascota lobo cambia a otra de las tuyas.",
    "dar": f"{P}dar @alguien 50 le da 50 esmeraldas. Si tienes materiales, también se regalan. "
           "Cada día se puede regalar como mucho el valor de 1.000 esmeraldas.",
    "mercado": f"{P}mercado enseña las ofertas. {P}mercado vender diamante 3 100 pone 3 diamantes "
               f"a la venta por 100 esmeraldas. {P}mercado comprar 2 compra la oferta #2 y "
               f"{P}mercado quitar 2 retira la tuya. Hasta 3 ofertas por persona. Bigotes se queda un 5 % de "
               "cada venta.",
    "vender": f"{P}vender diamante 2, {P}vender carbón (todo el carbón) o {P}vender todo. "
              f"Mira lo que vale cada cosa en {P}inventario.",
    "server": f"{P}server mc.ejemplo.com dice si un servidor de Minecraft Java está encendido, "
              "cuántos juegan y su versión.",
    "novedades": f"{P}novedades aquí: aviso en este chat cuando sale una versión o snapshot de "
                 f"Minecraft. {P}novedades no lo quita.",
    "novedades-bigotes": f"{P}novedades-bigotes aquí elige este chat para los avisos de nuevas versiones "
                         f"de Bigotes. Actívalos con {P}config novedades-bigotes si. "
                         f"{P}novedades-bigotes no los quita.",
    "ayuda": f"{P}ayuda es el índice. Cada sección se abre con su comando: "
             + ", ".join(f"{P}ayuda-{clave}" for clave in SECCIONES_AYUDA)
             + f" (o {P}ayuda juegos). {P}ayuda y un comando explica ese comando.",
    "unete": f"Invítame a un chat desde la app (también por privado) y entro solo. O escribe {P}unete "
             "y el enlace de un chat público en un chat donde ya esté. "
             f"Para que me vaya de un chat, el staff o su anfitrión escribe allí {P}salir.",
    "chats": f"{P}chats (staff) es la lista numerada de mis chats: los públicos y los grupos privados "
             f"(los privados de dos solo se cuentan). {P}chats salir 3 me saca del 3 (o de varios: "
             f"{P}chats salir 3 5), despidiéndome antes. {P}chats salir privados me saca de todos los "
             "privados, de dos y de grupo (menos los de quien esté jugando al dominó o al ocho loco). "
             f"{P}chats limpiar 30 me saca de los públicos sin "
             "mensajes desde hace 30 días (nunca del chat donde lo escribes ni de los que tienen algo con «aquí»).",
    "ship": f"{P}ship @a @b mira cuánto pegan dos personas. Con una sola mención, tú y esa "
            "persona. El resultado de cada pareja es siempre el mismo, así que no vale repetir.",
    "8ball": f"{P}8ball ¿Me irá bien hoy? y la bola mágica de Bigotes te responde.",
    "bailar": f"Acciones sin mención: {P}bailar, {P}llorar, {P}dormir, {P}comer, {P}saltar y "
              f"{P}construir.",
    "casarse": f"{P}casarse @alguien. Tiene 5 minutos para {P}aceptar o {P}rechazar. "
               f"Sale en el perfil de los dos. {P}divorcio para separaros.",
    "ficha": f"{P}ficha nueva Lord Bigotes crea la ficha de un personaje (hasta 5 cada uno). "
             f"{P}ficha editar Lord Bigotes | Raza: gato | Edad: 3 le pone datos (o uno por línea; "
             f"«Edad:» sin nada lo quita). {P}ficha Lord Bigotes la enseña, {P}ficha tus fichas, "
             f"{P}ficha @alguien las de otro y {P}ficha borrar Lord Bigotes la borra.",
    "aspecto": f"{P}aspecto (staff) enseña mi color, efecto y nota del perfil. {P}aspecto color #FF8A3D "
               f"(o dos colores para un degradado), {P}aspecto efecto confetti, {P}aspecto nota 4h ¡De guardia! "
               f"(sin horas se queda). «quitar» en cualquiera lo quita.",
    "rol": f"{P}rol activar (staff) enciende el modo rol del chat: cada uno habla como su personaje de "
           f"AltAmino. {P}rol desactivar lo apaga. Tengo que ser el anfitrión del chat. {P}narrar y un texto "
           f"lo cuento con la voz del narrador.",
    "bloquear": f"{P}bloquear @alguien hace que no pueda usar el roleplay contigo. "
                f"{P}desbloquear @alguien lo quita.",
    "gracias": f"{P}gracias @alguien le da un punto de agradecimiento (también vale {P}rep). "
               "Hasta 3 al día, a personas distintas. Salen en su perfil y en "
               f"{P}top-gracias.",
    "borrados": f"{P}borrados muestra 5; {P}borrados 10, hasta 15. Solo la última hora (con "
                f"{P}botlog encendido, las horas que se guarda).",
}

_PIE_AYUDA = bloque(LINEA_VACIA, centrado(f"Más detalles: {P}ayuda y el comando"), CIERRE_MENU)


def tutorial(nombre: str, pasos: list[tuple[str, str, bool]], premio: str) -> str:
    """!empezar. pasos: (qué hacer, comando, si ya está hecho)."""
    hechos = sum(1 for _, _, hecho in pasos if hecho)
    return bloque(
        encabezado("Primeros pasos", f"{nombre}: {hechos} de {len(pasos)}"),
        *(f"{'✓' if hecho else '◆'} {texto}: {P}{comando}" for texto, comando, hecho in pasos),
        "",
        centrado(f"Se marcan solos al hacerlos. Al acabar: {premio} esmeraldas y un título"),
        centrado(f"Mira tu avance con {P}empezar"),
    )


TUTORIAL_PREMIO = ("[CB]୨ ¡Primeros pasos completados! ୧\n"
                   f"[C]Te llevas {{premio}} esmeraldas y el título «Aventurero de Bigotes» ({P}titulo). "
                   f"Ahora ya puedes con todo: mira el {P}ayuda.")
TUTORIAL_HECHO = f"Ya completaste los primeros pasos. ¡Ahora a por los {P}logros y todo lo que hay en {P}ayuda!"


def indice(claves: list[str], staff: bool) -> str:
    """!ayuda: el índice. Corto, para que quepa en la pantalla sin "…ver todo": solo el nombre
    de cada sección, tres por línea (se abren con !ayuda-juegos o !ayuda juegos). En cada
    comunidad, solo las secciones que hay allí (ayuda/secciones.py)."""
    grupos = [claves[i:i + 3] for i in range(0, len(claves), 3)]
    return bloque(
        encabezado(NOMBRE_BOT, "el gato guardián de la comunidad"),
        f"[CB]¿Nuevo/a? {P}empezar",
        seccion("Secciones"),
        *(f"[C]{VIÑETA} {' · '.join(grupo)}" for grupo in grupos),
        f"[CI]Ábrelas así: {P}ayuda-juegos",
        f"[CI]Un comando: {P}ayuda trivia",
        *([f"[CB]Staff: {P}ayuda-staff"] if staff else []),
        CIERRE_MENU,
    )


AYUDA = indice(list(SECCIONES_AYUDA), staff=False)
AYUDA_CON_STAFF = indice(list(SECCIONES_AYUDA), staff=True)


#cómo funciona cada sección, en una línea bajo su título
EXPLICACIONES = {
    "comunidad": "lo básico para moverte por aquí; a los top se sube participando",
    "juegos": "escribe el comando en el chat y jugáis todos a la vez",
    "roleplay": f"menciona a alguien y lo hago en escena; {P}bloquear te libra de quien moleste",
    "economia": "trabaja cada día para ganar esmeraldas y gástalas en la tienda",
    "casino": "apuestas tus esmeraldas: puedes ganar más o quedarte sin ellas",
    "tienda": "gasta tus esmeraldas en cosas para ti o comercia con otros",
    "coleccion": "explora para encontrar criaturas; las repetidas se liberan o se cambian",
    "bigotes": "soy el gato de todos: si nadie me cuida, me pongo triste",
    "jefes": "cuando sale un jefe en el chat, le pegáis entre todos hasta tumbarlo",
    "perfil": f"decora tu tarjeta de {P}perfil con lo que compres",
    "utilidades": "cosas prácticas para el día a día",
    "salas": "veis vídeos de YouTube juntos en la sala de proyección del chat",
    "voz": "escribe algo y te lo digo con mi voz",
    "eventos": "planes de la comunidad: votad, apuntaos y participad",
    "staff": f"solo líderes y curadores; el automod y el anti-raid se activan en {P}config",
}


def ayuda_seccion(titulo: str, filas: list[tuple[str, str]], explicacion: str = "") -> str:
    """!ayuda-juegos y compañía: los comandos de esa sección y, bajo el título, cómo funciona."""
    menu = seccion_menu(titulo, filas)
    if explicacion:
        titulo_linea, resto = menu.split("\n", 1)
        menu = f"{titulo_linea}\n[CI]{explicacion}\n{resto}"
    return bloque(menu, _PIE_AYUDA)


AYUDA_SECCIONES = {clave: ayuda_seccion(titulo, filas, EXPLICACIONES.get(clave, ""))
                   for clave, (titulo, _, filas) in SECCIONES_AYUDA.items()}
AYUDA_STAFF = ayuda_seccion(SECCION_STAFF[0], SECCION_STAFF[2], EXPLICACIONES["staff"])


def ayuda_comando(fila: tuple[str, str], detalle: str | None) -> str:
    """La ayuda de un solo comando: !ayuda trivia."""
    return bloque(
        fila_menu(*fila) if fila[1] else centrado(f"{VIÑETA} {fila[0]}"),
        *([LINEA_VACIA, centrado(detalle)] if detalle else []),
    )
