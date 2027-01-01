import config
import discord
import os
from dotenv import load_dotenv

def permissionCheck(message: discord.Message, permission: str) -> bool:
    guild_perms: discord.Permissions = message.author.guild_permissions
    if getattr(guild_perms, permission, False):
        return True
    else:
        return False

def send_verification_email(receiver_email, receiver_name, verify_code, is_whitehacks=False):
    import smtplib
    import os
    from email.message import EmailMessage

    # 🔐 Brevo SMTP credentials
    SMTP_SERVER = 'smtp-relay.brevo.com'
    SMTP_PORT = 587
    SMTP_USERNAME = os.getenv("SMTP_USERNAME")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")

    # 1. Logic to switch templates and subjects
    if is_whitehacks:
        file_to_open = "email_templates/whitehacks_email.html"  # Ensure this matches your actual filename
        email_subject = "Whitehacks 2026 Discord Verification Code"
        sender_alias = f"Whitehacks Security <{config.SENDER_EMAIL}>"
    else:
        file_to_open = "email_templates/whitehats_email.html"
        email_subject = "Whitehats discord verification code"
        sender_alias = f"Whitehats Verification <{config.SENDER_EMAIL}>"

    # 2. Read the HTML file
    try:
        with open(file_to_open, "r", encoding="utf-8") as f:
            html_template = f.read()
    except FileNotFoundError:
        print(f"❌ Error: Could not find template file: {file_to_open}")
        return

    # 3. Fill the HTML
    html_filled = html_template \
        .replace("{{verification_code}}", verify_code) \
        .replace("{{username}}", receiver_name)
    
    TEXT_BODY = f'Your verification code is: {verify_code}'

    # 🧱 Build the email (FIXED: Now uses the dynamic variables)
    msg = EmailMessage()
    msg['From'] = sender_alias      # <--- Now uses the correct sender alias
    msg['To'] = receiver_email
    msg['Subject'] = email_subject  # <--- Now uses the correct subject
    
    msg.set_content(TEXT_BODY)
    msg.add_alternative(html_filled, subtype="html")

    # 🚀 Send it
    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.send_message(msg)
            print(f"✅ Email sent to {receiver_email} [Subject: {email_subject}]")
    except Exception as e:
        print(f"❌ Error sending email: {e}")
"""
Permissions in discord

1. manage_expressions
2. view_audit_log
3. view_guild_insights
4. manage_guild
5. change_nickname
6. manage_nicknames
7. kick_members
8. ban_members
9. administrator
10. create_expressions
11. moderate_members
12. create_events
13. manage_events
14. view_creator_monetization_analytics   
"""