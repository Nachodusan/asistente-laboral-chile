from asistente.responder import corregir_citas

MANUALES = ["cierre_carretera_v3.md", "apertura_carretera_v3.md"]


def test_corrige_un_nombre_mal_escrito():
    assert corregir_citas("$5.000 [ cierra_carretera_v3.md ]", MANUALES) == "$5.000 [cierre_carretera_v3.md]"


def test_saca_un_manual_que_no_leyo():
    assert corregir_citas("$5.000 [vacaciones.md]", MANUALES) == "$5.000"
