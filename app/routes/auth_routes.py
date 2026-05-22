import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import PasswordResetToken, Usuario
from app.schemas import (
    ChangePasswordRequest, ForgotPasswordRequest, LoginRequest, PromocaoUsuario,
    ResetPasswordRequest, TokenResponse, UpdatePerfilRequest, UsuarioCreate,
    UsuarioResponse,
)
from app.auth.jwt_handler import hash_password, verify_password, create_access_token
from app.auth.dependencies import get_current_user, require_admin
from app.limiter import limiter
from app.services.email_service import enviar_codigo_reset

router = APIRouter(prefix="/auth", tags=["Autenticacao"])


@router.post("/register", response_model=UsuarioResponse, status_code=201)
@limiter.limit("10/minute")
def register(request: Request, dados: UsuarioCreate, db: Session = Depends(get_db)):
    existente = db.query(Usuario).filter_by(email=dados.email).first()
    if existente:
        raise HTTPException(400, "Email ja cadastrado")

    usuario = Usuario(
        nome=dados.nome,
        email=dados.email,
        senha_hash=hash_password(dados.senha),
        nivel_acesso="usuario",
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
def login(request: Request, dados: LoginRequest, db: Session = Depends(get_db)):
    usuario = db.query(Usuario).filter_by(email=dados.email).first()

    if not usuario or not verify_password(dados.senha, usuario.senha_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email ou senha incorretos")

    if usuario.status != "ativo":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuario inativo")

    token = create_access_token(data={"sub": usuario.email})
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UsuarioResponse)
def get_me(user: Usuario = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UsuarioResponse)
def atualizar_perfil(
    dados: UpdatePerfilRequest,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    if dados.nome is not None:
        user.nome = dados.nome.strip()
    if dados.avatar_url is not None:
        user.avatar_url = dados.avatar_url.strip() or None
    db.commit()
    db.refresh(user)
    return user


@router.post("/me/change-password", status_code=204)
def trocar_senha(
    dados: ChangePasswordRequest,
    db: Session = Depends(get_db),
    user: Usuario = Depends(get_current_user),
):
    if not verify_password(dados.senha_atual, user.senha_hash):
        raise HTTPException(401, "Senha atual incorreta")
    user.senha_hash = hash_password(dados.nova_senha)
    db.commit()
    return None


# ── Recuperação de senha ───────────────────────────────────────────────────

@router.post("/forgot-password", status_code=202)
@limiter.limit("5/hour")
def esqueci_senha(
    request: Request,
    dados: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    """Gera um código de 6 dígitos e envia por email (ou loga em dev).
    Sempre responde 202 — não revela se o email existe (anti-enumeration)."""
    usuario = db.query(Usuario).filter_by(email=dados.email).first()
    if usuario:
        # Invalida códigos anteriores ativos
        db.query(PasswordResetToken).filter(
            PasswordResetToken.usuario_id == usuario.id,
            PasswordResetToken.usado_em.is_(None),
        ).update({"usado_em": datetime.utcnow()})

        codigo = f"{secrets.randbelow(1_000_000):06d}"
        token = PasswordResetToken(
            usuario_id=usuario.id,
            codigo=codigo,
            expira_em=datetime.utcnow() + timedelta(hours=1),
        )
        db.add(token)
        db.commit()
        enviar_codigo_reset(usuario.email, codigo)
    return {"message": "Se este email estiver cadastrado, você receberá um código."}


@router.post("/reset-password", status_code=204)
@limiter.limit("10/hour")
def resetar_senha(
    request: Request,
    dados: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    usuario = db.query(Usuario).filter_by(email=dados.email).first()
    if not usuario:
        raise HTTPException(400, "Código inválido ou expirado")

    token = (
        db.query(PasswordResetToken)
        .filter_by(usuario_id=usuario.id, codigo=dados.codigo, usado_em=None)
        .order_by(PasswordResetToken.criado_em.desc())
        .first()
    )
    if not token or token.expira_em < datetime.utcnow():
        raise HTTPException(400, "Código inválido ou expirado")

    # A nova senha não pode ser igual à atual. Senhas são hash bcrypt —
    # não dá para "ler" a antiga, mas dá para verificar se a nova bate.
    if verify_password(dados.nova_senha, usuario.senha_hash):
        raise HTTPException(400, "A nova senha não pode ser igual à senha atual")

    usuario.senha_hash = hash_password(dados.nova_senha)
    token.usado_em = datetime.utcnow()
    db.commit()
    return None


@router.get("/users", response_model=list[UsuarioResponse])
def listar_usuarios(db: Session = Depends(get_db), user=Depends(require_admin)):
    """Lista todos os usuarios. Requer admin."""
    return db.query(Usuario).order_by(Usuario.id).all()


@router.patch("/users/{usuario_id}/nivel-acesso", response_model=UsuarioResponse)
def promover_usuario(
    usuario_id: int,
    dados: PromocaoUsuario,
    db: Session = Depends(get_db),
    user=Depends(require_admin),
):
    """Promove ou rebaixa o nivel de acesso de um usuario. Requer admin."""
    usuario = db.query(Usuario).filter_by(id=usuario_id).first()
    if not usuario:
        raise HTTPException(404, "Usuario nao encontrado")
    if usuario.id == user.id:
        raise HTTPException(400, "Voce nao pode alterar seu proprio nivel de acesso")

    usuario.nivel_acesso = dados.nivel_acesso
    db.commit()
    db.refresh(usuario)
    return usuario
