import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import current_app

class MailService:
    @classmethod
    def send_welcome_email(cls, recipient_email, username, full_name):
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = "Bienvenido a Grupo Loscar"
            msg['From'] = current_app.config['MAIL_DEFAULT_SENDER']
            msg['To'] = recipient_email

            # Cuerpo del mensaje en texto plano
            text_body = f"¡Hola {full_name}! Bienvenido a Grupo Loscar, {username}."

            # Cuerpo del mensaje en HTML
            body_html = f"""
            <html>
              <body>
                <p>¡Hola {full_name}!</p>
                <p>Bienvenido a Grupo Loscar, {username}.</p>
                <ul>
                    <li><strong>Usuario:</strong> {username}</li>
                    <li><strong>Correo Asignado:</strong> {recipient_email}</li>
                </ul>
                <p>Gracias por unirte a nuestro equipo.</p>
              </body>
            </html>
            """
            
            # Adjuntar los cuerpos del mensaje
            msg.attach(MIMEText(text_body, 'plain'))
            msg.attach(MIMEText(body_html, 'html'))

            # Enviar el correo
            server = smtplib.SMTP(
                current_app.config['MAIL_SERVER'], 
                current_app.config['MAIL_PORT']
            )
            if current_app.config['MAIL_USE_TLS']:
                server.starttls()
                
            if current_app.config['MAIL_USERNAME']:
                server.login(
                    current_app.config['MAIL_USERNAME'], 
                    current_app.config['MAIL_PASSWORD']
                )
                
            server.sendmail(
                current_app.config['MAIL_DEFAULT_SENDER'],
                [recipient_email],
                msg.as_string()
            )
            server.quit()
            return True
        except Exception as e:
            current_app.logger.error(f"Error al enviar el correo: {str(e)}")
            return False