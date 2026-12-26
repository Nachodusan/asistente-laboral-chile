from laboral.articulos import clave, renglones, separar
from laboral.bajar import leer_lista
from laboral.partes import partes
from laboral.preguntas import citados
from laboral.responder import con_remisiones, ordenar_citas
from laboral.separar import repartir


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


def test_articulo_con_letra_separada():
    assert citados("(Ver: Código del Trabajo , artículos 183- B y 183- D ; Dictamen 0141)") == ["183-B", "183-D"]


PAGINA = """DFL 1, TRABAJO (2002)
Biblioteca del Congreso
 página 1 de 1
     TITULO PRELIMINAR
     Artículo 1.o Las relaciones laborales entre                L. 18620
los empleadores y los trabajadores.                             Art. 1º
     Estas normas no se aplicarán.
     LIBRO I
     DEL CONTRATO
     Capítulo VII
     DEL FERIADO
ANUAL
 Art. 23 Bis. Tendrán derecho a quince días.
NOTA 1
     El artículo 2º de la LEY 19945 dice algo.
     Artículo 183-Ñ.- Podrá celebrarse:
        7                 10
     Artículo 183-AA.- La usuaria del artículo 22
Artículo 23 responde.
     Título Final
     DE LA FISCALIZACIÓN
     Artículo 152 quáter O bis.- Art. 152.- Fiscaliza.
     ARTICULOS TRANSITORIOS"""


def test_separa_articulos_sin_notas_ni_margen():
    leidos = separar(renglones([PAGINA]))
    assert [(a["articulo"], a["texto"]) for a in leidos] == [
        ("1", "Las relaciones laborales entre los empleadores y los trabajadores.\nEstas normas no se aplicarán."),
        ("23 bis", "Tendrán derecho a quince días."), ("183-Ñ", "Podrá celebrarse: 7 → 10."),
        ("183-AA", "La usuaria del artículo 22 Artículo 23 responde."), ("152 quáter O bis", "Fiscaliza.")]
    assert [a["ubicacion"] for a in leidos] == ["TÍTULO PRELIMINAR"] + ["DEL CONTRATO > DEL FERIADO ANUAL"] * 3 + ["DEL CONTRATO > DE LA FISCALIZACIÓN"]


def test_misma_clave_para_distintas_escrituras():
    assert clave("183-J") == clave("183 J")


def test_cada_causal_queda_en_su_parte():
    articulo = {"articulo": "159", "ubicacion": "LIBRO > DE LA TERMINACIÓN", "texto":
                "El contrato terminará en los siguientes casos:\n1.- Mutuo acuerdo.\n2.- Renuncia del trabajador, dando\naviso."}
    assert partes(articulo) == [
        "DE LA TERMINACIÓN. Artículo 159. El contrato terminará en los siguientes casos:",
        "DE LA TERMINACIÓN. Artículo 159. El contrato terminará en los siguientes casos: [...] 1.- Mutuo acuerdo.",
        "DE LA TERMINACIÓN. Artículo 159. El contrato terminará en los siguientes casos: [...] 2.- Renuncia del trabajador, dando aviso.",
    ]


def _pregunta(numero, texto, respuesta):
    return {"numero": numero, "pregunta": texto, "respuesta": respuesta}


def test_el_examen_no_tiene_nada_mirado_ni_repetido():
    preguntas = [_pregunta(str(i), f"¿Pregunta {i}?", f"Respuesta {i}") for i in range(40)]
    preguntas += [_pregunta("a", "¿Pregunta 1?", "otra"), _pregunta("b", "¿Distinta?", "Otra.")]
    reparto = repartir(preguntas, miradas={"b"})
    assert {"1", "a", "b"} <= set(reparto["ajuste"])  # b comparte respuesta con a, y a comparte texto con 1
    assert not set(reparto["ajuste"]) & set(reparto["examen"])
    assert len(reparto["ajuste"]) + len(reparto["examen"]) == 42
    assert reparto == repartir(preguntas, miradas={"b"})


def test_solo_quedan_citas_a_articulos_leidos():
    leidos = {"67", "76bis", "183b"}
    assert ordenar_citas("Son 15 días [art. 67]. Hay turnos [arts. 67 y 76 bis].", leidos) == "Son 15 días [[67]]. Hay turnos [[67]] [[76bis]]."
    assert ordenar_citas("Inventada [art. 999].", leidos) == "Inventada."
    assert ordenar_citas("Paga la principal 【art. 183-B】", leidos) == "Paga la principal [[183b]]"


def test_suma_los_articulos_nombrados_pero_no_los_de_otras_leyes():
    todos = {k: {"articulo": k} for k in ("201", "174", "19", "56", "160")}
    fragmento = "en contravención a lo dispuesto en el artículo 174, y a los artículos 19 y 24 de la ley N° 19.620, y al artículo 56 de la ley N° 20.422, según el artículo 160."
    assert [a["articulo"] for a in con_remisiones([todos["201"]], [fragmento], todos)] == ["201", "174", "160"]


def test_el_tope_de_horas_depende_de_la_fecha():
    from datetime import date
    from laboral.articulos import gradual
    from laboral.vigencia import vigencia
    nota = "La modificación introducida por la ley 21561, se implementará de forma gradual, reduciéndose de cuarenta y cinco horas"
    a = {"articulo": "22", **gradual(nota, "no excederá de cuarenta horas semanales")}
    assert vigencia(a, date(2026, 12, 26)).startswith("Hoy rigen 42 horas semanales, no 40")
    assert vigencia(a, date(2026, 4, 25)).startswith("Hoy rigen 44 horas")
    assert vigencia(a, date(2028, 4, 26)) is None
    assert vigencia({"articulo": "7", **gradual("Otra nota.", "cuarenta horas")}) is None
    assert gradual(nota, "un máximo de dos horas por día") == {}
