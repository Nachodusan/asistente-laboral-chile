import pytest

from laboral.articulos import clave
from laboral.buscador import Hallazgo
from laboral.otras import elegir_mejores, revisar_version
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
    ajeno = "Agrégase el artículo 152 bis al decreto con fuerza de ley N° 1, sobre el artículo 197 bis"
    assert nombres(con_remisiones([DFL[1]], [ajeno], TODOS | {"152": CODIGO[0]})) == ["8 del DFL 44", "197 bis"]


def test_solo_suma_lo_que_viene_al_caso():
    notas = [Hallazgo("a", 0, 0.5), Hallazgo("a", 1, 0.9), Hallazgo("b", 0, 0.6), Hallazgo("c", 0, 0.4), Hallazgo("d", 0, 0.1)]
    assert elegir_mejores(notas) == [Hallazgo("a", 1, 0.9), Hallazgo("b", 0, 0.6)]
    assert elegir_mejores(notas[-1:]) == []


def test_el_modelo_sabe_que_es_otra_norma():
    assert "otra norma" not in armar_mensajes("¿?", CODIGO)[0]["content"]
    assert "otra norma" in armar_mensajes("¿?", CODIGO + DFL)[0]["content"]


def test_no_acepta_una_version_antigua():
    revisar_version("Ley 20545\nVersión: Última Versión De : 22-ENE-2016", "x.pdf")
    with pytest.raises(SystemExit):
        revisar_version("Tipo Version :Texto Original De : 14-05-2001\nFin Vigencia :02-09-2008", "x.pdf")
