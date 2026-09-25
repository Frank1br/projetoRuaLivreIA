"""
Propriedades do Nó de Análise Paraconsistente (NAP + ParaExtrctr),
verificadas sobre uma grade de anotações (mu, lambda) em [0, 1].
"""
import itertools
import math

import pytest

from app.services.paraconsistent import ParaAnalisador

PASSOS = [i / 20 for i in range(21)]
GRADE = list(itertools.product(PASSOS, PASSOS))

para = ParaAnalisador()


@pytest.mark.parametrize("mu,lam", GRADE)
def test_propriedades_do_extrator(mu, lam):
    r = para.analisar(mu, lam)
    Gc, Gct = mu - lam, mu + lam - 1
    d = math.sqrt((1 - abs(Gc)) ** 2 + Gct ** 2)

    assert r["distancia_logica"] == pytest.approx(d, abs=1e-4)
    assert 0.0 <= r["evidencia_real_resultante"] <= 1.0
    assert abs(r["grau_certeza_real"]) <= abs(Gc) + 1e-4  # extrair contradição nunca aumenta a certeza
    if d >= 1:
        assert r["grau_certeza_real"] == 0.0
        assert r["evidencia_real_resultante"] == 0.5
    else:
        assert math.copysign(1, r["grau_certeza_real"]) == math.copysign(1, Gc)


@pytest.mark.parametrize("mu,lam", GRADE)
def test_simetria(mu, lam):
    """Trocar mu por lambda espelha a certeza real em torno da neutralidade."""
    a = para.analisar(mu, lam)
    b = para.analisar(lam, mu)
    assert a["grau_certeza_real"] == pytest.approx(-b["grau_certeza_real"], abs=1e-4)
    assert a["evidencia_real_resultante"] + b["evidencia_real_resultante"] == pytest.approx(1.0, abs=1e-4)


def test_vertices_do_reticulado():
    v = para.analisar(1.0, 0.0)
    assert v["estado_logico"] == "VERDADEIRO"
    assert v["evidencia_real_resultante"] == 1.0

    f = para.analisar(0.0, 1.0)
    assert f["estado_logico"] == "FALSO"
    assert f["evidencia_real_resultante"] == 0.0

    assert para.analisar(1.0, 1.0)["estado_logico"] == "INCONSISTENTE"
    assert para.analisar(0.0, 0.0)["estado_logico"] == "PARACOMPLETO"
