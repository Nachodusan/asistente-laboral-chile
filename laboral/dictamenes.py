"""Baja los dictámenes de la Dirección del Trabajo publicados desde 1995.

Se eligen por fecha y tipo, nunca por las preguntas: bajar solo los que citan las preguntas inflaría la medición.
Uso: uv run python -m laboral.dictamenes lista | bajar | leer
"""

import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx

from laboral.bajar import DATOS, SITIO, limpiar

DESDE = 1995
NORMATIVA = f"{SITIO}/legislacion/1624"
CARPETA = DATOS / "dictamenes"
LISTA = DATOS / "lista_dictamenes.json"


def leer_periodos(pagina: str) -> dict[str, tuple[str, int]]:
    """{nombre: (número de página, cantidad)} de los años o meses que muestra la página."""
    enlaces = re.findall(r'w3-propertyvalue-(\d+)\.html"[^>]*>\s*([^<]+?)\s*</a>(?:\s*<span class="counting">\((\d+)\))?', pagina)
    return {nombre: (numero, int(cantidad or 0)) for numero, nombre, cantidad in enlaces}


def leer_mes(pagina: str) -> list[dict]:
    """Los documentos de un mes, con su tipo tal como lo rotula el sitio."""
    documentos = []
    for trozo in pagina.split('<div class="recuadro')[1:]:
        numero = re.search(r"\baid-(\d+)", trozo)
        fecha = re.search(r"Fecha:\s*(\d\d)/(\d\d)/(\d{4})", limpiar(trozo).replace("\n", " "))
        if numero and fecha:
            texto = limpiar('<div class="recuadro' + trozo).replace("\n", " ")
            dia, mes, anio = fecha.groups()
            documentos.append({"id": numero[1], "tipo": texto.split()[0],
                               "titulo": texto[:300], "fecha": f"{anio}-{mes}-{dia}"})
    return documentos


def leer_dictamen(pagina: str) -> dict:
    """Solo la ficha y el resumen oficial: el texto completo trae nombres y direcciones de quienes consultaron."""
    def campo(patron: str) -> str:
        hallado = re.search(patron, pagina, re.S)
        return limpiar(hallado[1]).replace("\n", " ") if hallado else ""

    fecha = re.search(r"iso8601-(\d{4})(\d\d)(\d\d)", pagina)
    return {"titulo": campo(r'<h3 class="titulo aid-[^>]*>(.*?)</h3>'),
            "fecha": "-".join(fecha.groups()) if fecha else "",
            "materias": campo(r'<p class="epigrafe[^>]*>(.*?)</p>'),
            "resumen": campo(r'<(?:p|div) class="abstract[^>]*>(.*?)</(?:p|div)>')}


def leer() -> None:
    fichas = [{"id": f.stem, **leer_dictamen(f.read_text()), "enlace": f"{NORMATIVA}/w3-article-{f.stem}.html"}
              for f in sorted(CARPETA.glob("*.html"))]
    (DATOS / "dictamenes.json").write_text(json.dumps(fichas, ensure_ascii=False, indent=1))
    sin = {c: [f["id"] for f in fichas if not f[c]] for c in ("titulo", "fecha", "materias", "resumen")}
    print(f"{len(fichas)} dictámenes. Sin dato: { {c: (len(v), v[:5]) for c, v in sin.items()} }")


def pedir(web: httpx.Client, direccion: str) -> str:
    for espera in (10, 30, None):
        try:
            texto = web.get(direccion).raise_for_status().text
            time.sleep(1)
            return texto
        except httpx.HTTPError:
            if espera is None:
                raise
            time.sleep(espera)


def listar(web: httpx.Client) -> None:
    """Los años que ya están en la lista no se vuelven a pedir."""
    guardados = json.loads(LISTA.read_text()) if LISTA.exists() else []
    listos = {a for a, n in Counter(d["fecha"][:4] for d in guardados).items() if n > 5}  # alguno suelto cae en otro año
    anios = {a: n for a, (n, _) in leer_periodos(pedir(web, f"{NORMATIVA}/w3-channel.html")).items()
             if a.isdigit() and int(a) >= DESDE and a not in listos}

    def un_anio(numero: str) -> tuple[int, list[dict]]:
        meses = [m for m in leer_periodos(pedir(web, f"{NORMATIVA}/w3-propertyvalue-{numero}.html")).values() if m[1]]
        return sum(c for _, c in meses), [d for n, _ in meses for d in leer_mes(pedir(web, f"{NORMATIVA}/w3-propertyvalue-{n}.html"))]

    with ThreadPoolExecutor(3) as pool:
        partes = list(pool.map(un_anio, anios.values()))
    documentos = {d["id"]: d for d in guardados} | {d["id"]: d for _, ds in partes for d in ds}
    LISTA.write_text(json.dumps(list(documentos.values()), ensure_ascii=False, indent=1))
    print(f"El sitio anuncia {sum(c for c, _ in partes)}; leídos {sum(len(ds) for _, ds in partes)}; en la lista {len(documentos)}")
    print(Counter(d["tipo"] for d in documentos.values()).most_common(10))


def bajar(web: httpx.Client) -> None:
    """Lo ya bajado no se vuelve a pedir. Si falla uno, se anota y se sigue; con cinco fallas, se para."""
    dictamenes = [d["id"] for d in json.loads(LISTA.read_text()) if d["tipo"] == "Dictámenes"]
    faltan = [n for n in dictamenes if not (CARPETA / f"{n}.html").exists()]
    fallas = []

    def uno(numero: str) -> None:
        if len(fallas) >= 5:
            return
        try:
            (CARPETA / f"{numero}.html").write_text(pedir(web, f"{NORMATIVA}/w3-article-{numero}.html"))
        except httpx.HTTPError as error:
            fallas.append(f"{numero}: {error}")

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(uno, faltan))
    print(f"Dictámenes en la lista: {len(dictamenes)}. Bajados: {len(list(CARPETA.glob('*.html')))}. Fallas: {fallas}")


def main() -> None:
    if sys.argv[1:] == ["leer"]:
        return leer()
    CARPETA.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True) as web:
        if sys.argv[1:] == ["lista"]:
            listar(web)
        elif sys.argv[1:] == ["bajar"]:
            bajar(web)
        else:
            raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
