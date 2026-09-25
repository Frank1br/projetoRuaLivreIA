import logging
from sqlalchemy.orm import Session
from app.models import Alerta, NivelRisco

logger = logging.getLogger(__name__)

# Estados da LPA2v em que o sistema retém o alerta de emergência e pede auditoria humana
ESTADOS_DUVIDA = ("INCONSISTENTE", "PARACOMPLETO", "INDETERMINADO")


def criar_alerta(
    db: Session,
    alagamento_id: int,
    nivel: str,
    estado_logico: str,
    mu_er: float,
) -> Alerta | None:
    """
    Cria o alerta de um alagamento respeitando o veto da LPA2v:
    só o estado VERDADEIRO gera alerta de emergência; estados de dúvida
    geram um alerta técnico para auditoria humana; FALSO não gera alerta.
    """
    if estado_logico == "FALSO":
        return None

    if estado_logico in ESTADOS_DUVIDA:
        mensagem = (
            f"DÚVIDA/ALERTA TÉCNICO: estado {estado_logico} (μER={mu_er:.4f}). "
            f"Requer verificação humana."
        )
    else:
        if nivel in ("SEM_ALAGAMENTO", "LEVE"):
            return None
        mensagens = {
            "MODERADO": "Alagamento moderado detectado. Via com trafego comprometido.",
            "SEVERO": "ATENCAO: Alagamento severo detectado! Via intransitavel.",
        }
        mensagem = mensagens.get(nivel, f"Alagamento detectado: {nivel}")

    risco = db.query(NivelRisco).filter(
        NivelRisco.descricao.ilike(f"%{nivel}%")
    ).first()

    alerta = Alerta(
        alagamento_id=alagamento_id,
        nivel_risco_id=risco.id if risco else None,
        mensagem=mensagem,
        enviado=False,
    )
    db.add(alerta)
    db.commit()
    db.refresh(alerta)

    logger.warning(
        f"ALERTA criado: alagamento={alagamento_id}, nivel={nivel}, estado={estado_logico}"
    )
    return alerta
