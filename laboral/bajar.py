"""Baja el Código del Trabajo y las preguntas de la Dirección del Trabajo, de a una por segundo."""

import html
import json
import random
import re
import sys
import time
from pathlib import Path

import httpx

DATOS = Path(__file__).parent / "datos"
SITIO = "https://www.dt.gob.cl"
CODIGO = f"{SITIO}/legislacion/1624/articles-95516_recurso_1.pdf"
LISTA = f"{SITIO}/portal/1628/w3-propertyvalue-22206.html"
MUESTRA = 100
SEMILLA = 42


def limpiar(trozo: str) -> str:
    trozo = re.sub(r"<!--.*?-->|<(script|style).*?</\1>", " ", trozo, flags=re.S)
    trozo = re.sub(r"<(br|/p|/li|/div|/h\d)[^>]*>", "\n", trozo)
    texto = html.unescape(re.sub(r"<[^>]+>", " ", trozo)).replace("\xa0", " ")
    lineas = (re.sub(r"\s+", " ", linea).strip() for linea in texto.split("\n"))
    return "\n".join(linea for linea in lineas if linea)


def leer_lista(pagina: str) -> dict[str, str]:
    """Devuelve {número de página: pregunta}, sin repetidas."""
    preguntas = {}
    enlaces = re.findall(r'<a[^>]+href="(?:[^"]*/)?w3-article-(\d+)\.html"[^>]*>(.*?)</a>', pagina, re.S)
    for numero, texto in enlaces:
        texto = limpiar(texto).replace("\n", " ")
        if "?" in texto:
            preguntas.setdefault(numero, texto)
    return preguntas


def main() -> None:
    """Sin argumentos baja la muestra de 100. Con "todas", las que falten. Lo ya bajado no se vuelve a pedir."""
    (DATOS / "paginas").mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True) as web:
        if not (DATOS / "codigo.pdf").exists():
            (DATOS / "codigo.pdf").write_bytes(web.get(CODIGO).raise_for_status().content)
        if not (DATOS / "lista.json").exists():
            lista = leer_lista(web.get(LISTA).raise_for_status().text)
            (DATOS / "lista.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1))
        preguntas = json.loads((DATOS / "lista.json").read_text())
        elegidas = sorted(preguntas) if "todas" in sys.argv else random.Random(SEMILLA).sample(sorted(preguntas), MUESTRA)
        faltan = [n for n in elegidas if not (DATOS / "paginas" / f"{n}.html").exists()]
        seguidos = 0
        for i, numero in enumerate(faltan, 1):
            try:
                respuesta = web.get(f"{SITIO}/portal/1628/w3-article-{numero}.html").raise_for_status()
                (DATOS / "paginas" / f"{numero}.html").write_text(respuesta.text)
                seguidos = 0
            except httpx.HTTPError as error:
                seguidos += 1
                print(f"{numero}: {error}", flush=True)
                if seguidos == 5:
                    raise SystemExit("Cinco errores seguidos: el sitio puede estar pidiendo que paremos.")
                time.sleep(10)
            if i % 100 == 0:
                print(f"{i} de {len(faltan)}", flush=True)
            time.sleep(1)
    print(f"Preguntas publicadas: {len(preguntas)}. Bajadas: {len(list((DATOS / 'paginas').glob('*.html')))}")


if __name__ == "__main__":
    main()
