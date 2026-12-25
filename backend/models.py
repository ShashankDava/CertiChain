from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.dialects.mysql import MEDIUMBLOB

db = SQLAlchemy()

def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Institution(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    university = db.Column(db.String(160), nullable=False)
    status = db.Column(db.String(20), default="pending", nullable=False)
    wallet = db.Column(db.String(42), unique=True)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(16), nullable=False)
    institution_id = db.Column(db.ForeignKey("institution.id"))
    version = db.Column(db.Integer, default=0, nullable=False)
    institution = db.relationship(Institution)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), unique=True, nullable=False)
    institution_id = db.Column(db.ForeignKey("institution.id"), nullable=False)
    roll = db.Column(db.String(60), nullable=False)
    user = db.relationship(User)
    __table_args__ = (db.UniqueConstraint("institution_id", "roll", name="uq_student_roll"),)

class Certificate(db.Model):
    id = db.Column(db.String(66), primary_key=True)
    student_id = db.Column(db.ForeignKey("student.id"), nullable=False)
    institution_id = db.Column(db.ForeignKey("institution.id"), nullable=False)
    institution_name = db.Column(db.String(160), nullable=False)
    issuer = db.Column(db.String(42), nullable=False)
    course = db.Column(db.String(120), nullable=False)
    branch = db.Column(db.String(120), nullable=False)
    cgpa = db.Column(db.Numeric(4, 2), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    digest = db.Column(db.String(66), unique=True, nullable=False)
    pdf = db.Column(db.LargeBinary().with_variant(MEDIUMBLOB(), "mysql"), nullable=False)
    issued_at = db.Column(db.DateTime)
    issue_tx = db.Column(db.String(66), unique=True)
    revoke_tx = db.Column(db.String(66), unique=True)
    student = db.relationship(Student)

class Transaction(db.Model):
    hash = db.Column(db.String(66), primary_key=True)
    action = db.Column(db.String(24), nullable=False)
    certificate_id = db.Column(db.ForeignKey("certificate.id"))
    institution_id = db.Column(db.ForeignKey("institution.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=now, nullable=False)

class RevocationLog(db.Model):
    certificate_id = db.Column(db.ForeignKey("certificate.id"), primary_key=True)
    tx = db.Column(db.ForeignKey("transaction.hash"), nullable=False)
    created_at = db.Column(db.DateTime, default=now, nullable=False)

class VerificationLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    certificate_id = db.Column(db.ForeignKey("certificate.id"))
    status = db.Column(db.String(24), nullable=False)
    method = db.Column(db.String(8), nullable=False)
    created_at = db.Column(db.DateTime, default=now, nullable=False)

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.ForeignKey("user.id"))
    action = db.Column(db.String(60), nullable=False)
    target = db.Column(db.String(80), nullable=False)
    created_at = db.Column(db.DateTime, default=now, nullable=False)

class SessionRevocation(db.Model):
    jti = db.Column(db.String(36), primary_key=True)
    expires = db.Column(db.Integer, nullable=False)

class WalletChallenge(db.Model):
    user_id = db.Column(db.ForeignKey("user.id"), primary_key=True)
    message = db.Column(db.String(500), nullable=False)
    expires = db.Column(db.DateTime, nullable=False)

class PasswordReset(db.Model):
    digest = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False)
    expires = db.Column(db.DateTime, nullable=False)
