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

# Galeria de avatares padrão: qualquer imagem solta em static/avatars/.
# Para trocar/adicionar, basta colocar arquivos PNG/JPG nessa pasta —
# nenhuma alteração de código é necessária.
AVATAR_DIR = Path("static/avatars")
AVATAR_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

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
    """Lista os avatares padrão lendo a pasta static/avatars/.
    A subpasta users/ (uploads) é ignorada por glob('*') + is_file()."""
    arquivos = sorted(
        p for p in AVATAR_DIR.glob("*")
        if p.is_file() and p.suffix.lower() in AVATAR_EXTS
    )
    return [
        AvatarPadrao(
            id=p.stem,
            nome=p.stem.replace("_", " ").capitalize(),
            url=_abs_url(request, f"static/avatars/{p.name}"),
        )
        for p in arquivos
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
