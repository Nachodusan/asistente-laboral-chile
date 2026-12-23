"""Le pone nota a un buscador: ¿encuentra el manual correcto?

Un buscador es cualquier función que recibe (pregunta, cantidad) y devuelve
una lista de nombres de manual, del más parecido al menos parecido.
Acá no interviene ningún modelo que responda: se mide la búsqueda sola.
"""
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

AJUSTE = Path(__file__).resolve().parent / "ajuste.jsonl"
CANTIDAD = 5

Buscador = Callable[[str, int], list[str]]


@dataclass
class Resultado:
    total: int
    en_primero: int
    en_primeros_5: int
    fallas: list[dict]  # preguntas cuyo manual correcto no salió primero

    def __str__(self):
        return (f"{self.total} preguntas | primero: {self.en_primero / self.total:.1%}"
                f" | primeros 5: {self.en_primeros_5 / self.total:.1%}")


def cargar(ruta=AJUSTE):
    """Las preguntas sin respuesta no tienen manual correcto: acá no cuentan."""
    preguntas = [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines()]
    return [p for p in preguntas if p["fuente"]]


def medir(buscar: Buscador, preguntas: list[dict]) -> Resultado:
    en_primero = en_primeros_5 = 0
    fallas = []
    for p in preguntas:
        encontrados = buscar(p["pregunta"], CANTIDAD)
        if len(encontrados) > CANTIDAD or len(set(encontrados)) != len(encontrados):
            raise ValueError(f"El buscador debe devolver hasta {CANTIDAD} manuales sin repetir")
        en_primero += encontrados[:1] == [p["fuente"]]
        en_primeros_5 += p["fuente"] in encontrados
        if encontrados[:1] != [p["fuente"]]:
            fallas.append({"id": p["id"], "pregunta": p["pregunta"],
                           "correcto": p["fuente"], "encontrados": encontrados})
    return Resultado(len(preguntas), en_primero, en_primeros_5, fallas)
