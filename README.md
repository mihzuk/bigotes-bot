<h1 align="center">
  <img src="docs/img/bigotes.svg" alt="" width="140">
  <br>
  Bigotes
</h1>

<p align="center">El bot de <a href="https://altamino.top/">AltAmino</a> para cualquier comunidad: juegos, economía, moderación, sala de proyección y temas.<br>Nació en <a href="https://altamino.top/c/MinecraftES">Minecraft ES</a> y es de código abierto: cualquier comunidad puede <a href="#monta-tu-propio-bigotes">montar el suyo</a>.</p>

<p align="center">
  <a href="https://altamino.top/c/MinecraftES"><img src="https://img.shields.io/badge/%C3%BAnete%20a%20la%20comunidad-Minecraft%20ES-5fa53b?style=flat-square" alt="Únete Minecraft ES"></a>
  <a href="https://github.com/mihzuk/bigotes-bot/actions/workflows/pruebas.yml"><img src="https://github.com/mihzuk/bigotes-bot/actions/workflows/pruebas.yml/badge.svg?branch=main" alt="Pruebas"></a>
  <a href="https://github.com/mihzuk/bigotes-bot/releases"><img src="https://img.shields.io/github/v/release/mihzuk/bigotes-bot?style=flat-square&label=versi%C3%B3n&color=5fa53b" alt="Versión"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+"></a>
  <a href="https://github.com/mihzuk/zarpa"><img src="https://img.shields.io/badge/hecho%20con-zarpa-8b5cf6?style=flat-square" alt="Hecho con zarpa"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-MIT-5fa53b?style=flat-square" alt="Licencia MIT"></a>
</p>

<p align="center">
  <a href="#conoce-a-bigotes">Bigotes</a> ·
  <a href="#tarjetas-de-ejemplo">Tarjetas</a> ·
  <a href="#monta-tu-propio-bigotes">Monta tu Bigotes</a> ·
  <a href="#comandos">Comandos</a> ·
  <a href="#contribuir">Contribuir</a> ·
  <a href="#créditos">Créditos</a> ·
  <a href="#licencia">Licencia</a>
</p>

---

- **Para cualquier comunidad**: con temas (Minecraft, Sonic o neutro) que cambian la moneda, los datos y el sabor de lo que dice; [crea el tuyo](#hacerlo-de-tu-comunidad) sin programar
- **Útil**: reglas, consejos y bienvenida automática a quien entra al chat
- **Sin spam**: cada usuario espera unos segundos entre comandos
- **Estable**: se reconecta solo si se cae la conexión
- **Fácil de ampliar**: añadir un comando es tocar dos archivos

## Conoce a Bigotes

<img src="docs/img/bigotes.svg" alt="Bigotes, el gato guardián" width="120" align="right">

Bigotes es el gato guardián de la comunidad. Da la bienvenida a quien llega, recuerda las reglas, reparte consejos y, como buen gato, mantiene a los monstruos bien lejos. Habla con el sabor de cada comunidad: en Minecraft espanta creepers y en Sonic, badniks.

En AltAmino lo encontrarás como **Bigotes Bot**. Salúdalo con `!ayuda`.

<br clear="right">

## Tarjetas de ejemplo

Estas muestras se generan con el mismo código que usa el bot. Los nombres, cifras y avatares
son ficticios; no son capturas de conversaciones reales.

<table>
  <tr>
    <th align="center">Perfil</th>
    <th align="center">Ranking</th>
    <th align="center">Compatibilidad</th>
  </tr>
  <tr>
    <td align="center"><a href="docs/img/tarjeta-perfil-demo.jpg"><img src="docs/img/tarjeta-perfil-demo.jpg" alt="Ejemplo de tarjeta de perfil de Alex, con nivel y estadísticas" width="260"></a></td>
    <td align="center"><a href="docs/img/tarjeta-ranking-demo.jpg"><img src="docs/img/tarjeta-ranking-demo.jpg" alt="Ejemplo de tarjeta del ranking de agradecimientos" width="260"></a></td>
    <td align="center"><a href="docs/img/tarjeta-ship-demo.jpg"><img src="docs/img/tarjeta-ship-demo.jpg" alt="Ejemplo de tarjeta de compatibilidad entre Alex y Steve" width="260"></a></td>
  </tr>
</table>

## Monta tu propio Bigotes

Bigotes es de código abierto: cualquier comunidad de AltAmino puede tener el suyo, gratis.

### Antes de empezar: que se note que es otro

El Bigotes oficial (la cuenta **Bigotes Bot**) es uno solo y está en varias comunidades. Si montas
el tuyo, es otro bot, aunque use el mismo código:

- **Ponle otro nombre y otra foto** a su cuenta de AltAmino (por ejemplo «Bigotes de Mi Comunidad»,
  o un nombre propio), para que nadie lo confunda con el oficial ni piense que lo cuida quien hizo
  Bigotes. Lo que haga tu bot es cosa tuya y de tu staff.
- **La licencia es [MIT](LICENSE):** puedes usarlo, cambiarlo y compartirlo gratis, para lo que
  quieras. La única condición es mantener el archivo `LICENSE` (con su aviso de copyright) en tu copia.
- **Los créditos se agradecen** (no son obligatorios): di que está basado en Bigotes y enlaza este
  repositorio, por ejemplo en la biografía de tu bot. Su blog (`!config blog-bigotes si`) ya
  incluye el enlace y los créditos.
- **Algunas piezas tienen su propia licencia:** las texturas de las tarjetas, los resúmenes de
  `!wiki` y las tipografías (mira [Créditos](#créditos)).

### Lo que necesitas

- [Python 3.11 o superior](https://www.python.org/downloads/) y [Git](https://git-scm.com/downloads)
- Una cuenta de AltAmino **solo para el bot** (no uses la tuya), unida a tu comunidad

### 1. Descargarlo e instalarlo

```bash
git clone https://github.com/mihzuk/bigotes-bot.git
cd bigotes-bot
python -m venv .venv
.venv\Scripts\activate          # en Linux o macOS: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Darle la cuenta

Copia `.env.example` como `.env` (`copy .env.example .env` en Windows, `cp` en Linux o macOS) y
pon el correo y la contraseña de la cuenta del bot en `BOT_EMAIL` y `BOT_PASSWORD`. El `.env` es
secreto: no se sube a ningún sitio.

### 3. Encenderlo

```bash
python main.py
```

- La primera vez escribe un **Device ID**: guárdalo en el `.env` como `BOT_DEVICE_ID`, para que
  AltAmino vea siempre el mismo dispositivo.
- Cuando alguien le escriba, sale en la consola `Trabajando en la comunidad 123`. Pon ese número
  en `BOT_COMUNIDAD_ID` si quieres que solo responda allí.

### 4. Prepararlo en la comunidad

- **Invítalo a los chats** desde la app, como a cualquier miembro: entra solo.
- **Hazlo curador** desde el menú de staff: acepta solo, y así puede borrar spam y poner títulos.
  Para cerrar chats en un raid, hazlo también coanfitrión de esos chats.
- Escribe `!config` en un chat: ahí se encienden y apagan sus funciones (moderación, likes,
  bienvenidas, IA...). `!ayuda-staff` tiene el resto de herramientas del staff.

### 5. Tenerlo encendido siempre

El bot solo responde mientras `python main.py` está en marcha. Para que esté despierto a todas
horas, súbelo a un hosting de Python (Bigotes vive en [Wispbyte](https://wispbyte.com), que tiene
plan gratis), a un VPS o a un ordenador que no se apague. En el servidor, el `.env` se crea a mano
igual que en el paso 2.

**Con Docker** (en un VPS o en casa) no hace falta instalar Python: basta con el `.env` del paso
2 y el [`docker-compose.yml`](docker-compose.yml) del repositorio, en la misma carpeta:

```bash
docker compose up -d        # lo enciende y lo vuelve a encender si se cae
docker compose logs -f      # su consola
```

Cada versión publica su imagen en `ghcr.io/mihzuk/bigotes-bot`. Para actualizar:
`docker compose pull && docker compose up -d`. La base de datos queda en la carpeta `datos/`.

### Hacerlo de tu comunidad

Bigotes es el mismo gato en todas partes, pero cada comunidad elige su **tema** con `!config tema`:

| Tema | Para qué comunidad | Moneda |
|---|---|---|
| `generico` | Cualquiera, sin un mundo concreto (el de las comunidades nuevas) | croquetas |
| `minecraft` | De Minecraft: también trae `!nether`, `!minar`, la colección de mobs y los jefes | esmeraldas |
| `sonic` | De Sonic | anillos |

El tema cambia la moneda, la trivia, los datos curiosos, los consejos, los dilemas, las palabras
del ahorcado, las frases del roleplay y de los juegos, las normas de siempre, el muro y cómo habla
la IA. Los comandos de un mundo concreto solo salen en las comunidades de ese tema.

**¿Tu comunidad es de otra cosa?** Crear un tema no necesita programar: copia
[`bot/datos/temas/_plantilla/`](bot/datos/temas/_plantilla/), ponle el nombre de tu tema y
rellena sus archivos. Su [README](bot/datos/temas/_plantilla/README.md) explica qué va en cada
uno. Luego, `!config tema <nombre>`. Si lo compartes con un pull request, lo tendrán todas las
comunidades.

### Actualizarlo

Las novedades de cada versión están en las [Releases](https://github.com/mihzuk/bigotes-bot/releases)
y en el [CHANGELOG](CHANGELOG.md). En GitHub, **Watch → Custom → Releases** te avisa de cada una.
Para actualizar:

```bash
git pull
pip install -r requirements.txt
```

Y vuelve a encender el bot. Tus datos (la base de datos en `datos/`) y tu `.env` no se tocan.

## Comandos

### Comunidad

| Comando | Qué hace |
|---|---|
| `!ayuda` | El menú: `!ayuda-comunidad`, `!ayuda-juegos`, `!ayuda-roleplay`, `!ayuda-economia`, `!ayuda-tienda` y `!ayuda-eventos`. `!ayuda trivia` explica un comando |
| `!reglas` | Reglas de la comunidad, con el enlace al blog de normas si el staff lo ha puesto. `!staff` muestra quién es el staff ahora mismo |
| `!logros` | Tus insignias: se consiguen solas escribiendo, acertando la trivia, recibiendo gracias, juntando esmeraldas o casándote. Bigotes las anuncia al momento |
| `!perfil` | Tu ficha como tarjeta: foto, nivel y reputación de AltAmino, mensajes y aciertos de trivia. Con `@alguien`, la suya. `!perfil texto` la da escrita |
| `!gracias` | `!gracias @alguien` le da un punto de agradecimiento (también vale `!rep`). Hasta 3 al día, a personas distintas. Salen en `!perfil` y en `!top-gracias` |
| `!cumple` | `!cumple 15/03` guarda tu cumpleaños (solo el día y el mes) y Bigotes te felicita ese día en el chat donde lo pusiste. `!cumples` muestra los de la semana |
| `!seguir` | Bigotes te sigue en AltAmino; `!dejar-de-seguir` lo deshace. Solo sigue a quien lo pide (seguir a todos los miembros viene apagado: `!config seguir si`) |
| `!top-rep` | Rankings de la comunidad: `!top-actividad`, `!top-dia`, `!top-check`, `!top-quiz`, `!top-mensajes` y `!top-gracias` |
| `!unete` | Lo más fácil: invita a Bigotes desde la app y entra solo: a un chat público, a un grupo privado o a un privado de dos. También vale `!unete` y el enlace de un chat público, escrito en un chat donde ya esté. Como mucho en 100 chats públicos; los privados (de dos o de grupo) no tienen límite. El staff decide quién puede invitarle con `!config invitaciones` (todos, staff o nadie) |

### Juegos

| Comando | Qué hace |
|---|---|
| `!trivia` | Una pregunta de Minecraft (más de 100): el primero que acierte se lleva el punto. Por temas: `!trivia mobs`, `bloques`, `mundo`, `redstone`, `crafteo` o `historia` |
| `!reto` | Juegos para dos: `!reto ajedrez @alguien` (también `damas`, `domino`, `ocholoco`, `duelo`, `3raya` y `conecta4`; en el dominó y el ocho loco cada uno recibe sus fichas o cartas por mensaje privado), con apuesta opcional de esmeraldas (`!reto ajedrez @alguien 50`). Se acepta con `!acepto` y se mueve escribiendo en el chat (`e2e4` en el ajedrez, `atacar` en el duelo). El ajedrez y las damas se ven como imagen. `!rendirse` abandona y `!juegos` los lista |
| `!ahorcado` | Palabras de Minecraft para todo el chat: cada letra suelta cuenta, `!resolver palabra` prueba la entera |
| `!encadenada` | Palabra encadenada: cada palabra empieza por la última letra de la anterior |
| `!queprefieres` | Un dilema de Minecraft para votar con `!votar 1` o `!votar 2` |
| `!rueda` | Casino de esmeraldas: `!rueda` gratis una vez al día, `!tragaperras 20`, `!rasca` y `!blackjack 50` contra Bigotes (se juega escribiendo pedir o plantarse) |
| `!ship` | `!ship @a @b` calcula siempre el mismo resultado para cada pareja y crea una tarjeta. También `!8ball pregunta` y `!ruleta` |
| `!top-trivia` | Ranking de quienes más aciertan en la trivia |
| `!dado` | Tira un dado del 1 al 6 |
| `!creeper` | Llama a un creeper (tranquilo, Bigotes te protege) |
| `!consejo` | Un consejo aleatorio de Minecraft |
| `!server` | `!server mc.ejemplo.com` dice si un servidor de Minecraft Java está encendido, cuántos juegan y su versión |
| `!wiki` | `!wiki ajolote` busca en la Minecraft Wiki en español y da el resumen con el enlace |
| `!nether` | `!nether 800 64 -240` dice dónde poner el portal en el Nether; `!superficie` hace el camino contrario |

### Roleplay

| Comando | Qué hace |
|---|---|
| `!abrazar` | Con mención: `!acariciar`, `!chocar`, `!golpear`, `!regalar`, `!saludar`, `!pastel`, `!flecha`, `!bola`, `!proteger`, `!empujar` y `!domesticar`. Sin mención: `!bailar`, `!llorar`, `!dormir`, `!comer`, `!saltar` y `!construir` |
| `!bloquear` | `!bloquear @alguien` evita recibir roleplay de esa persona; `!desbloquear` lo permite de nuevo |
| `!casarse` | `!casarse @alguien` pide matrimonio; tiene 5 minutos para `!aceptar` o `!rechazar`. La pareja sale en `!perfil` de los dos. `!divorcio` para separarse |

### Economía

| Comando | Qué hace |
|---|---|
| `!diario` | Recoge esmeraldas una vez al día; aumenta la recompensa si mantienes la racha |
| `!minar` | `!minar`, `!pescar` y `!talar` dan materiales; `!vender` los cambia por esmeraldas |
| `!inventario` | Consulta tus materiales; `!esmeraldas` muestra tu saldo y `!top-esmeraldas` a los más ricos |
| `!craftear` | `!recetas` muestra cómo crear palos y herramientas que mejoran lo que consigues. `!misiones` da tres misiones diarias con premio |

### Tienda y mercado

| Comando | Qué hace |
|---|---|
| `!tienda` | Compra títulos y mascotas, por ejemplo `!comprar lobo`; `!titulo` y `!mascota` muestran o cambian lo que tienes. Aparecen en `!perfil` |
| `!dar` | `!dar @alguien 50` regala esmeraldas o materiales |
| `!mercado` | Permite ofrecer artículos y comerciar con otros miembros |

### Eventos

| Comando | Qué hace |
|---|---|
| `!encuesta` | `!encuesta ¿Mejor bioma? / Jungla / Desierto`; se vota con `!votar 1`, se consulta con `!resultados` y se cierra con `!cerrar` o sola a los 10 minutos |
| `!participar` | Apúntate al sorteo del chat; `!sorteo` muestra el premio, participantes y tiempo restante |
| `!recordar` | `!recordar 30m regar el trigo` te menciona cuando toque; `!recordatorios` lista los tuyos y `!olvidar 1` quita uno |
| `!eventos` | Los próximos eventos de la comunidad. `!voy` te apunta y Bigotes te avisa un día antes, una hora antes y al empezar; `!novoy` te borra |
| `!desafio` | El reto semanal de construcción: cada lunes sale un tema, se entrega hasta el viernes con `!entregar` y el enlace al blog o la foto, y el fin de semana se vota con `!votarreto 2` (`!entregas` las muestra). Quien gane recibe 300 esmeraldas y el título exclusivo «Arquitecto de la semana»; el resto de participantes, 25 |
| `!dato` | Un dato curioso de Minecraft |
| `!resumen` | Lo mejor de la semana: los más activos, los nuevos, los cumpleaños que vienen y los más ricos. Se publica solo cada domingo por la tarde |

### Utilidades

| Comando | Qué hace |
|---|---|
| `!bigotes` | `!bigotes cómo hago un portal al Nether`: Bigotes contesta con IA y su personalidad (también si le mencionas). Recuerda la charla un rato; `!bigotes olvidar` la borra |
| `!version` | Muestra la versión instalada de Bigotes |
| `!afk` | `!afk comiendo` avisa a quien te mencione de que no estás; al volver, Bigotes te dice quién te buscó |
| `!cita` | Respondiendo a un mensaje lo guarda como cita; sin responder, saca una al azar (`!cita @alguien`, una suya) |
| `!sugerir` | Manda una idea al staff; Bigotes te avisa cuando la acepten o la rechacen |
| `!tags` | Respuestas que crea el staff: con `!tag crear ip-server mc.ejemplo.com`, cualquiera puede escribir `!ip-server` |

### Sala de proyección

Bigotes abre la sala de proyección del chat y pone vídeos de YouTube (música o lo que sea). Cada móvil reproduce el vídeo por su cuenta: Bigotes solo manda la lista, no descarga nada. Bigotes tiene que ser anfitrión o coanfitrión del chat. Si no suena nada en 3 minutos (o lleva 10 en pausa), la sala se cierra sola. Viene apagada; el staff la enciende con `!config salas si`.

| Comando | Qué hace |
|---|---|
| `!proyectar` | Abre la sala del chat (se entra desde el chat). `!proyectar canción` la abre y la pone; `!proyectar cerrar` la cierra (quien la abrió o el staff) |
| `!poner` | `!poner nostalgia minecraft` busca en YouTube y lo pone (también vale el enlace). Si ya suena algo, va a la cola y empieza solo al acabar el anterior |
| `!cola` | Lo que suena y lo que viene (los vídeos vistos se quitan solos) |
| `!quitar` | `!quitar 2` quita el número 2 de `!cola` (quien lo puso o el staff) |
| `!siguiente` | Pasa al siguiente vídeo de la cola |
| `!pausa` | Pausa el vídeo; `!reanudar` sigue donde se quedó |

### Voz de Bigotes

Bigotes dice en una nota de voz lo que se le escribe, con varias voces en español (de México, España, Colombia, Argentina y algunas divertidas). Viene apagada: el staff la enciende con `!config voz si`. Usa [edge-tts](https://github.com/rany2/edge-tts) (las voces de Microsoft Edge, gratis y sin clave) y no dice groserías, insultos, las palabras prohibidas de la comunidad ni enlaces, para que no sancionen a Bigotes.

| Comando | Qué hace |
|---|---|
| `!voz` | `!voz hola a todos` lo dice con la voz de Bigotes; `!voz ardilla hola` con otra. Hasta 200 letras, un minuto de espera por persona y 40 notas al día por comunidad |
| `!voces` | Las voces que hay |

### IA

La IA es opcional y viene apagada. Usa [Groq](https://console.groq.com), que tiene un plan gratuito: crea una clave, ponla en el `.env` del servidor como `BOT_IA_CLAVE` y enciéndela con `!config ia si`. Cada persona puede hacer 15 preguntas al día (`!config ia-limite`) y la comunidad 300 en total, para no pasar del plan gratuito. A Groq solo se manda la pregunta, el apodo de quien pregunta y los últimos mensajes de esa charla. Las respuestas las escribe una IA y pueden tener errores. La personalidad está en el `personalidad.txt` de cada tema (la de Minecraft, en [`bot/datos/temas/minecraft/personalidad.txt`](bot/datos/temas/minecraft/personalidad.txt)).

### Herramientas de staff

Líderes y curadores tienen `!ayuda-staff` y pueden usar:

| Comando | Qué hace |
|---|---|
| `!estado` | Muestra cómo está funcionando el bot y qué versión y commit corren (también sale en la consola al arrancar) |
| `!borrados` | Muestra los mensajes borrados de la última hora en ese chat |
| `!sorteo 30m premio` | Abre un sorteo; `!sortear` lo termina antes |
| `!novedades aquí` | Avisa en ese chat cuando sale una versión o snapshot de Minecraft |
| `!novedades-bigotes aquí` | Elige el chat para avisar de versiones nuevas de Bigotes; se activa con `!config novedades-bigotes si` |
| `!salir` | Hace que Bigotes salga del chat; también puede pedírselo su anfitrión |
| `!chats` | La lista numerada de chats de Bigotes (públicos y grupos privados). `!chats salir 3` le saca de ese chat, despidiéndose antes (o de varios: `!chats salir 3 5`). `!chats salir privados` le saca de todos los privados, de dos y de grupo, menos los de quien esté jugando al dominó o al ocho loco. `!chats limpiar 30` le saca de los públicos sin mensajes desde hace 30 días o más (nunca del chat donde se escribe ni de los que tienen algo puesto con «aquí») |
| `!mantenimiento motivo` | Avisa en sus chats, guarda un aviso en su biografía y apaga el bot. Al volver, restaura la biografía y avisa que regresó |
| `!config` | Los ajustes de Bigotes en esa comunidad, sin tocar el servidor. `!config` enseña los apartados y `!config comunidad`, `bienvenidas`, `bigotes`, `automatico`, `moderacion` o `ia` los de uno, con ✅/❌ y lo que hace cada uno. `!config tema` explica uno, `!config despedida si` lo cambia y `!config despedida quitar` lo deja como estaba. `!config buscar muro` encuentra ajustes por palabra, `!config restaurar bienvenidas` deja un apartado como venía (el tema no se toca) y `!config historial` dice quién cambió qué y cuándo. `!config tag-presentacion https://...` añade el enlace al blog de Bigotes cuando está activado; `!config tag-presentacion quitar` lo quita. Entre los ajustes están el tema, el **prefijo** de los comandos (si otro bot ya usa `!`, `!config prefijo .`), las bienvenidas, la despedida, los avisos de nivel y de logros, las tarjetas, el largo de los mensajes, la zona horaria, el enlace a las normas, la moderación y la IA |
| `!presentacion` | Solo el staff: `!presentacion preparar` lee el blog del tag configurado con `!config tag-presentacion` (o el de `!presentacion preparar código`, con lo último del enlace, como `NqKtYLXx`) y crea una vista previa donde Bigotes contesta sus preguntas, con una imagen de cómo quedará; `!presentacion ver` la muestra, `!presentacion publicar` crea un blog nuevo en el feed (no responde al original) y `!presentacion cancelar` la descarta. El blog lleva, en el orden de Amino, la foto de perfil de Bigotes y dos imágenes blancas (así en el feed solo se ve la foto), y la estética de sus mensajes. Bigotes se presenta una sola vez por comunidad y prepara como mucho 3 vistas previas al día, para no gastar la IA. Requiere `!config ia si`; Bigotes no copia respuestas ni imágenes y espera aprobación antes de publicar |
| `!regla` | `!regla añadir texto`, `!regla editar 2 texto`, `!regla mover 3 1`, `!regla quitar 2` o `!regla restaurar`: las normas que salen en `!reglas` y en la bienvenida |
| `!bienvenida` | El texto de bienvenida del chat (`!bienvenida chat …`) y del muro (`!bienvenida muro …`), con `{usuario}`, `{normas}` y `{staff}` (o `{lideres}` y `{curadores}` por separado: un nombre por línea) y varias líneas. `!bienvenida probar` la enseña y `!bienvenida restaurar` vuelve a la de siempre. `!despedida texto …` hace lo mismo con la despedida |
| `!comandos` | Qué secciones están encendidas. `!comandos apagar casino` apaga una sección entera y `!comandos apagar ruleta`, un comando suelto: no sale en `!ayuda` ni se puede usar en esa comunidad, y lo automático (jefes, reto, dato del día, resumen) deja de salir. `!comandos encender casino` lo vuelve a encender. Los del staff no se apagan |
| `!chat` | Como `!comandos`, pero solo para el chat donde lo escribes: `!chat apagar casino`, `!chat solo juegos casino` (un chat de juegos) o `!chat todo` (como el resto de la comunidad). `!chat` dice cómo está |
| `!evento 5/12 18:00 título` | Crea un evento en ese chat (con la hora de la comunidad); `!evento borrar 3` lo cancela y avisa a los apuntados |
| `!sugerencias aquí` | Las sugerencias nuevas llegan a ese chat; `!sugerencia aceptar 3` o `rechazar 3` (con una nota) responde a quien la hizo |
| `!resumen aquí` | Publica el resumen de la semana en ese chat cada domingo por la tarde |
| `!desafio aquí` | Hace el reto semanal de construcción en ese chat (empieza en ese momento y luego cada lunes a las 10:00); `!desafio tema texto` cambia el tema de la semana y `!desafio no` lo quita |
| `!dato aquí` | Publica un dato curioso de Minecraft en ese chat cada día a mediodía |

### Moderación

Es **automática**: Bigotes vigila a todas horas y avisa al staff. Lo manual (reportar, avisar, sancionar, banear) se hace desde el menú de moderación de AltAmino. Viene **apagada**: cada comunidad enciende lo que quiera con `!config`. Detecta y avisa; si Bigotes es curador y se enciende, también borra el spam y cierra los chats en un raid.

| Comando | Qué hace |
|---|---|
| `!modlog aquí` | (staff) Los avisos del automod, anti-raid y clasificación de imágenes llegan a ese chat. `!modlog no` lo quita |
| `!historial @alguien` | (staff) Los avisos de texto e imágenes y las acciones automáticas que Bigotes tiene apuntados |
| `!filtro` | (staff) `!filtro añadir palabra` o `!filtro quitar palabra`: las palabras prohibidas. Las detecta aunque las escriban con tildes, números (`h0l4`) o letras repetidas |
| `!enlaces` | (staff) `!enlaces permitir youtube.com`: los sitios a los que se puede enlazar. AltAmino, Amino y los de Minecraft se permiten siempre |

Si el staff invita a Bigotes a ser **curador o líder**, acepta solo la invitación en unos minutos. Nunca acepta ser agente ni dueño de la comunidad (`!config aceptar-ascensos no` lo apaga).

El **automod** se enciende con `!config automod si` y cada filtro va por separado: `automod-palabras`, `automod-enlaces`, `automod-flood` (muchos mensajes seguidos o el mismo repetido), `automod-menciones` y `automod-mayusculas`. Con `automod-recordar`, además le recuerda la norma a quien escribió. Nunca mira al staff, y de lo mismo avisa como mucho una vez cada 5 minutos por persona. Si Bigotes es **curador o líder**, puede actuar solo: `automod-borrar` borra al momento los mensajes con palabras prohibidas, enlaces no permitidos, menciones masivas o flood (las mayúsculas solo avisan), y `automod-expulsar` saca del chat a las cuentas nuevas (menos de 3 días en la comunidad) que hacen flood o mandan enlaces no permitidos, que suelen ser bots de spam. El **anti-raid** (`!config anti-raid si`) avisa si entra mucha gente nueva en 10 minutos (`anti-raid-limite`, 8 por defecto). Con `anti-raid-silencio`, además pone en solo lectura los chats públicos más activos donde Bigotes es anfitrión o coanfitrión (AltAmino no deja hacerlo solo por ser curador) durante `anti-raid-minutos` (10 por defecto) y los abre solo al terminar, aunque el bot se reinicie.

Para imágenes, `anti-raid-imagenes` detecta ráfagas de varias cuentas; por sí sola no determina si son dañinas. Por defecto, avisa al contar 6 imágenes de 2 cuentas en 30 segundos (los tres valores se pueden cambiar). `anti-raid-imagenes-clasificar` activa un clasificador local de NSFW/NSFL, [OwenElliott image-safety-classifier-l](https://huggingface.co/OwenElliott/image-safety-classifier-l), ejecutado con ONNX Runtime: analiza la imagen temporalmente en memoria, sin guardarla ni enviarla a un servicio de IA, y avisa en `!modlog`. La opción está disponible para cada comunidad y viene apagada hasta que su staff la active con `!config anti-raid-imagenes-clasificar si`. El modelo de 106 MiB se descarga una sola vez al primer uso y se guarda en `datos/modelos/`. El análisis corre en un proceso aparte que arranca con la primera imagen y se cierra tras 10 minutos sin imágenes: mientras está activo ocupa unos 170–230 MB más, y al cerrarse esa memoria vuelve al sistema. `anti-raid-imagenes-accion` empieza en `avisar`; sus opciones de borrar, advertir, strike, expulsar y banear son optativas y usan umbrales de confianza altos. El ban exige dos imágenes distintas del mismo autor, ambas con al menos 99,9 % de confianza, dentro de 15 minutos. Esa ventana confirma el ban por autor; no retrasa el borrado de una imagen clasificada ni la alarma de ráfaga. El filtro no es fiable al 100%: puede omitir imágenes o marcar imágenes seguras. Empieza en avisar y revisa el modlog antes de sancionar. Las opciones de borrar imágenes de una ráfaga o pausar su chat también vienen apagadas; el menú `!config moderacion` explica sus límites y permisos.

### Evaluar el clasificador de imágenes con un dataset etiquetado

Antes de activar sanciones automáticas, prepara un conjunto de evaluación independiente (holdout) en carpetas `SFW`, `NSFW` y, si está disponible, `NSFL`. Se aceptan alias comunes como `safe`, `porn`, `sexy`, `hentai`, `gore` y `violence`. Conserva la licencia y procedencia del conjunto junto a los datos; que un dataset sea público no concede automáticamente derechos sobre las imágenes. No uses conjuntos cuyo origen o licencia de imágenes no puedas verificar.

Con dependencias del proyecto instaladas, ejecuta:

```powershell
python tools/evaluar_filtro_imagenes.py RUTA\al\holdout --json informe.json
```

El evaluador usa la revisión exacta del modelo y el mismo preprocesamiento del bot, omite archivos mayores al límite de producción (3 MiB) y genera matriz de confusión, precision, recall y F1 para cada clase en varios umbrales. No copia ni conserva imágenes ni cambia la configuración del bot. Compara el resultado en un conjunto de prueba separado del usado para entrenar o ajustar; no uses solo imágenes NSFW, porque sin ejemplos SFW no se puede estimar cuántas imágenes seguras recibirían una sanción. El informe ayuda a decidir, pero no certifica por sí solo que una acción punitiva sea segura.

Los reinicios normales no avisan. Lo que guarda `!botlog` se borra solo pasadas sus horas (24 como máximo) y nunca entra en las copias de seguridad. Cada día se hace una copia compactada de la base de datos en `datos/copias/` y se guardan las 7 últimas, sin pasar entre todas de 300 MB (si no caben, se borran las más viejas). Antes de la copia se borra lo que ya no sirve: lo «ya visto» más antiguo y los contadores por día de hace más de un mes. Si la carpeta `datos/` pasa de 800 MB, la consola lo avisa.

Cuando alguien entra en un chat, Bigotes le da la bienvenida con las normas más importantes, el staff y por dónde empezar; y a quien se une a la comunidad le deja esa bienvenida en el muro de su perfil (lo revisa cada 5 minutos). Se desactiva con `!config bienvenida-muro no`. Bigotes también contesta a los comentarios de su propio muro (`!config responder-muro no` lo apaga). Con `!config likes-blogs si`, además da «me gusta» a los blogs nuevos de la comunidad (como mucho 5 cada pocos minutos, y nunca a lo que ya había al encenderlo). Con `!config blog-bigotes si`, publica en la comunidad un blog con todo lo que sabe hacer, las novedades de la última versión y los enlaces a las normas y a este repositorio; cuando sale una versión o un comando nuevo, edita ese mismo blog en vez de publicar otro. Con `!config despedida si`, Bigotes también se despide en el chat cuando alguien se va.

Para `!server`, `!wiki` y los avisos de versiones, Bigotes pregunta a tres servicios públicos: [mcsrvstat.us](https://mcsrvstat.us) (solo se le manda la dirección del servidor), la [Minecraft Wiki en español](https://es.minecraft.wiki) (solo lo que se busca) y la lista oficial de versiones de Minecraft. No se les manda nada de la comunidad ni de quien escribe.

## Contribuir

Las ideas y los fallos van en [issues](https://github.com/mihzuk/bigotes-bot/issues/new/choose), y lo que viene está en el [tablero](https://github.com/users/mihzuk/projects/8). Para mandar cambios, lee [CONTRIBUTING.md](CONTRIBUTING.md).

## Créditos

- Resúmenes de `!wiki`: [Minecraft Wiki en español](https://es.minecraft.wiki), bajo
  [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/). Cada respuesta enlaza al artículo.
- Texturas de las tarjetas: [Minetest Game](https://github.com/minetest/minetest_game), bajo
  [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Autores de cada textura en
  [`bot/dibujo/recursos/texturas/CREDITOS.md`](bot/dibujo/recursos/texturas/CREDITOS.md).
- Tipografías: [Nunito](https://github.com/googlefonts/nunito) y
  [Pixelify Sans](https://github.com/eifetx/Pixelify-Sans), bajo la licencia SIL Open Font
  License 1.1.

## Licencia

[MIT](LICENSE). Bot hecho por la comunidad: no es un proyecto oficial de AltAmino ni está afiliado a Mojang o Microsoft.
