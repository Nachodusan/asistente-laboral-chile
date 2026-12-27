"""Baja los dictámenes de la Dirección del Trabajo desde 1995, y sus ordinarios desde 2014.

Se eligen por fecha y tipo, nunca por las preguntas: bajar solo los que citan las preguntas inflaría la medición.
Los ordinarios se midieron y no se usan en las respuestas: repiten casi todo lo que ya se lee (ver DECISIONES.md).
Uso: uv run python -m laboral.dictamenes lista | bajar | bajar-ordinarios | leer
"""

import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import httpx

from laboral.bajar import DATOS, SITIO, limpiar

DESDE = 1995
ORDINARIOS_DESDE = "2014"
TEXTO_DESDE = "2014"  # los textos más viejos copian artículos que ya cambiaron
ANUNCIA = re.compile(r"^\W*(?:\d\W+)?(?:fija|absuelve|sistematiza|establece|atiende|informa|se pronuncia|emite|responde|da respuesta|"
                     r"imparte|precisa|actualiza|refunde|determina|analiza|interpreta|delimita|define|sentido y alcance|doctrina|ley)\b", re.I)
NO_CONTESTA = re.compile(r"carece de (?:competencia|facultad|atribuci)|(?:debe|corresponde) abstenerse|no (?:es|resulta) competente|incompeten", re.I)
SISTEMA_ASISTENCIA = re.compile(r"(?:sistema|registro) (?:especial )?de (?:registro y )?(?:control de )?asistencia", re.I)
NORMATIVA = f"{SITIO}/legislacion/1624"
CARPETA = DATOS / "dictamenes"
CARPETA_ORDINARIOS = DATOS / "ordinarios"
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


def solo_anuncia(resumen: str) -> bool:
    """"Fija sentido y alcance de la ley 21.645" no dice qué fija: ahí hay que leer el texto completo."""
    return bool(ANUNCIA.search(resumen)) and len(resumen) < 500 and "láusula" not in resumen


def cuerpo(pagina: str) -> str:
    """El texto sin el encabezado ni la firma, que traen nombres y direcciones. Vacío si el sitio solo tiene el PDF."""
    hallado = re.search(r'<div id="article_i__w3_ar_ArticuloCompleto_cuerpo_1"[^>]*>(.*?)(?=<div id="article_i__|<h4|<div class="(?:recuadro|relacion|figure))', pagina, re.S)
    lineas = limpiar(hallado[1]).split("\n") if hallado else []
    destinatario = [i for i, linea in enumerate(lineas[:80]) if re.match(r"\s*(?:A|PARA)\s*:", linea)]
    lineas = lineas[destinatario[-1] + 1:] if destinatario else lineas
    inicio = next((i for i, linea in enumerate(lineas) if len(linea) > 120), len(lineas))
    fin = next((i for i, linea in enumerate(lineas) if i > inicio and re.match(r"\W*(?:Saluda|Distribuci[óo]n\b|Concordancias\b)", linea)), len(lineas))
    return "\n".join(lineas[inicio:fin])


def leer_dictamen(pagina: str) -> dict:
    """La ficha y el resumen oficial. El texto completo solo se guarda cuando el resumen no dice nada."""
    def campo(patron: str) -> str:
        hallado = re.search(patron, pagina, re.S)
        return limpiar(hallado[1]).replace("\n", " ") if hallado else ""

    hallada = re.search(r"iso8601-(\d{4})(\d\d)(\d\d)", pagina)
    fecha = "-".join(hallada.groups()) if hallada else ""
    resumen = campo(r'<(?:p|div) class="abstract[^>]*>(.*?)</(?:p|div)>')
    return {"titulo": campo(r'<h3 class="titulo aid-[^>]*>(.*?)</h3>'),
            "fecha": fecha,
            "materias": campo(r'<p class="epigrafe[^>]*>(.*?)</p>'),
            "resumen": resumen,
            "texto": cuerpo(pagina) if fecha >= TEXTO_DESDE and solo_anuncia(resumen) else ""}


def sirve(ficha: dict) -> bool:
    """Descarta los ordinarios que no explican la ley: los que no contestan y los permisos a sistemas de asistencia."""
    return not (NO_CONTESTA.search(ficha["resumen"]) or SISTEMA_ASISTENCIA.search(ficha["materias"]))


def leer_archivo(archivo: Path) -> dict:
    return {"id": archivo.stem, **leer_dictamen(archivo.read_text()), "enlace": f"{NORMATIVA}/w3-article-{archivo.stem}.html"}


def leer() -> None:
    for tipo, carpeta in (("dictamen", CARPETA), ("ordinario", CARPETA_ORDINARIOS)):
        with ProcessPoolExecutor(4) as pool:
            todas = [{"tipo": tipo, **f} for f in pool.map(leer_archivo, sorted(carpeta.glob("*.html")), chunksize=50)]
        fichas = [f for f in todas if tipo == "dictamen" or sirve(f)]
        if tipo == "ordinario":  # su resumen suele nombrar a quien consultó: si solo anuncia, bastan las materias
            fichas = [{**f, "resumen": f["materias"]} if solo_anuncia(f["resumen"]) else f for f in fichas]
        (DATOS / f"{carpeta.name}.json").write_text(json.dumps(fichas, ensure_ascii=False, indent=1))
        sin = {c: [f["id"] for f in fichas if not f[c]] for c in ("titulo", "fecha", "materias", "resumen")}
        print(f"{carpeta.name}: {len(todas)} leídos, {len(fichas)} sirven, {sum(bool(f['texto']) for f in fichas)} con texto. "
              f"Sin dato: { {c: (len(v), v[:5]) for c, v in sin.items()} }")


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


def bajar(web: httpx.Client, tipo: str, desde: str, carpeta: Path) -> None:
    """Lo ya bajado no se vuelve a pedir. Si falla uno, se anota y se sigue; con cinco fallas, se para."""
    carpeta.mkdir(parents=True, exist_ok=True)
    pedidos = [d["id"] for d in json.loads(LISTA.read_text()) if d["tipo"] == tipo and d["fecha"] >= desde]
    faltan = [n for n in pedidos if not (carpeta / f"{n}.html").exists()]
    fallas = []

    def uno(numero: str) -> None:
        if len(fallas) >= 5:
            return
        try:
            (carpeta / f"{numero}.html").write_text(pedir(web, f"{NORMATIVA}/w3-article-{numero}.html"))
        except httpx.HTTPError as error:
            fallas.append(f"{numero}: {error}")

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(uno, faltan))
    print(f"{tipo} en la lista: {len(pedidos)}. Bajados: {len(list(carpeta.glob('*.html')))}. Fallas: {fallas}")


def main() -> None:
    if sys.argv[1:] == ["leer"]:
        return leer()
    with httpx.Client(timeout=60, follow_redirects=True) as web:
        if sys.argv[1:] == ["lista"]:
            listar(web)
        elif sys.argv[1:] == ["bajar"]:
            bajar(web, "Dictámenes", str(DESDE), CARPETA)
        elif sys.argv[1:] == ["bajar-ordinarios"]:
            bajar(web, "Ordinarios", ORDINARIOS_DESDE, CARPETA_ORDINARIOS)
        else:
            raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
