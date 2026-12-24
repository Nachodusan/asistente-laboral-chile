from laboral.bajar import leer_lista
from laboral.preguntas import citados


def test_cita_directa():
    assert citados("(Ver: Artículo 32 Código del Trabajo)") == ["32"]


def test_cita_al_reves_con_dos_articulos():
    assert citados("(Ver: Código del Trabajo, artículos 67 y 73; Dictamen 954/9)") == ["67", "73"]


def test_articulo_bis():
    assert citados("según el artículo 38 bis del Código del Trabajo") == ["38 bis"]


def test_numeral_no_es_parte_del_articulo():
    assert citados("en el artículo 159 N°2 del Código del Trabajo") == ["159"]


def test_no_cuenta_articulos_de_otra_ley():
    assert citados("el artículo 24 de la Ley 19.620 y el Código del Trabajo") == []


def test_lista_sin_repetidas_ni_menus():
    pagina = """<a href="w3-article-1.html">¿Uno?</a><a href="/portal/1628/w3-article-1.html">¿Uno?</a>
    <a href="w3-article-2.html">Trámites</a>"""
    assert leer_lista(pagina) == {"1": "¿Uno?"}
