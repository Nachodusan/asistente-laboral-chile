import pytest
from pydantic import ValidationError

from laboral.medir_busqueda_resumen import resumir
from laboral.web.app import Pregunta


def test_rechaza_preguntas_vacias_o_eternas():
    for texto in ("", "a" * 301):
        with pytest.raises(ValidationError):
            Pregunta(texto=texto)


def test_el_resumen_cuenta_puestos():
    casos = [{"puesto": 1}, {"puesto": 5}, {"puesto": 6}, {"puesto": None}]
    assert resumir({"x": casos}) == {"preguntas": 4, "busquedas": [
        {"nombre": "x", "primero": 1, "primeros_5": 2, "primeros_20": 3}]}
