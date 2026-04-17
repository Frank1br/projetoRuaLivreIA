from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.models import Camera, DeteccaoIA


def validar_camera_existe(db: Session, camera_id: int) -> Camera:
    camera = db.query(Camera).filter_by(id=camera_id).first()
    if not camera:
        raise HTTPException(404, f"Camera {camera_id} nao encontrada")
    if camera.status != "ativo":
        raise HTTPException(400, f"Camera {camera_id} esta inativa")
    return camera


def validar_consistencia_alagamento(db: Session, camera_id: int, deteccao_id: int):
    deteccao = db.query(DeteccaoIA).filter_by(id=deteccao_id).first()
    if not deteccao:
        raise HTTPException(404, f"Deteccao {deteccao_id} nao encontrada")
    if deteccao.camera_id != camera_id:
        raise HTTPException(400, "Inconsistencia: camera_id nao corresponde a deteccao")
    return deteccao