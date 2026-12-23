from asistente.fusion import fusionar


def test_gana_el_que_esta_arriba_en_las_dos():
    assert fusionar(["a", "b", "c"], ["b", "d"])[0] == "b"


def test_una_sola_lista_no_cambia():
    assert fusionar(["a", "b", "c"]) == ["a", "b", "c"]
