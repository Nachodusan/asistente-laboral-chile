"""Página para preguntarle al Código del Trabajo.

Uso: uv run --group local uvicorn laboral.web.app:app --port 8011
Solo para esta computadora: falta el permiso para publicar el texto de la ley que usamos.
"""

import json
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from asistente.base import conectar
from laboral.articulos import clave
from laboral.bajar import DATOS
from laboral.buscador import buscar
from laboral.partes import agrupar_incisos

ESTATICO = Path(__file__).parent / "estatico"
RAIZ = Path(__file__).parents[1]
# Con temas ajenos ("receta de pan") la mejor nota dio menos de 0,01; con preguntas laborales, casi siempre más de 0,1.
NOTA_MINIMA = 0.05
turno = Lock()  # los modelos atienden de a una pregunta


@asynccontextmanager
async def preparar(_: FastAPI):
    with conectar() as con:
        buscar(con, "¿Cuánto dura la jornada?")  # deja los modelos cargados antes de la primera pregunta
    yield


app = FastAPI(title="Asistente laboral", lifespan=preparar)
app.mount("/estatico", StaticFiles(directory=ESTATICO), name="estatico")


@cache
def articulos() -> dict[str, dict]:
    return {clave(a["articulo"]): a for a in json.loads((DATOS / "articulos.json").read_text())}


class Pregunta(BaseModel):
    texto: str = Field(min_length=3, max_length=300)


def ficha(clave_articulo: str) -> dict:
    a = articulos()[clave_articulo]
    return {"clave": clave_articulo, "articulo": a["articulo"], "ubicacion": a["ubicacion"].split(" > ")}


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
