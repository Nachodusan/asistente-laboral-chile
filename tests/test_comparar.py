from types import SimpleNamespace as Objeto

import pytest

from laboral import comparar
from laboral.claude import Caja, SinPresupuesto
from laboral.comparar import corregir
from laboral.comparar import redactar_en_caja as redactar

ARTICULOS = [{"articulo": "67", "texto": "Quince días hábiles.", "ubicacion": "FERIADO"}]


def simular(monkeypatch, texto, motivo="end_turn", falla=None):
    pedidos = []

    def create(**p):
        pedidos.append(p)
        if falla:
            raise falla
        uso = Objeto(input_tokens=1000, output_tokens=100, cache_read_input_tokens=0, cache_creation_input_tokens=0)
        return Objeto(content=[Objeto(type="thinking"), Objeto(type="text", text=texto)], stop_reason=motivo, usage=uso)
    monkeypatch.setattr(comparar, "cliente", lambda: Objeto(messages=Objeto(create=create)))
    return pedidos


def test_redacta_revisa_las_citas_y_anota_el_gasto(monkeypatch):
    simular(monkeypatch, "Son quince días [art. 67] [art. 99].")
    caja = Caja(1)
    r, costo = redactar(caja, "claude-opus-5-6", "¿Vacaciones?", ARTICULOS, [])
    assert r.texto == "Son quince días [[67]]."
    assert costo == caja.gastado == pytest.approx(0.006) and caja.apartado == 0


def test_no_pide_nada_si_puede_pasar_el_tope(monkeypatch):
    pedidos = simular(monkeypatch, "x")
    with pytest.raises(SinPresupuesto):
        redactar(Caja(0.05), "claude-opus-5-6", "¿Vacaciones?", ARTICULOS, [])
    assert pedidos == []


def test_un_pedido_que_falla_cuenta_lo_maximo(monkeypatch):
    simular(monkeypatch, "", falla=RuntimeError("corte"))
    caja = Caja(1)
    with pytest.raises(RuntimeError):
        redactar(caja, "claude-opus-5-6", "¿Vacaciones?", ARTICULOS, [])
    assert caja.gastado > 0.16 and caja.apartado == 0


def test_respuesta_cortada_no_se_muestra(monkeypatch):
    simular(monkeypatch, "Son quince [art. 67]", motivo="max_tokens")
    assert redactar(Caja(1), "claude-haiku-5-5", "¿Vacaciones?", ARTICULOS, [])[0].texto is None


def test_el_corrector_no_sabe_que_modelo_escribio(monkeypatch):
    pedidos = simular(monkeypatch, '{"motivo": "igual", "nota": "correcta"}')
    nota, _ = corregir(Caja(1), {"pregunta": "¿Vacaciones?", "respuesta": "15 días"}, ARTICULOS, [], "Son quince [[67]].")
    assert nota["nota"] == "correcta"
    enviado = str(pedidos[0]["messages"])
    assert "haiku" not in enviado and "Qwen" not in enviado


def test_sin_nota_si_el_corrector_no_termina(monkeypatch):
    pedidos = simular(monkeypatch, "", motivo="schema_enforcement_failed")
    assert corregir(Caja(5), {"pregunta": "a", "respuesta": "b"}, ARTICULOS, [], "c")[0]["nota"] == "sin_corregir"
    assert len(pedidos) == 2
