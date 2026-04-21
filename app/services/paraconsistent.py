"""
Logica Paraconsistente Anotada de dois valores (LPA2v).

Implementacao baseada em Da Silva Filho (1999) e Da Silva Filho,
Abe, Lambert-Torres (2008). Aplicada como camada de decisao entre
a deteccao visual (YOLO) e a emissao de alertas.
"""


class ParaAnalisador:
    """
    Algoritmo Para-Analisador baseado na LPA2v.

    Referencia: Da Silva Filho, J.I. (1999) - Tese EPUSP
    """

    def __init__(self, limite_certeza=0.3, limite_contradicao=0.3):
        # Valores de controle (ajustaveis)
        self.Vscc = limite_certeza          # Superior de certeza
        self.Vicc = -limite_certeza         # Inferior de certeza
        self.Vscct = limite_contradicao     # Superior de contradicao
        self.Vicct = -limite_contradicao    # Inferior de contradicao

    def analisar(self, mu: float, lambda_: float) -> dict:
        """
        Analisa um ponto (mu, lambda) no reticulado da LPA2v.

        mu: grau de evidencia favoravel (0 a 1)
        lambda_: grau de evidencia desfavoravel (0 a 1)
        """
        # Limitar valores ao intervalo [0, 1]
        mu = max(0.0, min(1.0, mu))
        lambda_ = max(0.0, min(1.0, lambda_))

        # Graus calculados
        Gc = mu - lambda_           # Grau de Certeza
        Gct = mu + lambda_ - 1      # Grau de Contradicao

        # Classificar estado logico
        estado = self._classificar_estado(Gc, Gct)

        return {
            "mu": round(mu, 4),
            "lambda": round(lambda_, 4),
            "grau_certeza": round(Gc, 4),
            "grau_contradicao": round(Gct, 4),
            "estado_logico": estado["nome"],
            "recomendacao": estado["acao"],
        }

    def _classificar_estado(self, Gc: float, Gct: float) -> dict:
        """Classifica o estado logico baseado nos graus calculados."""

        # Estados extremos (regioes principais do reticulado)
        if Gc >= self.Vscc and abs(Gct) <= self.Vscct:
            return {
                "nome": "VERDADEIRO",
                "acao": "Alagamento confirmado com alta certeza",
            }
        if Gc <= self.Vicc and abs(Gct) <= self.Vscct:
            return {
                "nome": "FALSO",
                "acao": "Sem alagamento com alta certeza",
            }
        if abs(Gc) <= self.Vscc and Gct >= self.Vscct:
            return {
                "nome": "INCONSISTENTE",
                "acao": "Evidencias contraditorias - verificacao necessaria",
            }
        if abs(Gc) <= self.Vscc and Gct <= self.Vicct:
            return {
                "nome": "PARACOMPLETO",
                "acao": "Evidencias insuficientes - ativar sensores adicionais",
            }

        # Estados intermediarios (transicoes)
        if Gc > 0 and Gct > 0:
            return {
                "nome": "QUASE_VERDADEIRO_INCONSISTENTE",
                "acao": "Provavel alagamento mas ha contradicao",
            }
        if Gc > 0 and Gct < 0:
            return {
                "nome": "QUASE_VERDADEIRO_PARACOMPLETO",
                "acao": "Provavel alagamento mas faltam evidencias",
            }
        if Gc < 0 and Gct > 0:
            return {
                "nome": "QUASE_FALSO_INCONSISTENTE",
                "acao": "Provavelmente sem alagamento mas ha contradicao",
            }
        if Gc < 0 and Gct < 0:
            return {
                "nome": "QUASE_FALSO_PARACOMPLETO",
                "acao": "Provavelmente sem alagamento mas faltam dados",
            }

        return {
            "nome": "INDETERMINADO",
            "acao": "Analisar manualmente",
        }


class MonitorAlagamentoParaconsistente:
    """
    Combina multiplas fontes de evidencia usando LPA2v para
    tomar decisao sobre alagamento no sistema RuaLivreIA.

    Fontes:
    - Evidencia visual (YOLO): peso 0.50
    - Evidencia historica (BD): peso 0.25
    - Evidencia de confianca (modelo): peso 0.25
    """

    def __init__(self):
        self.para = ParaAnalisador(limite_certeza=0.3, limite_contradicao=0.3)

    def calcular_evidencia_visual(self, coverage_percent: float, confidence: float):
        """
        Evidencia da IA (visao computacional).
        Quanto maior a cobertura e a confianca, maior mu.
        """
        # Normalizar cobertura para [0, 1] e amplificar pela confianca
        mu = min(1.0, (coverage_percent / 100) * confidence * 1.5)
        lambda_ = max(0.0, (1.0 - coverage_percent / 100) * confidence)
        return mu, lambda_

    def calcular_evidencia_historica(self, total_ocorrencias: int, dias: int = 30):
        """
        Evidencia baseada no historico da camera.
        Cameras que alagam com frequencia tem mu alto.
        """
        if dias <= 0:
            return 0.5, 0.5

        frequencia = min(1.0, total_ocorrencias / (dias * 0.5))
        mu = frequencia
        lambda_ = 1.0 - frequencia
        return mu, lambda_

    def calcular_evidencia_confianca_modelo(self, confidence: float):
        """
        Evidencia da confianca do modelo.
        Confianca alta = evidencia forte (certeza maior).
        Confianca baixa = evidencia fraca (estado paracompleto).
        """
        mu = confidence
        lambda_ = 1.0 - confidence
        return mu, lambda_

    def analisar_ponto(
        self,
        coverage_percent: float,
        confidence: float,
        total_ocorrencias: int = 0,
        dias_historico: int = 30,
    ) -> dict:
        """
        Analise paraconsistente combinando as 3 fontes de evidencia
        com seus respectivos pesos.
        """
        # Calcular evidencias de cada fonte
        ev_visual = self.calcular_evidencia_visual(coverage_percent, confidence)
        ev_historica = self.calcular_evidencia_historica(total_ocorrencias, dias_historico)
        ev_confianca = self.calcular_evidencia_confianca_modelo(confidence)

        # Pesos da combinacao
        pesos = [0.50, 0.25, 0.25]
        evidencias = [ev_visual, ev_historica, ev_confianca]

        # Combinacao ponderada
        mu_final = sum(p * e[0] for p, e in zip(pesos, evidencias))
        lambda_final = sum(p * e[1] for p, e in zip(pesos, evidencias))

        # Analise paraconsistente
        resultado = self.para.analisar(mu_final, lambda_final)

        # Adicionar detalhes das evidencias para transparencia
        resultado["evidencias"] = {
            "visual": {
                "mu": round(ev_visual[0], 4),
                "lambda": round(ev_visual[1], 4),
                "peso": 0.50,
            },
            "historica": {
                "mu": round(ev_historica[0], 4),
                "lambda": round(ev_historica[1], 4),
                "peso": 0.25,
            },
            "confianca_modelo": {
                "mu": round(ev_confianca[0], 4),
                "lambda": round(ev_confianca[1], 4),
                "peso": 0.25,
            },
        }

        return resultado