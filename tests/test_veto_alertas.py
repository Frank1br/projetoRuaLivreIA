"""
Poder de veto da LPA2v sobre os alertas, a partir das imagens dos cenários.
Usa uma sessão falsa: nada é gravado em banco.
"""
from pathlib import Path

import pytest

from app.services.alert_service import criar_alerta
from app.services.detection_service import analisar_imagem

FIXTURES = Path(__file__).parent / "fixtures"


class SessaoFalsa:
    def __init__(self):
        self.gravados = []

    def query(self, *_):
        return self

    def filter(self, *_):
        return self

    def first(self):
        return None

    def add(self, obj):
        self.gravados.append(obj)

    def commit(self):
        pass

    def refresh(self, _):
        pass


def alerta_para(imagem: str, kernel: int):
    r = analisar_imagem(str(FIXTURES / imagem), kernel_gauss=kernel)
    lpa = r["analise_paraconsistente"]
    alerta = criar_alerta(
        SessaoFalsa(), 1, r["nivel"],
        estado_logico=lpa["estado_logico"],
        mu_er=lpa["evidencia_real_resultante"],
    )
    return r, alerta


def test_inconsistente_com_cobertura_alta_nao_gera_emergencia():
    r, alerta = alerta_para("cenario1_turbulencia.jpeg", 0)
    assert r["nivel"] in ("MODERADO", "SEVERO")
    assert r["analise_paraconsistente"]["estado_logico"] == "INCONSISTENTE"
    assert alerta.mensagem.startswith("DÚVIDA/ALERTA TÉCNICO: estado INCONSISTENTE (μER=0.5000)")


def test_verdadeiro_gera_emergencia():
    r, alerta = alerta_para("cenario1_turbulencia.jpeg", 15)
    assert r["analise_paraconsistente"]["estado_logico"] == "VERDADEIRO"
    assert "DÚVIDA" not in alerta.mensagem
    assert "Alagamento" in alerta.mensagem


@pytest.mark.parametrize("nivel", ["LEVE", "MODERADO", "SEVERO"])
def test_falso_veta_qualquer_nivel(nivel):
    assert criar_alerta(SessaoFalsa(), 1, nivel, estado_logico="FALSO", mu_er=0.1) is None
