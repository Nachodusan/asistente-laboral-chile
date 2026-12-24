"""Baja el Código del Trabajo y una muestra al azar de preguntas de la Dirección del Trabajo."""

import html
import json
import random
import re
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
    (DATOS / "paginas").mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True) as web:
        pdf = web.get(CODIGO).raise_for_status()
        (DATOS / "codigo.pdf").write_bytes(pdf.content)
        print(f"Código: {len(pdf.content) / 1e6:.1f} MB, {pdf.headers.get('last-modified')}")

        preguntas = leer_lista(web.get(LISTA).raise_for_status().text)
        (DATOS / "lista.json").write_text(json.dumps(preguntas, ensure_ascii=False, indent=1))
        elegidas = random.Random(SEMILLA).sample(sorted(preguntas), MUESTRA)
        for numero in elegidas:
            destino = DATOS / "paginas" / f"{numero}.html"
            if destino.exists():
                continue
            respuesta = web.get(f"{SITIO}/portal/1628/w3-article-{numero}.html")
            if respuesta.status_code == 200:
                destino.write_text(respuesta.text)
            else:
                print(f"{numero}: {respuesta.status_code}")
            time.sleep(1)
    print(f"Preguntas publicadas: {len(preguntas)}. Bajadas: {len(list((DATOS / 'paginas').glob('*.html')))}")


if __name__ == "__main__":
    main()
