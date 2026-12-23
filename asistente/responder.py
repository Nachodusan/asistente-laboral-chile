"""Contesta una pregunta leyendo los manuales que encontró la búsqueda.

Uso: uv run python -m asistente.responder "¿Cada cuánto se limpian los baños?"
"""
import difflib
import os
import re
import sys
import time
from dataclasses import dataclass

from asistente.base import conectar, manuales_del_tema
from asistente.buscar import buscar
from asistente.embeddings import cliente_deepinfra
from asistente.fichas import formato_en

MODELO = os.environ.get("MODELO_RESPUESTA", "openai/gpt-oss-120b")
NO_ESTA = "No está en los documentos."

PROMPT = f"""Sos el asistente de los manuales de Ruta Sur, una cadena de tiendas en estaciones de servicio.
Respondé la pregunta usando solo los manuales que te paso.

- Contestá en una o dos frases, con el dato exacto y su unidad.
- Las reglas cambian según el formato de tienda (Carretera, Urbana, Express, Aeropuerto). Usá el manual del formato que nombra la pregunta.
- Si la pregunta no nombra un formato, da la respuesta de cada uno de los cuatro formatos, en una lista.
- Al final citá los manuales que usaste, así: [archivo.md]
- Si la respuesta no está en los manuales, contestá solamente: {NO_ESTA}"""


@dataclass
class Respuesta:
    texto: str
    manuales: list[str]
    segundos: float
    tokens_entrada: int
    tokens_salida: int


def elegir_manuales(con, pregunta, embedding=None):
    """Si la pregunta no dice el formato, suma el manual del mismo tema para los cuatro formatos."""
    encontrados = buscar(con, pregunta, embedding=embedding)
    if formato_en(pregunta) is None:
        return manuales_del_tema(con, next(iter(encontrados))) | encontrados
    return encontrados


def armar_mensajes(pregunta, manuales, prompt=PROMPT):
    documentos = "\n\n".join(f'<manual archivo="{a}">\n{t.strip()}\n</manual>' for a, t in manuales.items())
    return [{"role": "system", "content": prompt},
            {"role": "user", "content": f"{documentos}\n\nPregunta: {pregunta}"}]


def corregir_citas(texto, manuales):
    """El modelo a veces escribe mal el nombre de un manual: lo cambia por el más parecido de los que leyó."""
    def arreglar(cita):
        parecido = difflib.get_close_matches(cita.group(1), manuales, n=1, cutoff=0.85)
        return f"[{parecido[0]}]" if parecido else ""
    return re.sub(r"\[\s*([\w.-]+\.md)\s*\]", arreglar, texto).strip()


def responder(pregunta, manuales, modelo=MODELO, prompt=PROMPT):
    inicio = time.perf_counter()
    r = cliente_deepinfra().chat.completions.create(
        model=modelo, messages=armar_mensajes(pregunta, manuales, prompt), temperature=0, max_tokens=1500,
        reasoning_effort="low" if "gpt-oss" in modelo else "none")
    texto = (r.choices[0].message.content or "").replace("\u202f", " ")
    return Respuesta(corregir_citas(texto, list(manuales)), list(manuales), time.perf_counter() - inicio,
                     r.usage.prompt_tokens, r.usage.completion_tokens)


if __name__ == "__main__":
    pregunta = " ".join(sys.argv[1:]) or sys.exit(__doc__)
    with conectar() as con:
        print(responder(pregunta, elegir_manuales(con, pregunta)).texto)
