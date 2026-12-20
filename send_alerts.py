"""
Daily email alert: lists food that is expired or about to expire.

1. Set these environment variables (never put passwords inside the code!):
     ALERT_EMAIL_TO      where to send the alert (your email)
     SMTP_USER           your sending email, e.g. yourname@gmail.com
     SMTP_PASSWORD       for Gmail: an "App Password" (Google Account > Security
                         > 2-Step Verification > App passwords), NOT your login password
   Optional:
     SMTP_HOST (default smtp.gmail.com)   SMTP_PORT (default 587)

2. Test without sending anything:   python send_alerts.py --dry-run
3. Send for real:                   python send_alerts.py
4. Run it every morning automatically:
     Linux/macOS (cron):  0 8 * * *  cd /path/to/food-waste-tracker && python3 send_alerts.py
     Windows: Task Scheduler > Create Basic Task > Daily > Start a program > python send_alerts.py
"""

import os
import smtplib
import sys
from email.message import EmailMessage

from food_tracker import (
    CURRENCY,
    SOON_DAYS,
    cost_summary,
    days_left,
    get_active_items,
    label,
    suggest_recipes,
)


def build_body():
    """Return the email text, or None when nothing needs attention."""
    urgent = [i for i in get_active_items() if days_left(i["expiry_date"]) <= SOON_DAYS]
    if not urgent:
        return None

    lines = ["These items need attention:", ""]
    for item in urgent:
        lines.append(f"  - {item['name']} (x{item['quantity']}): {label(days_left(item['expiry_date']))}")

    ideas = [r for r in suggest_recipes() if r["saves"]][:3]
    if ideas:
        lines += ["", "Recipe ideas that use them up:"]
        for r in ideas:
            extra = "" if r["can_cook"] else f" (you still need: {', '.join(r['missing'])})"
            lines.append(f"  - {r['name']}{extra}")

    cost = cost_summary()
    lines += ["", f"Food wasted so far this month: {CURRENCY}{cost['wasted_month']:.2f}"]
    return "\n".join(lines)


def build_message(to_addr, from_addr, body):
    msg = EmailMessage()
    msg["Subject"] = "Food expiry alert: use these first"
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg.set_content(body)
    return msg


def main():
    dry_run = "--dry-run" in sys.argv
    body = build_body()
    if body is None:
        print("Nothing is expiring soon. No email needed.")
        return 0

    to_addr = os.environ.get("ALERT_EMAIL_TO", "you@example.com")
    user = os.environ.get("SMTP_USER", "")
    msg = build_message(to_addr, user or "tracker@example.com", body)

    if dry_run:
        print(f"To: {msg['To']}\nSubject: {msg['Subject']}\n\n{body}")
        return 0

    password = os.environ.get("SMTP_PASSWORD", "")
    if not (user and password and os.environ.get("ALERT_EMAIL_TO")):
        print("Set ALERT_EMAIL_TO, SMTP_USER and SMTP_PASSWORD first (see the top of this file).")
        return 1

    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "587"))
    try:
        if port == 465:
            # Port 465 starts encrypted straight away (SSL).
            server = smtplib.SMTP_SSL(host, port, timeout=20)
        else:
            # Port 587 starts plain, then upgrades with STARTTLS.
            server = smtplib.SMTP(host, port, timeout=20)
        with server:
            if "--debug" in sys.argv:
                server.set_debuglevel(1)  # prints the full conversation with the server
            if port != 465:
                server.starttls()
            server.login(user, password)
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        print("Gmail rejected the login. Use a 16-letter App Password, not your normal password.")
        return 1
    except (smtplib.SMTPException, OSError) as error:
        print(f"Could not send the email: {error}")
        print("Tip: try SMTP_PORT=465, another network, or run with --debug for details.")
        return 1
    print(f"Alert sent to {to_addr}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())