from laboral import criterios
from laboral.dictamenes import leer_dictamen, leer_mes, leer_periodos
from laboral.responder import armar_mensajes


def test_lee_los_meses_con_su_cantidad():
    pagina = '<a class="x" href="w3-propertyvalue-191854.html" title="Ir a Diciembre">Diciembre</a> <span class="counting">(40)</span>'
    assert leer_periodos(pagina) == {"Diciembre": ("191854", 40)}


def test_distingue_dictamenes_de_ordinarios():
    recuadro = ('<div class="recuadro"><span>{}</span><h3 class="titulo aid-{} cid-900"><a href="w3-article-{}.html">ORD. N°5/1</a></h3>'
                '<p>Fecha: 31/12/2014</p><p>Jornada;</p></div>')
    pagina = "<div>menú</div>" + recuadro.format("Dictámenes", 10, 10) + recuadro.format("Ordinarios", 11, 11)
    leidos = leer_mes(pagina)
    assert [(d["id"], d["tipo"], d["fecha"]) for d in leidos] == [("10", "Dictámenes", "2014-12-31"), ("11", "Ordinarios", "2014-12-31")]


def test_del_dictamen_guarda_el_resumen_y_no_el_texto_con_nombres():
    pagina = ('<p class="epigrafe aid-1 cid-900">Quórum;</p><h3 class="titulo aid-1 cid-900">ORD. Nº2358/26</h3>'
              '<p class="fecha pnid-2294 iso8601-20140627T0000000400">27-jun-2014</p>'
              '<p class="abstract aid-1 cid-900">Debe considerarse el universo<br>de trabajadores.</p>'
              '<div class="articulo"><p>A : SEÑOR JUAN PÉREZ</p></div>')
    ficha = leer_dictamen(pagina)
    assert ficha == {"titulo": "ORD. Nº2358/26", "fecha": "2014-06-27", "materias": "Quórum;",
                     "resumen": "Debe considerarse el universo de trabajadores.", "texto": ""}


def test_cita_dictamenes_solo_si_los_leyo():
    from laboral.responder import armar_mensajes, ordenar_citas
    texto = "Sí se puede [dict. 1389/7]. Con límites [art. 22] [dictamen N° 5.667/33] [dict. 1/1]."
    assert ordenar_citas(texto, {"22"}, {"1389/7": "118", "5667/33": "117"}) == "Sí se puede [[d118]]. Con límites [[22]] [[d117]]."
    sin = armar_mensajes("¿?", [])
    assert "ictamen" not in sin[0]["content"] + sin[1]["content"]


def test_corta_los_resumenes_largos_sin_perder_texto():
    from laboral.criterios import LARGO, numero, pedazos
    oraciones = [f"Punto {i} sobre la jornada de trabajo pactada." for i in range(60)]
    cortados = pedazos({"materias": "Jornada;", "resumen": " ".join(oraciones)})
    assert len(cortados) > 1 and all(len(c) < LARGO + 60 for c in cortados)
    assert " ".join(c.removeprefix("Jornada;\n") for c in cortados) == " ".join(oraciones)
    assert numero("ORD. N°5.250/87") == "5250/87"


def test_un_dictamen_reemplazado_lleva_al_mas_nuevo():
    from laboral.criterios import reemplazos
    base = {"materias": ""}
    todos = [{**base, "id": "a", "titulo": "ORD. N°838/28", "fecha": "2023-06-12", "resumen": "Puede negociar."},
             {**base, "id": "b", "titulo": "ORD. N°308/29", "fecha": "2026-06-23", "resumen": "Se reconsidera íntegramente el Dictamen N°838/028 de 12.06.2023."},
             {**base, "id": "c", "titulo": "ORD. N°10/1", "fecha": "2026-07-01", "resumen": "Deniega reconsideración de dictamen N°308/29."}]
    assert reemplazos(todos) == {"a": "b"}


def test_reemplazo_con_numero_repetido_usa_el_anio():
    from laboral.criterios import reemplazos
    viejos = [{"id": "a", "titulo": "ORD. N°100/5", "fecha": "1996-02-01", "materias": "", "resumen": "x"},
              {"id": "b", "titulo": "ORD. N°100/5", "fecha": "2003-02-01", "materias": "", "resumen": "x"}]
    nuevo = {"id": "c", "titulo": "ORD. N°900/8", "fecha": "2010-01-01", "materias": ""}
    assert reemplazos(viejos + [{**nuevo, "resumen": "Reconsidera el dictamen 100/5, de 01.02.1996."}]) == {"a": "c"}
    assert reemplazos(viejos + [{**nuevo, "resumen": "Reconsidera el dictamen 100/5."}]) == {}


def test_guarda_un_lugar_para_un_dictamen_reciente(monkeypatch):
    from laboral import criterios
    monkeypatch.setattr(criterios, "es_reciente", lambda i: i >= 10)
    monkeypatch.setattr(criterios, "es_anterior", lambda i: None)
    assert criterios.elegir({1: 0.9, 2: 0.8, 3: 0.7, 10: 0.5, 11: 0.4}, 0.3) == [1, 2, 10]
    assert criterios.elegir({1: 0.9, 10: 0.8, 3: 0.7, 11: 0.4}, 0.3) == [1, 10, 3]
    assert criterios.elegir({1: 0.9, 2: 0.8, 3: 0.7, 10: 0.2}, 0.3) == [1, 2, 3]


def test_si_el_resumen_solo_anuncia_se_lee_el_texto_sin_nombres():
    parrafo = "Por necesidades del servicio se fija el alcance de la ley. " * 4
    pagina = ('<h3 class="titulo aid-1">ORD. N°67/1</h3><p class="fecha iso8601-20240119T00">19</p><p class="abstract aid-1">Fija sentido y alcance de la Ley N°21.645.</p>'
              '<div id="article_i__w3_ar_ArticuloCompleto_cuerpo_1" class="articulo"><p>DE : DIRECTOR</p><p>A : SEÑOR JUAN SOTO</p>'
              f'<p>CALLE FALSA 123</p><p>{parrafo}</p><p>El plazo es de 15 días.</p><p>Saluda a Ud.</p><p>ANA PÉREZ</p></div>'
              '<div id="article_i__w3_ar_Articulo_Catalogacion_1">')
    texto = leer_dictamen(pagina)["texto"]
    assert texto.startswith("Por necesidades") and texto.endswith("15 días.")
    con_doctrina = pagina.replace("Fija sentido y alcance de la Ley N°21.645.", "El empleador debe pagar el feriado.")
    assert leer_dictamen(con_doctrina)["texto"] == ""
    assert leer_dictamen(pagina.replace("20240119", "20070119"))["texto"] == ""  # puede copiar una ley que ya cambió


def test_los_pedazos_del_texto_dicen_de_que_ley_hablan():
    from laboral.criterios import pedazos
    cortados = pedazos({"materias": "Cuidados;", "resumen": "Fija alcance de la ley 21.645.", "texto": "El plazo es de 15 días."})
    assert cortados == ["Cuidados;\nFija alcance de la ley 21.645.", "Fija alcance de la ley 21.645.\nEl plazo es de 15 días."]


def test_reconoce_los_dictamenes_anteriores_a_la_reforma():
    viejo = {"fecha": "2000-07-20", "materias": "Organizaciones sindicales. Cuota sindical. Desafiliación."}
    assert criterios.antes_de_la_reforma(viejo) is True
    assert criterios.antes_de_la_reforma({**viejo, "fecha": "2017-06-22"}) is False
    assert criterios.antes_de_la_reforma({**viejo, "materias": "Feriado. Remuneración."}) is None


def test_si_uno_es_anterior_a_la_reforma_suma_uno_posterior(monkeypatch):
    monkeypatch.setattr(criterios, "es_reciente", lambda i: True)
    monkeypatch.setattr(criterios, "es_anterior", {1: True, 2: None, 3: None, 4: None, 5: False, 6: False}.get)
    assert criterios.elegir({1: 0.9, 2: 0.8, 3: 0.7, 4: 0.6, 5: 0.5, 6: 0.4}, 0.3) == [1, 2, 3, 5]
    assert criterios.elegir({2: 0.8, 3: 0.7, 4: 0.6, 5: 0.5}, 0.3) == [2, 3, 4]  # sin uno viejo no se suma nada
    assert criterios.elegir({1: 0.9, 2: 0.8, 3: 0.7, 5: 0.2}, 0.3) == [1, 2, 3]  # el nuevo no viene al caso


def test_avisa_al_modelo_que_un_dictamen_es_de_la_ley_anterior():
    d = {"numero": "3007/230", "fecha": "2000-07-20", "materias": "Cuota sindical", "resumen": "Debe cotizar."}
    assert "<aviso>" not in armar_mensajes("¿?", [], [d])[1]["content"]
    assert f"<aviso>{criterios.AVISO_REFORMA}</aviso>" in armar_mensajes("¿?", [], [{**d, "aviso": criterios.AVISO_REFORMA}])[1]["content"]
