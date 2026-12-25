from laboral.dictamenes import leer_dictamen, leer_mes, leer_periodos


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
                     "resumen": "Debe considerarse el universo de trabajadores."}
