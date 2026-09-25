"""
Lógica Paraconsistente Anotada de dois valores (LPA2v).
Implementação baseada no Nó de Análise Paraconsistente (NAP)
utilizando dois especialistas: IA (YOLO) e Visão Clássica (OpenCV).
"""
import math


class ParaAnalisador:
    def __init__(self, limite_certeza=0.3, limite_contradicao=0.3):
        self.Vscc = limite_certeza
        self.Vicc = -limite_certeza
        self.Vscct = limite_contradicao
        self.Vicct = -limite_contradicao

    def analisar(self, mu: float, lambda_: float) -> dict:
        # 1. Garantir que as entradas estejam no intervalo [0, 1]
        mu = max(0.0, min(1.0, mu))
        lambda_ = max(0.0, min(1.0, lambda_))

        # 2. Cálculos fundamentais da LPA2v[cite: 5, 14]
        Gc = mu - lambda_           # Grau de Certeza
        Gct = mu + lambda_ - 1      # Grau de Contradição

        # 3. ParaExtrctr: extrai os efeitos da contradição
        d, GcR = self._extrair_contradicao(Gc, Gct)

        # 4. Grau de Evidência Real Resultante[cite: 5, 16]
        mu_er = (GcR + 1) / 2

        # 5. Classificar estado lógico (usa Gc e Gct brutos)
        estado = self._classificar_estado(Gc, Gct)

        return {
            "mu": round(mu, 4),
            "lambda": round(lambda_, 4),
            "grau_certeza": round(Gc, 4),
            "grau_contradicao": round(Gct, 4),
            "distancia_logica": round(d, 4),
            "grau_certeza_real": round(GcR, 4),
            "evidencia_real_resultante": round(mu_er, 4),
            "estado_logico": estado["nome"],
            "recomendacao": estado["acao"],
        }

    def _extrair_contradicao(self, Gc: float, Gct: float) -> tuple[float, float]:
        """
        Algoritmo ParaExtrctr: calcula a distância lógica d ao ponto de
        certeza máxima e o Grau de Certeza Real (GcR).
        Retorna (d, GcR).
        """
        d = math.sqrt((1 - abs(Gc)) ** 2 + Gct ** 2)

        if d >= 1 or Gc == 0:
            GcR = 0.0  # contradição anula a certeza
        elif Gc > 0:
            GcR = 1 - d
        else:
            GcR = d - 1

        return d, GcR

    def _classificar_estado(self, Gc: float, Gct: float) -> dict:
        """Classifica o estado lógico baseado nos limites do reticulado."""
        if Gc >= self.Vscc and abs(Gct) <= self.Vscct:
            return {"nome": "VERDADEIRO", "acao": "Alagamento validado pelos 2 algoritmos."}
        if Gc <= self.Vicc and abs(Gct) <= self.Vscct:
            return {"nome": "FALSO", "acao": "Ausência de alagamento confirmada."}
        if abs(Gc) <= self.Vscc and Gct >= self.Vscct:
            return {"nome": "INCONSISTENTE", "acao": "ALERTA: Especialistas discordam. Revisão manual necessária."}
        if abs(Gc) <= self.Vscc and Gct <= self.Vicct:
            return {"nome": "PARACOMPLETO", "acao": "Evidências insuficientes."}
        
        return {"nome": "INDETERMINADO", "acao": "Transição de estados lógicos."}


class MonitorAlagamentoParaconsistente:
    """
    Monitor atualizado para a tese:
    Especialista 1 (YOLO): Retorna Evidência Favorável (mu)
    Especialista 2 (OpenCV): Retorna Evidência Desfavorável (lambda)
    """
    def __init__(self):
        self.para = ParaAnalisador()

    def analisar_ponto(self, mu_yolo: float, lambda_opencv: float) -> dict:
        resultado = self.para.analisar(mu_yolo, lambda_opencv)
        resultado["fontes_especialistas"] = {
            "yolo_mu_favoravel": round(mu_yolo, 4),
            "opencv_lambda_desfavoravel": round(lambda_opencv, 4)
        }
        return resultado