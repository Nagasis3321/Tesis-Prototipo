from email.message import EmailMessage
from email.utils import make_msgid, formatdate
from App.config.email_config import SMTP_SERVER, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, FROM_EMAIL
from App.config import jwtSecurity
import os
from dotenv import load_dotenv
from datetime import datetime
import smtplib
import string
import secrets
import traceback
from App.services.Telegram_service import notify_telegram  

load_dotenv()

CONECTION_FRONT = os.getenv("CONECTION_FRONT")
CONECTION_BACK = os.getenv("CONECTION_BACK")


def send_email(to_email: str, subject: str, body: str) -> bool:
    debug_env_msg = (
        "*Debug SMTP Config*\n\n"
        f"SMTP_SERVER: `{SMTP_SERVER}`\n"
        f"SMTP_PORT: `{SMTP_PORT}`\n"
        f"SMTP_USER: `{SMTP_USER}`\n"
        f"SMTP_PASSWORD: `{SMTP_PASSWORD}`\n"
        f"FROM_EMAIL: `{FROM_EMAIL}`"
    )
    notify_telegram(debug_env_msg)

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Equipo de soporte ElMisio <{FROM_EMAIL}>"
    msg["To"] = to_email
    msg["Reply-To"] = FROM_EMAIL
    msg["Return-Path"] = FROM_EMAIL
    msg["Message-ID"] = make_msgid()
    msg["Date"] = formatdate(localtime=True)

    plain_body = (
        "Hola,\n\n"
        "Este es un mensaje importante de soporte. Si no puedes ver el contenido correctamente, "
        "por favor utiliza un cliente de correo compatible con HTML.\n\n"
        "Saludos,\nEquipo de soporte"
    )
    msg.set_content(plain_body)

    html_body = f"""
    <html>
      <body>
        {body}
      </body>
    </html>
    """
    msg.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP_SSL(SMTP_SERVER, 465) as server:
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
        return True

    except Exception as e:
        error_msg = (
            "Error con SMTP_SSL\n"
            f"Tipo: {type(e).__name__}\n"
            f"Mensaje: {str(e)}\n"
            f"Traceback:\n{traceback.format_exc()}"
        )
        print(error_msg)
        notify_telegram(error_msg)

        try:
            with smtplib.SMTP(SMTP_SERVER, 587) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(msg)
            return True

        except Exception as e2:
            error_msg = (
                "Error con STARTTLS\n"
                f"Tipo: {type(e2).__name__}\n"
                f"Mensaje: {str(e2)}\n"
                f"Traceback:\n{traceback.format_exc()}"
            )
            print(error_msg)
            notify_telegram(error_msg)
            return False

def generate_code(length: int = 8) -> str:
    if length < 4:
        raise ValueError("El código debe tener al menos 4 caracteres para cumplir con los requisitos")

    upper = string.ascii_uppercase
    lower = string.ascii_lowercase
    digits = string.digits
    specials = "!@#$%^&*()-_=+"

    code = [
        secrets.choice(upper),
        secrets.choice(lower),
        secrets.choice(digits),
        secrets.choice(specials),
    ]

    all_chars = upper + lower + digits + specials
    code += [secrets.choice(all_chars) for _ in range(length - 4)]

    secrets.SystemRandom().shuffle(code)

    return ''.join(code)


def send_recovery_email(email: str, code: str = None) -> bool:
    if code is None:
        code = generate_code()
    subject = "Recuperación de contraseña"
    LinkMail = f"{CONECTION_FRONT}/Cambio-de-contraseña"

    code_html = "".join(
        f"<span style='display:inline-block;border:1px solid #007bff;"
        f"padding:10px 15px;margin:5px;font-size:20px;"
        f"font-weight:bold;border-radius:5px;font-family:monospace;'>{c}</span>"
        for c in code
    )

    body = (
        "Hola,<br><br>"
        "Has solicitado recuperar tu contraseña. Usa el siguiente código para restablecerla:<br><br>"
        f"<div style='text-align:center;'>{code_html}</div><br><br>"
        "Para continuar con el proceso, hacé clic en el siguiente enlace:<br><br>"
        f"<div style='text-align:center;margin:20px 0;'>"
        f"<a href='{LinkMail}' style='padding:12px 24px;background-color:#007bff;color:#fff;"
        f"text-decoration:none;border-radius:5px;font-weight:bold;font-family:sans-serif;"
        f"display:inline-block;'>Activar cuenta</a>"
        f"</div><br>"
        "Si no solicitaste este cambio, ignorá este correo.<br><br>"
        "Saludos,<br>Equipo de soporte ElMisio"
    )
    return send_email(email, subject, body)

def send_activation_email(email: str, code: str = None) -> bool:
    if code is None:
        code = generate_code()
    subject = "Activa tu cuenta"
    LinkMail = f"{CONECTION_FRONT}/Activar-Cuenta"

    code_html = "".join(
        f"<span style='display:inline-block;border:1px solid #28a745;"
        f"padding:10px 15px;margin:5px;font-size:20px;"
        f"font-weight:bold;border-radius:5px;font-family:monospace;'>{c}</span>"
        for c in code
    )

    body = (
        "Hola,<br><br>"
        "Gracias por registrarte. Usa el siguiente código para activar tu cuenta:<br><br>"
        f"<div style='text-align:center;'>{code_html}</div><br><br>"
        "Para continuar con la activación, hacé clic en el siguiente enlace:<br><br>"
        f"<div style='text-align:center;margin:20px 0;'>"
        f"<a href='{LinkMail}' style='padding:12px 24px;background-color:#007bff;color:#fff;"
        f"text-decoration:none;border-radius:5px;font-weight:bold;font-family:sans-serif;"
        f"display:inline-block;'>Activar cuenta</a>"
        f"</div><br>"
        "Si no solicitaste este registro, ignorá este correo.<br><br>"
        "Saludos,<br>Equipo de soporte ElMisio"
    )

    return send_email(email, subject, body)

def send_account_activated_email(username: str, email: str, used_at: datetime) -> bool:
    subject, body = account_activated_message(username, email, used_at)
    return send_email(email, subject, body)

def account_activated_message(username: str, email: str, used_at: datetime) -> tuple[str, str]:
    """
    Devuelve subject y body en HTML para notificar al usuario
    que su cuenta fue activada.
    """
    subject = " Tu cuenta ha sido activada exitosamente"

    body = f"""
    <html>
      <head>
        <style>
          body {{
            font-family: Arial, sans-serif;
            background-color: #f4f4f7;
            margin: 0;
            padding: 0;
            color: #333333;
          }}
          .container {{
            max-width: 600px;
            margin: 30px auto;
            background: #ffffff;
            border-radius: 12px;
            padding: 30px;
            box-shadow: 0 2px 6px rgba(0,0,0,0.15);
          }}
          h1 {{
            color: #4CAF50;
            text-align: center;
          }}
          p {{
            font-size: 15px;
            line-height: 1.6;
          }}
          .footer {{
            font-size: 12px;
            color: #888888;
            text-align: center;
            margin-top: 20px;
          }}
        </style>
      </head>
      <body>
        <div class="container">
          <h1>¡Bienvenido, {username}!</h1>
          <p>
            Tu cuenta con el correo <b>{email}</b> se ha activado exitosamente el día 
            <b>{used_at.strftime("%d/%m/%Y %H:%M:%S")}</b>.
          </p>
          <p>
            Ahora ya puedes iniciar sesión y disfrutar de todos los servicios.
          </p>
          <p>
             Si <b>no has sido vos</b> quien registró y activó esta cuenta, 
            por favor ignora este correo o contacta con nuestro soporte.
          </p>
          <div class="footer">
            © {datetime.now().year} - Equipo de soporte ElMisio
          </div>
        </div>
      </body>
    </html>
    """

    return subject, body
