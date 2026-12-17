import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import current_app


class MailService:
    @classmethod
    def send_welcome_email(cls, recipient_email: str, username: str, full_name: str) -> bool:
        if not current_app.config.get('MAIL_USERNAME'):
            current_app.logger.info(
                f"[MAIL SKIPPED] SMTP no configurado. Correo omitido para {recipient_email}"
            )
            return False

        company_name = current_app.config.get('COMPANY_NAME', 'Enterprise Corp')

        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"Bienvenido a {company_name}"
            msg['From'] = current_app.config['MAIL_DEFAULT_SENDER']
            msg['To'] = recipient_email

            text_body = (
                f"¡Hola {full_name}!\n"
                f"Bienvenido a {company_name}.\n"
                f"Tu usuario asignado es: {username}"
            )
            body_html = f"""
            <html>
              <body>
                <p>¡Hola {full_name}!</p>
                <p>Bienvenido a <strong>{company_name}</strong>.</p>
                <ul>
                    <li><strong>Usuario:</strong> {username}</li>
                    <li><strong>Correo Asignado:</strong> {recipient_email}</li>
                </ul>
                <p>Gracias por unirte a nuestro equipo.</p>
              </body>
            </html>
            """

            msg.attach(MIMEText(text_body, 'plain'))
            msg.attach(MIMEText(body_html, 'html'))

            with smtplib.SMTP(
                current_app.config['MAIL_SERVER'],
                current_app.config['MAIL_PORT'],
                timeout=10,
            ) as server:
                if current_app.config.get('MAIL_USE_TLS'):
                    server.starttls()
                server.login(
                    current_app.config['MAIL_USERNAME'],
                    current_app.config['MAIL_PASSWORD'],
                )
                server.sendmail(
                    current_app.config['MAIL_DEFAULT_SENDER'],
                    [recipient_email],
                    msg.as_string(),
                )
            return True
        except Exception as exc:
            current_app.logger.error(f"Error al enviar el correo: {exc}")
            return False