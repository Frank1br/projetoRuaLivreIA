"""Envio de email com SMTP opcional.

Se as variáveis SMTP_HOST/PORT/USER/PASS estiverem no .env, envia via SMTP.
Caso contrário, imprime o conteúdo no log do servidor (suficiente para
demonstração e desenvolvimento local — o operador lê o código no terminal).
"""

import logging
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logger = logging.getLogger(__name__)


def _smtp_configured() -> bool:
    return all(os.getenv(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS"))


def enviar_codigo_reset(destinatario: str, codigo: str) -> None:
    """Envia o código de 6 dígitos por email (ou loga se SMTP não configurado)."""
    assunto = "RuaLivre — Código para recuperar sua senha"
    corpo_texto = (
        f"Olá,\n\nUse o código abaixo para definir uma nova senha no app RuaLivre:\n\n"
        f"    {codigo}\n\nO código é válido por 1 hora.\n\n"
        f"Se você não solicitou a recuperação, ignore esta mensagem."
    )

    if not _smtp_configured():
        logger.warning(
            "SMTP não configurado — código de reset para %s: %s",
            destinatario, codigo,
        )
        return

    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASS")
    remetente = os.getenv("SMTP_FROM", user)

    msg = MIMEMultipart()
    msg["From"] = remetente
    msg["To"] = destinatario
    msg["Subject"] = assunto
    msg.attach(MIMEText(corpo_texto, "plain"))

    try:
        with smtplib.SMTP(host, port) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        logger.info("Código de reset enviado para %s", destinatario)
    except Exception as e:
        # Não vaza o erro de SMTP para o cliente — apenas loga.
        logger.exception("Falha ao enviar email de reset: %s", e)
