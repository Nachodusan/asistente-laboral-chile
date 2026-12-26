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

import openai
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from asistente.base import conectar
from laboral.articulos import clave
from laboral.bajar import DATOS
from laboral.buscador import buscar
from laboral.criterios import buscar_dictamenes, vectores
from laboral.partes import agrupar_incisos
from laboral.responder import con_remisiones, redactar
from laboral.vigencia import vigencia

ESTATICO = Path(__file__).parent / "estatico"
RAIZ = Path(__file__).parents[1]
# Con temas ajenos ("receta de pan") la mejor nota da menos de 0,01. Es bajo a propósito: decide el modelo, no este límite.
NOTA_MINIMA = 0.01
registro = logging.getLogger("uvicorn.error")
turno = Lock()  # los modelos atienden de a una pregunta


@asynccontextmanager
async def preparar(_: FastAPI):
    with conectar() as con:
        buscar(con, "¿Cuánto dura la jornada?")
        vectores()  # deja los modelos cargados antes de la primera pregunta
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


def ficha(clave_articulo: str) -> dict:
    a = articulos()[clave_articulo]
    return {"clave": clave_articulo, "articulo": a["articulo"], "ubicacion": a["ubicacion"].split(" > "), "vigencia": vigencia(a)}


@app.post("/api/preguntar")
def preguntar(p: Pregunta) -> dict:
    pregunta = " ".join(p.texto.split())
    if len(pregunta) < 3:
        raise HTTPException(422, "La pregunta está vacía")
    with turno, conectar() as con:
        hallazgos = buscar(con, pregunta)
    return {"pregunta": pregunta, "hay_respuesta": bool(hallazgos) and hallazgos[0].nota >= NOTA_MINIMA,
            "articulos": [{**ficha(h.articulo), "parte": h.parte,
                           "fragmento": agrupar_incisos(articulos()[h.articulo])[h.parte]} for h in hallazgos]}


@app.post("/api/redactar")
def redactar_respuesta(p: PedidoDeRespuesta) -> dict:
    """Va aparte de la búsqueda para mostrar los artículos mientras el modelo escribe."""
    try:
        elegidos = [articulos()[e.clave] for e in p.articulos]
        fragmentos = [" ".join(agrupar_incisos(a)[e.parte]) for a, e in zip(elegidos, p.articulos)]
    except (KeyError, IndexError):
        raise HTTPException(404, "No existe ese artículo") from None
    from laboral.significado import crear_embeddings

    with turno:
        criterios = buscar_dictamenes(p.texto, crear_embeddings([p.texto])[0].astype("float32"))
    try:
        r = redactar(p.texto, con_remisiones(elegidos, fragmentos, articulos()), dictamenes=criterios)
    except (openai.OpenAIError, RuntimeError) as error:
        registro.warning("DeepInfra no disponible: %s", type(error).__name__)
        raise HTTPException(503, "Ahora no se pueden redactar respuestas") from None
    registro.info("respuesta: %.1f s, %d + %d tokens", r.segundos, r.tokens_entrada, r.tokens_salida)
    citados = dict.fromkeys(re.findall(r"\[\[(\w+)\]\]", r.texto or ""))
    # De los dictámenes se muestra el enlace al sitio oficial, no el texto.
    return {"respuesta": r.texto, "nombres": {c: articulos()[c]["articulo"] for c in citados if c in articulos()},
            "dictamenes": {f"d{d['id']}": {"numero": d["numero"], "anio": d["fecha"][:4], "enlace": d["enlace"]}
                           for d in criterios if f"d{d['id']}" in citados}}


@app.get("/api/articulos/{clave_articulo}")
def articulo(clave_articulo: str) -> dict:
    if clave_articulo not in articulos():
        raise HTTPException(404, "No existe ese artículo")
    return {**ficha(clave_articulo), "partes": agrupar_incisos(articulos()[clave_articulo])}


@app.get("/api/panel")
def panel() -> dict:
    separacion = json.loads((RAIZ / "separacion.json").read_text())
    return {**json.loads((RAIZ / "resultados.json").read_text()),
            "examen": len(separacion["examen"]), "articulos": len(articulos())}


@app.get("/")
def inicio() -> FileResponse:
    return FileResponse(ESTATICO / "index.html")
