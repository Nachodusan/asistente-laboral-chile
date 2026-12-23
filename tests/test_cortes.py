from pathlib import Path

import pytest

from asistente.cortes import CORTES

MANUALES = [p.read_text(encoding="utf-8") for p in
            (Path(__file__).parent.parent / "datos_ruta_sur" / "manuales").glob("*.md")]


@pytest.mark.parametrize("corte", CORTES)
def test_ningun_corte_pierde_texto(corte):
    for texto in MANUALES:
        assert "".join("".join(CORTES[corte](texto)).split()) == "".join(texto.split())


def test_cantidad_de_pedazos():
    texto = "# T\n\nCódigo: X\n\n## 1. A\n\nuno\n\n## 2. B\n\ndos\n"
    assert {c: len(f(texto)) for c, f in CORTES.items()} == {"parrafo": 6, "seccion": 3, "entero": 1}
