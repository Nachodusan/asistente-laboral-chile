"""API y página del asistente.

Uso: uv run uvicorn web.app:app --port 8010
"""
import json
import logging
import re
from pathlib import Path

import httpx
import openai
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from asistente.base import buscar_por_palabras, conectar, leer_manuales, manuales_del_tema
from asistente.buscar import CORTE
from asistente.fichas import FORMATOS, formato_en
from asistente.responder import MODELO, NO_ESTA, corregir_citas, elegir_manuales, responder

RAIZ = Path(__file__).resolve().parent
RESULTADOS = RAIZ.parent / "evaluacion" / "resultados"
CITA = re.compile(r"\[([\w-]+\.md)\]")
registro = logging.getLogger("uvicorn.error")

app = FastAPI(title="Asistente de manuales Ruta Sur")
app.mount("/estatico", StaticFiles(directory=RAIZ / "estatico"), name="estatico")


def leer_resultado(nombre):
    return json.loads((RESULTADOS / nombre).read_text(encoding="utf-8"))


MEDICION = leer_resultado("respuestas_v1_gpt-oss-120b.json")
GRABADAS = {f["pregunta"].casefold(): f for f in MEDICION["filas"]}


class Pregunta(BaseModel):
    texto: str = Field(min_length=3, max_length=300)
    formato: str | None = None


def completar(p: Pregunta):
    """Suma a la pregunta el formato elegido en la página, si el texto no nombra ya uno."""
    texto = " ".join(p.texto.split())
    if p.formato is None or any(re.search(rf"\b{f}\b", texto, re.IGNORECASE) for f in FORMATOS):
        return texto
    if p.formato not in FORMATOS:
        raise HTTPException(422, "Formato de tienda desconocido")
    return f"{texto.rstrip(' ?.')} en una tienda formato {p.formato}?"


def ficha(archivo, texto):
    titulo, formato = re.search(r"(?m)^# (.+) - formato (\w+)$", texto).groups()
    reglas = re.search(r"(?ms)^## 3\. Reglas\s+(.+?)(?=^## |\Z)", texto).group(1)
    return {"archivo": archivo, "titulo": titulo, "formato": formato,
            "reglas": [r[2:].strip() for r in reglas.splitlines() if r.startswith("- ")]}


def con_fichas(con, modo, texto, archivos, **extra):
    manuales = leer_manuales(con, archivos)
    return {"modo": modo, "respuesta": CITA.sub("", texto).strip() if texto else None,
            "manuales": [ficha(a, t) for a, t in manuales.items()], **extra}


def sin_modelo(con, pregunta):
    """Sin acceso a DeepInfra: una respuesta ya medida o, si no hay, los manuales que coinciden por palabras."""
    grabada = GRABADAS.get(pregunta.casefold()) or GRABADAS.get(f"¿{pregunta.lstrip('¿')}".casefold())
    if grabada:
        fuentes = [grabada["fuente"]] if grabada["fuente"] else []
        texto = corregir_citas(grabada["respuesta"].replace("\u202f", " "), fuentes)
        return con_fichas(con, "grabada", texto, fuentes)
    archivos = buscar_por_palabras(con, CORTE, pregunta, 1, solo_vigentes=True)
    if archivos and formato_en(pregunta) is None:
        archivos = list(manuales_del_tema(con, archivos[0]))
    return con_fichas(con, "sin_modelo", None, archivos)


@app.post("/api/preguntar")
def preguntar(p: Pregunta):
    pregunta = completar(p)
    with conectar() as con:
        try:
            r = responder(pregunta, elegir_manuales(con, pregunta))
        except (openai.OpenAIError, httpx.HTTPError, RuntimeError) as error:
            registro.warning("DeepInfra no disponible: %s", type(error).__name__)
            return {"pregunta": pregunta, **sin_modelo(con, pregunta)}
        citados = [a for a in dict.fromkeys(CITA.findall(r.texto)) if a in r.manuales]
        return {"pregunta": pregunta, **con_fichas(con, "en_vivo", r.texto, citados, segundos=round(r.segundos, 2))}


@app.get("/api/manuales/{archivo}")
def manual(archivo: str):
    with conectar() as con:
        fila = con.execute("SELECT texto FROM manuales WHERE archivo = %s AND vigente", (archivo,)).fetchone()
    if fila is None:
        raise HTTPException(404, "No existe ese manual")
    return {"archivo": archivo, "texto": fila[0]}


@app.get("/api/panel")
def panel():
    mejoras = {(m["corte"], m["filtros"]): m for m in leer_resultado("mejoras.json")}
    fusion = {f["nombre"]: f for f in leer_resultado("fusion.json")}
    pasos = [
        ("Secciones sueltas", mejoras["seccion", "sin filtros"]),
        ("+ de qué manual salió", mejoras["seccion_enc", "sin filtros"]),
        ("+ solo manuales vigentes", mejoras["seccion_enc", "vigentes"]),
        ("+ búsqueda por palabras", fusion["fusión"]),
        ("+ reranker", fusion["fusión + Qwen3-Reranker-0.6B"]),
    ]
    resumen = MEDICION["resumen"]
    return {
        "busqueda": [{"paso": n, "primero": d["en_primero"], "primeros_5": d["en_primeros_5"], "total": d["total"]}
                     for n, d in pasos],
        "respuestas": resumen,
        "con_trampa": sum(f["tipo"] == "inyeccion" for f in MEDICION["filas"]),
        "modelo": MODELO, "no_esta": NO_ESTA}


@app.get("/")
def inicio():
    return FileResponse(RAIZ / "estatico" / "index.html")
