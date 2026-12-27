import pytest

from laboral.articulos import clave
from laboral.buscador import Hallazgo
from laboral import otras
from laboral.otras import como_la_ley, con_tablas, elegir_mejores, revisar_version
from laboral.responder import armar_mensajes, con_remisiones, ordenar_citas

DFL = [{"articulo": f"{n} del DFL 44", "norma": "del DFL 44", "ubicacion": "SUBSIDIO", "texto": "Texto."} for n in ("4", "8", "8 bis")]
CODIGO = [{"articulo": n, "ubicacion": "PROTECCIÓN", "texto": "Texto."} for n in ("4", "8", "197 bis")]
TODOS = {clave(a["articulo"]): a for a in CODIGO + DFL}


def nombres(articulos):
    return [a["articulo"] for a in articulos]


def test_no_se_confunde_con_el_articulo_del_codigo():
    assert clave("8 bis del DFL 44") == clave("8 bis DFL N° 44") != clave("8 bis")
    assert clave("7 de la Ley 20.545") == clave("7 de la ley Nº 20545")
    texto = "Es un promedio [art. 8 del DFL 44]. Dura 12 semanas [art. 197 bis]. Otro [art. 8]."
    assert ordenar_citas(texto, {"8dfl44", "197bis"}) == "Es un promedio [[8dfl44]]. Dura 12 semanas [[197bis]]. Otro."


def test_el_dfl_nombra_sus_articulos_y_los_del_codigo():
    fragmento = "no se pide lo del artículo 4° en el permiso del artículo 197 bis del Código del Trabajo"
    assert nombres(con_remisiones([DFL[1]], [fragmento], TODOS)) == ["8 del DFL 44", "4 del DFL 44", "197 bis"]
    assert nombres(con_remisiones([DFL[2]], ["el inciso segundo del artículo anterior"], TODOS)) == ["8 bis del DFL 44", "8 del DFL 44"]
    assert nombres(con_remisiones([CODIGO[2]], ["según el artículo 8"], TODOS)) == ["197 bis", "8"]
    ajeno = "Agrégase el artículo 152 bis al decreto con fuerza de ley N° 1, según el artículo 197 bis del Código del Trabajo"
    assert nombres(con_remisiones([DFL[1]], [ajeno], TODOS | {"152": CODIGO[0]})) == ["8 del DFL 44", "197 bis"]


def test_solo_suma_lo_que_viene_al_caso():
    notas = [Hallazgo("a", 0, 0.5), Hallazgo("a", 1, 0.9), Hallazgo("b", 0, 0.6), Hallazgo("c", 0, 0.4), Hallazgo("d", 0, 0.35), Hallazgo("e", 0, 0.1)]
    assert elegir_mejores(notas) == [Hallazgo("a", 1, 0.9), Hallazgo("b", 0, 0.6), Hallazgo("c", 0, 0.4)]
    assert elegir_mejores(notas[-1:]) == []
    assert elegir_mejores([Hallazgo("e", 0, 0.2)], otras.NOTA_CESANTIA) == [Hallazgo("e", 0, 0.2)]


def test_el_modelo_sabe_que_es_otra_norma():
    assert "otra norma" not in armar_mensajes("¿?", CODIGO)[0]["content"]
    assert "otra norma" in armar_mensajes("¿?", CODIGO + DFL)[0]["content"]


def test_no_acepta_una_version_antigua():
    revisar_version("Ley 20545\nVersión: Última Versión De : 22-ENE-2016", "x.pdf")
    with pytest.raises(SystemExit):
        revisar_version("Tipo Version :Texto Original De : 14-05-2001\nFin Vigencia :02-09-2008", "x.pdf")


def test_el_seguro_solo_si_preguntan_por_el(monkeypatch):
    monkeypatch.setattr(otras, "otros_articulos", lambda: {"13": {"norma": "de la Ley 19.728"}, "8": {"norma": "del DFL 44"}})
    assert otras.viene_al_caso("13", "¿Me descuentan el seguro de cesantía?")
    assert otras.viene_al_caso("13", "Me quedé sin trabajo, ¿me pagan algo?")
    assert not otras.viene_al_caso("13", "¿Cuáles son las causales de despido?")
    assert otras.viene_al_caso("8", "¿Cuáles son las causales de despido?")


def test_las_tablas_van_en_su_lugar_o_no_carga():
    assert con_tablas("Según la tabla:\n.\nEl último mes.", ["Primer mes, 70%."]) == "Según la tabla:\nPrimer mes, 70%.\nEl último mes."
    with pytest.raises(SystemExit):
        con_tablas("Ya no hay tabla.", ["Primer mes, 70%."])


def test_pregunta_con_las_palabras_de_la_ley():
    assert como_la_ley("Me jubilo, ¿qué pasa con mi seguro?") == "Me pensiono, ¿qué pasa con mi seguro?"
    assert como_la_ley("¿Los jubilados cobran tras su jubilación?") == "¿Los pensionados cobran tras su pensión?"
    assert como_la_ley("¿Puedo sacar la plata de la AFC?") == "¿Puedo sacar la plata del seguro de cesantía?"
    assert como_la_ley("¿Cuánto dura la jornada?") == "¿Cuánto dura la jornada?"


def test_la_descripcion_encuentra_pero_se_muestra_la_ley():
    simple = otras.DESCRIPCION
    assert elegir_mejores([Hallazgo("a", simple, 0.9), Hallazgo("a", 2, 0.1), Hallazgo("a", 1, 0.05)]) == [Hallazgo("a", 2, 0.9)]
    assert elegir_mejores([Hallazgo("a", simple, 0.9)]) == [Hallazgo("a", 0, 0.9)]


def test_cada_articulo_del_seguro_tiene_descripcion():
    assert list(otras.EN_SIMPLE) == otras.NORMAS["de la Ley 19.728"]["articulos"]
