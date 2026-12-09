#Bigotes en un contenedor: para montarlo en un VPS o en casa con un solo comando
#(docker compose up -d). Lee la cuenta del .env y guarda la base de datos en /app/datos.
#ONNX Runtime aún no publica wheels oficiales para Python 3.15
FROM python:3.14-slim

WORKDIR /app

#primero solo las dependencias: si no cambian, Docker reutiliza esta capa y construye en segundos
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py pyproject.toml CHANGELOG.md ./
COPY bot ./bot

#sin permisos de administrador dentro del contenedor
RUN useradd --create-home bigotes && mkdir -p datos && chown bigotes:bigotes datos
USER bigotes

#la base de datos y sus copias, fuera del contenedor para no perderlas al actualizar
VOLUME ["/app/datos"]

#que los mensajes de la consola salgan al momento en docker logs
ENV PYTHONUNBUFFERED=1
#glibc reserva una zona de memoria por hilo y luego no la devuelve: con dos basta y gasta menos
ENV MALLOC_ARENA_MAX=2
CMD ["python", "main.py"]
