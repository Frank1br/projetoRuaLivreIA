"""Endpoints relacionados ao perfil do usuário: avatares padrão e upload."""

import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models import Usuario
from app.schemas import AvatarPadrao, UsuarioResponse

router = APIRouter(tags=["Perfil"])

# Avatares padrão servidos como SVG. Edite/adicione arquivos em static/avatars/
# para mudar a galeria.
_AVATARES_PADRAO = [
    ("azul", "Indigo", "static/avatars/azul.svg"),
    ("laranja", "Laranja", "static/avatars/laranja.svg"),
    ("verde", "Verde", "static/avatars/verde.svg"),
]

UPLOAD_DIR = Path("static/avatars/users")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_AVATAR_BYTES = 2 * 1024 * 1024
ALLOWED_AVATAR_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


def _abs_url(request: Request, path: str) -> str:
    return str(request.base_url).rstrip("/") + "/" + path.lstrip("/")


@router.get("/avatars/padroes", response_model=List[AvatarPadrao])
def listar_avatares_padrao(
    request: Request,
    user: Usuario = Depends(get_current_user),
):
    return [
        AvatarPadrao(id=aid, nome=nome, url=_abs_url(request, path))
        for aid, nome, path in _AVATARES_PADRAO
    ]


@router.post("/auth/me/avatar", response_model=UsuarioResponse)
async def upload_avatar(
    request: Request,
    foto: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    if foto.content_type not in ALLOWED_AVATAR_TYPES:
        raise HTTPException(400, f"Tipo de arquivo não suportado: {foto.content_type}")

    conteudo = await foto.read()
    if len(conteudo) == 0:
        raise HTTPException(400, "Arquivo vazio")
    if len(conteudo) > MAX_AVATAR_BYTES:
        raise HTTPException(413, "Imagem excede 2 MB")

    ext = ".jpg"
    if foto.content_type == "image/png":
        ext = ".png"
    elif foto.content_type == "image/webp":
        ext = ".webp"

    nome_arquivo = f"{user.id}_{uuid.uuid4().hex}{ext}"
    destino = UPLOAD_DIR / nome_arquivo
    with open(destino, "wb") as fh:
        fh.write(conteudo)

    user.avatar_url = _abs_url(request, f"static/avatars/users/{nome_arquivo}")
    db.commit()
    db.refresh(user)
    return user
