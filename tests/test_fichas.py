from pathlib import Path

import pytest

from asistente.cortes import CORTES_CON_ENCABEZADO
from asistente.fichas import formato_en, leer_ficha

RUTAS = sorted((Path(__file__).parent.parent / "datos_ruta_sur" / "manuales").glob("*.md"))


def test_la_ficha_coincide_con_el_nombre_del_archivo():
    for ruta in RUTAS:
        _, _, formato, version, vigente = leer_ficha(ruta.name, ruta.read_text(encoding="utf-8"))
        assert ruta.stem.endswith(f"_{formato.lower()}_v{version}")
        assert vigente == (version == 3)


@pytest.mark.parametrize("pregunta, esperado", [
    ("¿Cada cuánto se limpia en una tienda formato Urbana?", "Urbana"),
    ("en la tienda express", "Express"),
    ("¿Quién fundó Ruta Sur?", None),
    ("¿Cambia entre Urbana y Carretera?", None),
])
def test_formato_en(pregunta, esperado):
    assert formato_en(pregunta) == esperado


@pytest.mark.parametrize("corte", CORTES_CON_ENCABEZADO)
def test_todos_los_pedazos_dicen_formato_y_estado(corte):
    for ruta in RUTAS:
        for pedazo in CORTES_CON_ENCABEZADO[corte](ruta.read_text(encoding="utf-8")):
            assert "- formato " in pedazo and "Estado: " in pedazo
