"""Usa la base local en un esquema aparte, que se borra al final. Nunca la de AWS."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from types import SimpleNamespace as Objeto

import httpx
import openai
import psycopg
import pytest
from fastapi.testclient import TestClient

from laboral import limites
from laboral.web import app as web

DIRECCION = os.environ.get("DATABASE_URL", "")


def conectar():
    return psycopg.connect(DIRECCION, connect_timeout=2, options="-c search_path=prueba_limites")


@pytest.fixture
def base(monkeypatch):
    if "@127.0.0.1" not in DIRECCION and "@localhost" not in DIRECCION:
        pytest.skip("solo con la base local")
    try:
        con = psycopg.connect(DIRECCION, connect_timeout=2, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("la base local está apagada")
    con.execute("DROP SCHEMA IF EXISTS prueba_limites CASCADE")
    con.execute("CREATE SCHEMA prueba_limites")
    monkeypatch.setattr(limites, "conectar", conectar)
    monkeypatch.setenv("RESPUESTAS_POR_PERSONA", "10")
    monkeypatch.setenv("GASTO_DIARIO_USD", "0.50")
    limites.preparar()
    yield con
    con.execute("DROP SCHEMA prueba_limites CASCADE")
    con.close()


def cuantos_pasan(funcion, veces, error):
    def uno(_):
        try:
            return bool(funcion())
        except error:
            return False
    with ThreadPoolExecutor(20) as pool:
        return sum(pool.map(uno, range(veces)))


def test_muchos_pedidos_a_la_vez_no_pasan_el_limite_por_persona(base):
    assert cuantos_pasan(lambda: limites.contar("200.1.1.1", "redactar"), 60, limites.SinCupo) == 10
    assert cuantos_pasan(lambda: limites.contar("200.1.1.1", "buscar"), 60, limites.SinCupo) == 30
    assert limites.contar("200.1.1.2", "redactar")  # otra persona no se ve afectada


def test_muchos_pedidos_a_la_vez_no_pasan_el_gasto_diario(base):
    assert cuantos_pasan(lambda: limites.apartar(Decimal("0.02")), 60, limites.SinPresupuesto) == 25
    assert base.execute("SELECT dolares FROM prueba_limites.uso_gasto").fetchone()[0] == Decimal("0.50")


def test_no_guarda_la_direccion_y_junta_la_red_ipv6(base):
    limites.contar("200.1.1.1", "redactar")
    assert "200.1.1.1" not in str(base.execute("SELECT * FROM prueba_limites.uso_personas").fetchall())
    assert limites.contar("2800:1:2:3::1", "redactar") == limites.contar("2800:1:2:3:9:9:9:9", "redactar")


def test_al_dia_siguiente_vuelve_a_empezar(base):
    for _ in range(10):
        limites.contar("200.1.1.1", "redactar")
    limites.apartar(Decimal("0.50"))
    for tabla in ("uso_sal", "uso_personas", "uso_gasto"):
        base.execute(f"UPDATE prueba_limites.{tabla} SET dia = dia - 1")
    assert limites.contar("200.1.1.1", "redactar") and limites.apartar(Decimal("0.02"))
    assert base.execute("SELECT count(*) FROM prueba_limites.uso_personas").fetchone()[0] == 1


@pytest.fixture
def pagina(base, monkeypatch):
    """La página con un modelo simulado: no se llama a DeepInfra."""
    estado = Objeto(falla=None, llamadas=0)

    def crear(**_):
        estado.llamadas += 1
        if estado.falla:
            raise estado.falla
        return Objeto(choices=[Objeto(message=Objeto(content="Sí [art. 22]."), finish_reason="stop")],
                      usage=Objeto(prompt_tokens=4000, completion_tokens=500))
    simulado = Objeto(chat=Objeto(completions=Objeto(create=crear)))
    simulado.with_options = lambda **_: simulado
    monkeypatch.setattr(web, "cliente_deepinfra", lambda: simulado)
    monkeypatch.setattr(web, "buscar_dictamenes", lambda *_: [])
    monkeypatch.setattr(web.otras, "buscar_otras", lambda *_: [])
    monkeypatch.setattr(web.otras, "otros_articulos", lambda: {})
    monkeypatch.setattr(web, "articulos", lambda: {"22": {"articulo": "22", "ubicacion": "Jornada", "texto": "Cuarenta horas."}})
    vector = Objeto(astype=lambda _: None)
    monkeypatch.setitem(sys.modules, "laboral.significado", Objeto(crear_embeddings=lambda _: [vector]))
    navegador = TestClient(web.app)
    estado.pedir = lambda: navegador.post("/api/redactar", json={"texto": "¿Cuántas horas?", "articulos": [{"clave": "22", "parte": 0}]})
    estado.gasto = lambda: base.execute("SELECT dolares, respuestas FROM prueba_limites.uso_gasto").fetchone()
    return estado


def test_la_pagina_anota_el_gasto_real_y_corta_en_el_limite(pagina):
    respuestas = [pagina.pedir() for _ in range(12)]
    assert [r.status_code for r in respuestas] == [200] * 10 + [429] * 2
    assert "10 respuestas por día" in respuestas[-1].json()["detail"]
    assert pagina.llamadas == 10
    assert pagina.gasto() == (10 * limites.costo(4000, 500), 10)


def test_con_el_tope_de_gasto_no_llama_al_modelo_ni_descuenta(pagina, monkeypatch, base):
    monkeypatch.setenv("GASTO_DIARIO_USD", "0.001")
    r = pagina.pedir()
    assert r.status_code == 429 and "para todos" in r.json()["detail"] and pagina.llamadas == 0
    assert base.execute("SELECT cantidad FROM prueba_limites.uso_personas").fetchone()[0] == 0


def test_si_falla_el_modelo_no_descuenta_la_consulta(pagina, base):
    pedido = httpx.Request("POST", "https://prueba")
    pagina.falla = openai.APIStatusError("sin saldo", response=httpx.Response(402, request=pedido), body=None)
    assert pagina.pedir().status_code == 503
    assert pagina.gasto() == (0, 0)
    pagina.falla = openai.APITimeoutError(request=pedido)  # quizás se cobró: queda apartado
    assert pagina.pedir().status_code == 503
    assert pagina.gasto()[0] > 0
    assert base.execute("SELECT cantidad FROM prueba_limites.uso_personas").fetchone()[0] == 0
