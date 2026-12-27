"""Página para preguntarle al Código del Trabajo.

Uso: uv run --group local uvicorn laboral.web.app:app --port 8011
Solo para esta computadora: falta el permiso para publicar el texto de la ley que usamos.
"""

import json
import logging
import re
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path
from threading import Lock

import anthropic
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from asistente.base import conectar
from laboral import criterios, limites, otras
from laboral.articulos import clave
from laboral.bajar import DATOS
from laboral.buscador import Hallazgo, buscar
from laboral.claude import cliente
from laboral.criterios import buscar_dictamenes
from laboral.partes import agrupar_incisos
from laboral.responder import MAX_SALIDA, armar_mensajes, con_remisiones, redactar
from laboral.vigencia import vigencia

ESTATICO = Path(__file__).parent / "estatico"
RAIZ = Path(__file__).parents[1]
# Con temas ajenos ("receta de pan") la mejor nota da menos de 0,01. Es bajo a propósito: decide el modelo, no este límite.
NOTA_MINIMA = 0.01
SIN_CLAVE = (TypeError, anthropic.CredentialsError)  # lo que lanza la librería si no hay sesión ni clave
registro = logging.getLogger("uvicorn.error")
turno = Lock()  # los modelos atienden de a una pregunta


@asynccontextmanager
async def preparar(_: FastAPI):
    limites.preparar()
    with conectar() as con:
        buscar(con, "¿Cuánto dura la jornada?")
        criterios.vectores(), otras.vectores()  # deja los modelos cargados antes de la primera pregunta
    yield


app = FastAPI(title="Asistente laboral", lifespan=preparar)
app.mount("/estatico", StaticFiles(directory=ESTATICO), name="estatico")


@cache
def articulos() -> dict[str, dict]:
    return {clave(a["articulo"]): a for a in json.loads((DATOS / "articulos.json").read_text())}


class Pregunta(BaseModel):
    texto: str = Field(min_length=3, max_length=300)


class Encontrado(BaseModel):
    clave: str = Field(max_length=20)
    parte: int = Field(ge=0)


class PedidoDeRespuesta(Pregunta):
    articulos: list[Encontrado] = Field(min_length=1, max_length=5)


@cache
def todos() -> dict[str, dict]:
    return articulos() | otras.otros_articulos()


def ficha(clave_articulo: str) -> dict:
    a = todos()[clave_articulo]
    return {"clave": clave_articulo, "articulo": a["articulo"], "ubicacion": a["ubicacion"].split(" > "), "vigencia": vigencia(a)}


def tarjeta(h: Hallazgo) -> dict:
    return {**ficha(h.articulo), "parte": h.parte, "nota": h.nota, "fragmento": agrupar_incisos(todos()[h.articulo])[h.parte]}


def vector_de(pregunta: str):
    from laboral.significado import crear_embeddings

    return crear_embeddings([pregunta])[0].astype("float32")


def contar(pedido: Request, tipo: str) -> str:
    try:
        return limites.contar(pedido.client.host, tipo)
    except limites.SinCupo:
        raise HTTPException(429, f"Llegaste al límite de {limites.tope(tipo)} {'búsquedas' if tipo == 'buscar' else 'respuestas'} por día. Mañana puedes seguir.") from None


@app.post("/api/preguntar")
def preguntar(p: Pregunta, pedido: Request) -> dict:
    pregunta = " ".join(p.texto.split())
    if len(pregunta) < 3:
        raise HTTPException(422, "La pregunta está vacía")
    contar(pedido, "buscar")
    with turno, conectar() as con:
        hallazgos, ajenos = buscar(con, pregunta), otras.buscar_otras(pregunta, vector_de(pregunta))
    return {"pregunta": pregunta, "hay_respuesta": bool(ajenos) or bool(hallazgos) and hallazgos[0].nota >= NOTA_MINIMA,
            "articulos": [tarjeta(h) for h in hallazgos], "otras_normas": [tarjeta(h) for h in ajenos]}


def redactar_con_tope(pregunta: str, leidos: list[dict]):
    """Aparta el costo máximo antes de pedir la respuesta y después lo cambia por el real."""
    with turno:
        vector = vector_de(pregunta)
        dictamenes, ajenos = buscar_dictamenes(pregunta, vector), otras.buscar_otras(pregunta, vector)
    leidos = otras.sumar(leidos, ajenos, articulos())
    maximo = limites.costo_maximo(armar_mensajes(pregunta, leidos, dictamenes), MAX_SALIDA)
    dia = limites.apartar(maximo)
    try:
        # Sin reintentos: cada uno se cobraría aparte.
        r = redactar(pregunta, leidos, dictamenes=dictamenes, cliente=cliente().with_options(timeout=60, max_retries=0))
    except (anthropic.APIStatusError, *SIN_CLAVE) as error:
        # Si la rechazaron (sin saldo, sin clave) no se cobra. Si falló a medias, quizás sí: lo apartado queda como gastado.
        if getattr(error, "status_code", 400) < 500:
            limites.ajustar(dia, maximo, limites.costo(0, 0))
        raise
    limites.ajustar(dia, maximo, limites.costo(r.tokens_entrada, r.tokens_salida))
    return dictamenes, r


@app.post("/api/redactar")
def redactar_respuesta(p: PedidoDeRespuesta, pedido: Request) -> dict:
    """Va aparte de la búsqueda para mostrar los artículos mientras el modelo escribe."""
    try:
        elegidos = [articulos()[e.clave] for e in p.articulos]
        fragmentos = [" ".join(agrupar_incisos(a)[e.parte]) for a, e in zip(elegidos, p.articulos)]
    except (KeyError, IndexError):
        raise HTTPException(404, "No existe ese artículo") from None
    persona = contar(pedido, "redactar")
    try:
        dictamenes, r = redactar_con_tope(p.texto, con_remisiones(elegidos, fragmentos, articulos()))
    except limites.SinPresupuesto:
        limites.devolver(persona, "redactar")
        registro.warning("se llegó al tope de gasto del día")
        raise HTTPException(429, "Por hoy se acabaron las respuestas escritas para todos. Vuelven mañana. La búsqueda sigue funcionando.") from None
    except (anthropic.AnthropicError, *SIN_CLAVE) as error:
        limites.devolver(persona, "redactar")
        registro.warning("Claude no disponible: %s", type(error).__name__)
        raise HTTPException(503, "Ahora no se pueden redactar respuestas") from None
    registro.info("respuesta: %.1f s, %d + %d tokens", r.segundos, r.tokens_entrada, r.tokens_salida)
    citados = dict.fromkeys(re.findall(r"\[\[(\w+)\]\]", r.texto or ""))
    # De los dictámenes se muestra el enlace al sitio oficial, no el texto.
    return {"respuesta": r.texto, "nombres": {c: todos()[c]["articulo"] for c in citados if c in todos()},
            "dictamenes": {f"d{d['id']}": {"numero": d["numero"], "anio": d["fecha"][:4], "enlace": d["enlace"]}
                           for d in dictamenes if f"d{d['id']}" in citados}}


@app.get("/api/articulos/{clave_articulo}")
def articulo(clave_articulo: str) -> dict:
    if clave_articulo not in todos():
        raise HTTPException(404, "No existe ese artículo")
    return {**ficha(clave_articulo), "partes": agrupar_incisos(todos()[clave_articulo])}


@app.get("/api/panel")
def panel() -> dict:
    """El examen final: preguntas que no se usaron para ajustar nada."""
    return {**json.loads((RAIZ / "resultados_examen.json").read_text()), "articulos": len(articulos())}


@app.get("/")
def inicio() -> FileResponse:
    return FileResponse(ESTATICO / "index.html")
