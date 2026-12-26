# La página de ley laboral. Los modelos y los textos se conectan al arrancar: no van en la imagen.
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.23 /uv /bin/uv

WORKDIR /app
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 \
    HF_HOME=/modelos HF_HUB_OFFLINE=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --group local --no-cache
COPY asistente asistente
COPY laboral laboral

RUN useradd --no-create-home asistente
USER asistente
EXPOSE 8000
HEALTHCHECK --start-period=120s --interval=30s --timeout=5s \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/panel', timeout=4)"]
# Sin registro de visitas: guardaría la dirección de internet de cada persona.
CMD ["uvicorn", "laboral.web.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
