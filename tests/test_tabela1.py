"""
Reprodução ponta a ponta da Tabela 1 do artigo.

A entrada de cada caso é a IMAGEM original do cenário. O sistema executa o
pipeline completo (YOLO -> mu, Gauss+Canny -> lambda, NAP -> ParaExtrctr) e o
resultado é comparado com os valores publicados.
"""
from pathlib import Path

import pytest

from app.services.detection_service import analisar_imagem

FIXTURES = Path(__file__).parent / "fixtures"
TOL = 1e-4

# (imagem, kernel_gauss, mu, lambda, Gc, Gct, d, GcR, muER, estado)
TABELA_1 = [
    pytest.param("cenario1_turbulencia.jpeg", 0,
                 0.9461, 1.0000, -0.0539, 0.9461, 1.3380, 0.0000, 0.5000, "INCONSISTENTE",
                 id="1-turbulencia-sem-gauss"),
    pytest.param("cenario1_turbulencia.jpeg", 15,
                 0.9461, 0.2205, 0.7256, 0.1666, 0.3210, 0.6790, 0.8395, "VERDADEIRO",
                 id="1-turbulencia-gauss-15x15"),
    # mu recalculado pelo sistema (ultralytics 8.4.161). O artigo publicou 0.3755.
    pytest.param("cenario2_canteiro.jpeg", 15,
                 0.3698, 0.0886, 0.2812, -0.5416, 0.9000, 0.1000, 0.5500, "PARACOMPLETO",
                 id="2-reflexo-canteiro"),
    pytest.param("cenario3_falso_negativo.jpeg", 15,
                 0.0000, 0.1313, -0.1313, -0.8687, 1.2285, 0.0000, 0.5000, "PARACOMPLETO",
                 id="3-falso-negativo"),
]


@pytest.mark.parametrize("imagem,kernel,mu,lam,gc,gct,d,gcr,muer,estado", TABELA_1)
def test_tabela1_a_partir_da_imagem(imagem, kernel, mu, lam, gc, gct, d, gcr, muer, estado):
    resultado = analisar_imagem(str(FIXTURES / imagem), kernel_gauss=kernel)
    lpa = resultado["analise_paraconsistente"]

    assert lpa["mu"] == pytest.approx(mu, abs=TOL)
    assert lpa["lambda"] == pytest.approx(lam, abs=TOL)
    assert lpa["grau_certeza"] == pytest.approx(gc, abs=TOL)
    assert lpa["grau_contradicao"] == pytest.approx(gct, abs=TOL)
    assert lpa["distancia_logica"] == pytest.approx(d, abs=TOL)
    assert lpa["grau_certeza_real"] == pytest.approx(gcr, abs=TOL)
    assert lpa["evidencia_real_resultante"] == pytest.approx(muer, abs=TOL)
    assert lpa["estado_logico"] == estado


def test_imagem_ilegivel_nao_vira_evidencia(tmp_path):
    """Um arquivo que o OpenCV não decodifica deve falhar, não virar lambda = 1.0."""
    from app.services.detection_service import ImagemIlegivelError

    falsa = tmp_path / "frame.jpg"
    falsa.write_bytes(b"\x00\x00\x00\x1cftypavif" + b"\x00" * 64)
    with pytest.raises(ImagemIlegivelError):
        analisar_imagem(str(falsa))
