import pytest
from fastapi import HTTPException

from web.app import Pregunta, completar, ficha, panel


def test_suma_el_formato_elegido():
    p = Pregunta(texto="¿Con cuánto fondo inicial parte cada caja?", formato="Carretera")
    assert completar(p) == "¿Con cuánto fondo inicial parte cada caja en una tienda formato Carretera?"


def test_respeta_el_formato_que_ya_dice_la_pregunta():
    p = Pregunta(texto="¿Cuánto fondo hay en una tienda express?", formato="Carretera")
    assert completar(p) == p.texto


def test_rechaza_un_formato_inventado():
    with pytest.raises(HTTPException):
        completar(Pregunta(texto="¿Cuánto fondo hay?", formato="Playa"))


def test_ficha_lee_las_reglas():
    texto = "# Caja - formato Urbana\n\n## 3. Reglas\n\n- Uno: 1.\n- Dos: 2.\n\n## 4. Otra\n\nx\n"
    assert ficha("a.md", texto)["reglas"] == ["Uno: 1.", "Dos: 2."]


def test_el_panel_sale_de_las_mediciones():
    assert [b["primero"] for b in panel()["busqueda"]] == [25, 66, 103, 106, 107]
