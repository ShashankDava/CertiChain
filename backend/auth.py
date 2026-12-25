import hashlib
import os
import re
import secrets
import smtplib
import time
from datetime import timedelta
from email.message import EmailMessage
from functools import wraps
from flask import Blueprint, abort, current_app, g, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, set_access_cookies, unset_jwt_cookies, verify_jwt_in_request
from werkzeug.security import check_password_hash, generate_password_hash
from models import db, now, AuditLog, Institution, PasswordReset, SessionRevocation, Student, User
from app import limiter

auth = Blueprint("auth", __name__)

def fields():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        fail("Send a JSON object")
    return data

def fail(message, status=400):
    response = jsonify(message=message)
    response.status_code = status
    abort(response)

def value(data, key, maximum=160, minimum=1):
    raw = data.get(key)
    if not isinstance(raw, str):
        fail(f"Enter {key.replace('_', ' ')}")
    clean = raw.strip()
    if not minimum <= len(clean) <= maximum or any(ord(char) < 32 for char in clean):
        fail(f"Enter a valid {key.replace('_', ' ')}")
    return clean

def email_address(data):
    email = value(data, "email", 254).lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        fail("Enter a valid email address")
    return email

def password(data):
    raw = data.get("password")
    if not isinstance(raw, str) or not 12 <= len(raw) <= 128:
        fail("Use a password with 12 to 128 characters")
    return raw

def audit(action, target, actor=None):
    db.session.add(AuditLog(actor_id=actor if actor is not None else getattr(g.get("user"), "id", None),
                            action=action, target=str(target)))

def roles(*allowed):
    def decorator(fn):
        @wraps(fn)
        def secured(*args, **kwargs):
            verify_jwt_in_request()
            g.user = db.session.get(User, int(get_jwt_identity()))
            if allowed and g.user.role not in allowed:
                fail("You do not have access to this action", 403)
            return fn(*args, **kwargs)
        return secured
    return decorator

def profile(user):
    institution = user.institution
    student = Student.query.filter_by(user_id=user.id).first() if user.role == "student" else None
    return dict(id=user.id, name=user.name, email=user.email, role=user.role,
                institution=institution.name if institution else None,
                status=institution.status if institution else None, wallet=institution.wallet if institution else None,
                roll=student.roll if student else None)

@auth.post("/auth/register")
@limiter.limit("8/hour")
def register():
    data = fields()
    role = data.get("role")
    if role not in ("college", "student", "hr"):
        fail("Choose a registration role")
    user = User(name=value(data, "name"), email=email_address(data), role=role)
    if role == "student":
        fail("Ask your institution to create your student account. You can then set your password by email.", 403)
    user.password = generate_password_hash(password(data))
    if role == "college":
        user.institution = Institution(name=value(data, "institution"), university=value(data, "university"))
    db.session.add(user)
    db.session.flush()
    audit("account_registered", user.id, user.id)
    db.session.commit()
    return jsonify(profile(user)), 201

@auth.post("/auth/login")
@limiter.limit("12/minute")
def login():
    if not request.is_json:
        fail("Send a JSON object", 415)
    data = fields()
    user = User.query.filter_by(email=email_address(data)).first()
    raw = data.get("password")
    if not user or not isinstance(raw, str) or len(raw) > 128 or not check_password_hash(user.password, raw):
        fail("Email or password is incorrect", 401)
    response = jsonify(profile(user))
    set_access_cookies(response, create_access_token(identity=str(user.id), additional_claims={"version": user.version}))
    audit("signed_in", user.id, user.id)
    db.session.commit()
    return response

@auth.get("/auth/me")
@roles()
def me():
    return jsonify(profile(g.user))

@auth.post("/auth/logout")
@roles()
def logout():
    token = get_jwt()
    SessionRevocation.query.filter(SessionRevocation.expires < int(time.time())).delete()
    db.session.merge(SessionRevocation(jti=token["jti"], expires=token["exp"]))
    db.session.commit()
    response = jsonify(message="Signed out")
    unset_jwt_cookies(response)
    return response

def reset_message(address, url):
    message = EmailMessage()
    message["From"] = os.getenv("SMTP_FROM", "")
    message["To"] = address
    message["Subject"] = "Reset your CertiChain password"
    message.set_content(f"Open this link within 20 minutes to set a new password:\n{url}")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=8) as server:
        server.starttls()
        if os.getenv("SMTP_USER"):
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        server.send_message(message)

@auth.post("/auth/forgot")
@limiter.limit("5/hour")
def forgot():
    data = fields()
    user = User.query.filter_by(email=email_address(data)).first()
    if not os.getenv("SMTP_HOST") and not current_app.config["DEMO_MODE"]:
        fail("Password reset email is temporarily unavailable", 503)
    if user:
        token = secrets.token_urlsafe(32)
        PasswordReset.query.filter_by(user_id=user.id).delete()
        db.session.add(PasswordReset(digest=hashlib.sha256(token.encode()).hexdigest(),
                                     user_id=user.id, expires=now()+timedelta(minutes=20)))
        db.session.commit()
        url = f'{current_app.config["FRONTEND_URL"]}/reset?token={token}'
        if os.getenv("SMTP_HOST"):
            try:
                reset_message(user.email, url)
            except (OSError, smtplib.SMTPException, ValueError):
                current_app.logger.error("Password reset delivery failed")
        else:
            current_app.logger.warning("Local demo password reset for %s: %s", user.email, url)
    return jsonify(message="If the account exists, a reset link has been requested.")

@auth.post("/auth/reset")
@limiter.limit("10/hour")
def reset():
    data = fields()
    digest = hashlib.sha256(value(data, "token", 128).encode()).hexdigest()
    new_password = password(data)
    reset_record = db.session.get(PasswordReset, digest)
    if not reset_record or reset_record.expires < now():
        fail("Reset link is invalid or expired")
    user_id = reset_record.user_id
    if PasswordReset.query.filter_by(digest=digest).delete() != 1:
        fail("Reset link has already been used")
    user = db.session.get(User, user_id)
    user.password = generate_password_hash(new_password)
    user.version += 1
    PasswordReset.query.filter_by(user_id=user_id).delete()
    audit("password_reset", user.id, user.id)
    db.session.commit()
    return jsonify(message="Password updated. Sign in again.")
