"""El medidor se prueba con buscadores falsos cuyo resultado conocemos de antemano."""
import random
from pathlib import Path

import pytest

from evaluacion.medir import cargar, medir

MANUALES = sorted(p.name for p in (Path(__file__).parent.parent / "datos_ruta_sur" / "manuales").glob("*.md"))
PREGUNTAS = cargar()
CORRECTO = {p["pregunta"]: p["fuente"] for p in PREGUNTAS}


def otros(pregunta, n):
    return [m for m in MANUALES if m != CORRECTO[pregunta]][:n]


def test_solo_cuentan_las_preguntas_con_manual():
    assert len(PREGUNTAS) == 107


def test_tramposo_saca_100():
    r = medir(lambda q, n: [CORRECTO[q]], PREGUNTAS)
    assert (r.en_primero, r.en_primeros_5, r.fallas) == (107, 107, [])


def test_correcto_en_quinto_lugar_solo_cuenta_en_los_primeros_5():
    r = medir(lambda q, n: otros(q, 4) + [CORRECTO[q]], PREGUNTAS)
    assert (r.en_primero, r.en_primeros_5) == (0, 107)


def test_al_azar_da_casi_cero():
    azar = random.Random(1)
    vueltas = [medir(lambda q, n: azar.sample(MANUALES, n), PREGUNTAS) for _ in range(200)]
    total = 107 * len(vueltas)
    assert sum(r.en_primero for r in vueltas) / total == pytest.approx(1 / 240, abs=0.002)
    assert sum(r.en_primeros_5 for r in vueltas) / total == pytest.approx(5 / 240, abs=0.004)


def test_rechaza_manuales_repetidos():
    with pytest.raises(ValueError):
        medir(lambda q, n: [MANUALES[0]] * 2, PREGUNTAS)
