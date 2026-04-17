from ultralytics import YOLO
from app.config import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()

_model = None


def get_model() -> YOLO:
    global _model
    if _model is None:
        logger.info(f"Carregando modelo: {settings.model_path}")
        _model = YOLO(settings.model_path)
        logger.info("Modelo carregado com sucesso")
    return _model


def predict(image_path: str):
    model = get_model()
    results = model.predict(
        source=image_path,
        conf=settings.confidence_threshold,
        save=False,
        verbose=False
    )
    return results