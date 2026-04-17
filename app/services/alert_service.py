import logging
from sqlalchemy.orm import Session
from app.models import Alerta, NivelRisco

logger = logging.getLogger(__name__)


def criar_alerta(db: Session, alagamento_id: int, nivel: str) -> Alerta | None:
    if nivel in ("SEM_ALAGAMENTO", "LEVE"):
        return None

    risco = db.query(NivelRisco).filter(
        NivelRisco.descricao.ilike(f"%{nivel}%")
    ).first()

    mensagens = {
        "MODERADO": "Alagamento moderado detectado. Via com trafego comprometido.",
        "SEVERO": "ATENCAO: Alagamento severo detectado! Via intransitavel.",
    }

    alerta = Alerta(
        alagamento_id=alagamento_id,
        nivel_risco_id=risco.id if risco else None,
        mensagem=mensagens.get(nivel, f"Alagamento detectado: {nivel}"),
        enviado=False,
    )
    db.add(alerta)
    db.commit()
    db.refresh(alerta)

    logger.warning(f"ALERTA criado: alagamento={alagamento_id}, nivel={nivel}")
    return alerta