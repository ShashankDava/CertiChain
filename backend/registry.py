import csv
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
from zipfile import BadZipFile, ZipFile
from eth_account import Account
from eth_account.messages import encode_defunct
from eth_keys.exceptions import BadSignature
from flask import Blueprint, current_app, g, jsonify, request, send_file
from openpyxl import load_workbook
from sqlalchemy import func
from web3 import Web3
from werkzeug.security import generate_password_hash
from app import limiter
from auth import audit, email_address, fail, fields, password, roles, value
from chain import ChainUnavailable, connected, events, record
from models import db, now, AuditLog, Certificate, Institution, RevocationLog, Student, Transaction, User, VerificationLog, WalletChallenge
from pdf_certificate import qr_image, render, verification_url

registry = Blueprint("registry", __name__)
ID = re.compile(r"0x[a-fA-F0-9]{64}")
ZERO = "0x" + "0"*40
RESULTS = {
    "active": "Genuine and Active Certificate",
    "record_active": "Active Certificate Record",
    "mismatch": "Modified Document / Hash Mismatch",
    "revoked": "Revoked Certificate",
    "missing": "Certificate Not Found",
    "issuer": "Unrecognized Issuer",
    "unavailable": "Verification Temporarily Unavailable",
}

def utc(date):
    return date.isoformat(timespec="seconds")+"Z" if date else None

def institution_json(item):
    return dict(id=item.id, name=item.name, university=item.university, status=item.status, wallet=item.wallet)

def student_json(item):
    return dict(id=item.id, name=item.user.name, email=item.user.email, roll=item.roll, institutionId=item.institution_id)

def certificate_json(item):
    return dict(id=item.id, student=item.student.user.name, institution=item.institution_name,
                course=item.course, branch=item.branch, cgpa=float(item.cgpa), year=item.year,
                date=utc(item.issued_at), issueTx=item.issue_tx, revokeTx=item.revoke_tx,
                issuer=item.issuer, digest=item.digest, url=verification_url(item.id),
                status="revoked" if item.revoke_tx else "issued" if item.issue_tx else "pending")

def add_tx(tx, action, institution_id, certificate_id=None):
    db.session.merge(Transaction(hash=tx, action=action, institution_id=institution_id, certificate_id=certificate_id))

def issuer_only():
    institution = g.user.institution
    if institution.status != "active" or not institution.wallet:
        fail("Institution approval and wallet authorization are required", 403)
    return institution

@registry.get("/chain")
@roles()
def chain_config():
    config, _, _ = connected()
    return jsonify(config)

@registry.post("/wallet/challenge")
@roles("college")
def challenge():
    institution = g.user.institution
    if institution.wallet or institution.status in ("active", "suspended"):
        fail("This institution already has an assigned wallet", 409)
    wallet = value(fields(), "wallet", 42)
    if not Web3.is_address(wallet) or wallet.lower() == ZERO:
        fail("Enter a valid Ethereum wallet")
    message = (f'CertiChain wallet ownership\nSite: {current_app.config["FRONTEND_URL"]}\n'
               f'Institution: {institution.id}\nWallet: {wallet.lower()}\nNonce: {secrets.token_hex(24)}')
    db.session.merge(WalletChallenge(user_id=g.user.id, message=message, expires=now()+timedelta(minutes=5)))
    db.session.commit()
    return jsonify(message=message)

@registry.post("/wallet/confirm")
@roles("college")
def wallet_confirm():
    data = fields()
    institution = db.session.get(Institution, g.user.institution_id, with_for_update=True)
    entry = db.session.get(WalletChallenge, g.user.id)
    if institution.wallet or institution.status in ("active", "suspended") or not entry or entry.expires < now():
        fail("Request a fresh wallet challenge")
    try:
        recovered = Account.recover_message(encode_defunct(text=entry.message), signature=value(data, "signature", 132))
    except (BadSignature, ValueError, TypeError):
        fail("Wallet signature could not be verified")
    if f"Wallet: {recovered.lower()}\n" not in entry.message:
        fail("Signature does not match the requested wallet")
    institution.wallet = recovered
    db.session.delete(entry)
    audit("wallet_verified", institution.id)
    db.session.commit()
    return jsonify(institution_json(institution))

@registry.get("/institutions")
@roles("super")
def institutions():
    return jsonify([institution_json(item) for item in Institution.query.order_by(Institution.id.desc())])

@registry.post("/institutions/<int:identifier>")
@roles("super")
def institution_action(identifier):
    institution = db.session.get(Institution, identifier, with_for_update=True)
    if not institution:
        fail("Institution not found", 404)
    data = fields()
    action = data.get("action")
    if action == "reject" and institution.status == "pending":
        institution.status = "rejected"
    elif action in ("authorize", "suspend") and institution.wallet:
        tx = value(data, "tx", 66)
        if not ID.fullmatch(tx):
            fail("Enter a transaction hash")
        config, web3, contract = connected()
        from web3.exceptions import TransactionNotFound
        try:
            receipt = web3.eth.get_transaction_receipt(tx)
            transaction = web3.eth.get_transaction(tx)
        except TransactionNotFound:
            fail("Wallet transaction is awaiting confirmation", 409)
        except Exception as error:
            raise ChainUnavailable() from error
        if receipt.status != 1 or transaction["to"] != config["address"]:
            fail("Transaction did not succeed on this registry")
        try:
            method, args = contract.decode_function_input(transaction["input"])
        except ValueError:
            fail("Invalid registry transaction")
        desired = action == "authorize"
        if (method.fn_name != ("authorizeIssuer" if desired else "removeIssuer")
                or args.get("issuer") != institution.wallet):
            fail("Transaction does not match this institution and action")
        try:
            authorized = contract.functions.isAuthorizedIssuer(institution.wallet).call()
        except Exception as error:
            raise ChainUnavailable() from error
        if authorized != desired:
            fail("Current blockchain status differs from that transaction", 409)
        institution.status = "active" if desired else "suspended"
        add_tx(tx.lower(), action, institution.id)
    else:
        fail("This institution cannot perform that action")
    audit(f"institution_{action}", institution.id)
    db.session.commit()
    return jsonify(institution_json(institution))

@registry.get("/students")
@roles("super", "college")
def students():
    query = Student.query
    if g.user.role == "college":
        query = query.filter_by(institution_id=g.user.institution_id)
    return jsonify([student_json(item) for item in query.order_by(Student.id.desc())])

@registry.post("/students")
@roles("college")
def create_student():
    institution = issuer_only()
    data = fields()
    user = User(name=value(data, "name"), email=email_address(data), role="student",
                password=generate_password_hash(password(data)), institution_id=institution.id)
    item = Student(user=user, institution_id=institution.id, roll=value(data, "roll", 60))
    db.session.add(item)
    db.session.flush()
    audit("student_registered", item.id)
    db.session.commit()
    return jsonify(student_json(item)), 201

@registry.patch("/students/<int:identifier>")
@roles("college")
def edit_student(identifier):
    institution = issuer_only()
    item = Student.query.filter_by(id=identifier, institution_id=institution.id).first()
    if not item:
        fail("Student not found", 404)
    data = fields()
    item.user.name = value(data, "name")
    item.user.email = email_address(data)
    item.roll = value(data, "roll", 60)
    audit("student_updated", item.id)
    db.session.commit()
    return jsonify(student_json(item))

def scoped_certificates():
    query = Certificate.query
    if g.user.role == "college":
        return query.filter_by(institution_id=g.user.institution_id)
    if g.user.role == "student":
        return query.join(Student).filter(Student.user_id == g.user.id, Certificate.issue_tx.is_not(None))
    return query

@registry.get("/certificates")
@roles("super", "college", "student")
def certificates():
    return jsonify([certificate_json(item) for item in scoped_certificates().order_by(Certificate.issued_at.desc(), Certificate.id)])

def prepare(data, institution):
    try:
        year = int(value(data, "year", 4))
        cgpa = Decimal(value(data, "cgpa", 5))
    except (ValueError, InvalidOperation):
        fail("Enter a valid graduation year and CGPA")
    if not 1900 <= year <= 2200 or not cgpa.is_finite() or not 0 <= cgpa <= 10 or cgpa.as_tuple().exponent < -2:
        fail("Enter CGPA from 0 to 10 with up to two decimals and a four-digit year")
    student = Student.query.filter_by(roll=value(data, "roll", 60), institution_id=institution.id).first()
    if not student:
        fail("Student roll number was not found", 404)
    identifier = "0x"+secrets.token_hex(32)
    item = Certificate(id=identifier, issuer=institution.wallet, institution_id=institution.id,
                       institution_name=institution.name, student=student, course=value(data,"course",120),
                       branch=value(data,"branch",120), year=year, cgpa=cgpa)
    item.pdf = render(item, institution, student, now(), current_app.config["DEMO_MODE"])
    item.digest = "0x"+hashlib.sha256(item.pdf).hexdigest()
    db.session.add(item)
    audit("certificate_prepared", item.id)
    return item

@registry.post("/certificates")
@roles("college")
def draft():
    institution = issuer_only()
    item = prepare(fields(), institution)
    db.session.commit()
    return jsonify(certificate_json(item)), 201

def spreadsheet(file):
    raw = file.stream.read(1024*1024 + 1)
    if len(raw) > 1024*1024:
        fail("Spreadsheet must be 1 MB or smaller")
    if file.filename.lower().endswith(".csv"):
        return list(csv.reader(StringIO(raw.decode("utf-8-sig"))))[:102]
    if file.filename.lower().endswith(".xlsx"):
        with ZipFile(BytesIO(raw)) as archive:
            if sum(part.file_size for part in archive.infolist()) > 10*1024*1024:
                fail("Spreadsheet is too large after decompression")
        book = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
        try:
            return list(book.active.iter_rows(max_row=min(book.active.max_row or 102, 102), max_col=min(book.active.max_column or 6, 6), values_only=True))
        finally:
            book.close()
    fail("Upload a CSV or XLSX spreadsheet")

@registry.post("/certificates/bulk")
@roles("college")
def bulk():
    institution = issuer_only()
    file = request.files.get("file")
    if not file or not file.filename:
        fail("Select a spreadsheet")
    try:
        rows = spreadsheet(file)
    except (UnicodeError, csv.Error, BadZipFile, ValueError, KeyError, OSError):
        fail("Unable to read this spreadsheet")
    headers = ("roll", "course", "branch", "cgpa", "year")
    if not 2 <= len(rows) <= 101 or tuple(rows[0]) != headers or any(len(row) != 5 for row in rows):
        fail("Expected 1–100 rows with these columns in order: roll, course, branch, cgpa, year")
    items = [prepare(dict(zip(headers, (str(x) if x is not None else "" for x in row))), institution) for row in rows[1:]]
    db.session.commit()
    return jsonify([certificate_json(item) for item in items]), 201

def certificate_or_404(identifier):
    item = scoped_certificates().filter(Certificate.id == identifier).first()
    if not item:
        fail("Certificate not found", 404)
    return item

@registry.post("/certificates/<identifier>/sync")
@roles("college", "super")
def sync(identifier):
    scoped = certificate_or_404(identifier)
    item = db.session.get(Certificate, scoped.id, with_for_update=True, populate_existing=True)
    config, _, contract = connected()
    (digest, issuer, stamp, revoked), _ = record(contract, item.id)
    if issuer.lower() != item.issuer.lower() or Web3.to_hex(digest) != item.digest:
        fail("No matching issuance has been mined for this draft", 409)
    if not item.issue_tx:
        logs = events(contract, config, "CertificateIssued", item.id)
        if not logs:
            raise ChainUnavailable()
        item.issue_tx = Web3.to_hex(logs[-1]["transactionHash"])
        item.issued_at = datetime.fromtimestamp(stamp, timezone.utc).replace(tzinfo=None)
        add_tx(item.issue_tx, "issue", item.institution_id, item.id)
        audit("certificate_issued", item.id)
    if revoked and not item.revoke_tx:
        logs = events(contract, config, "CertificateRevoked", item.id)
        if not logs:
            raise ChainUnavailable()
        item.revoke_tx = Web3.to_hex(logs[-1]["transactionHash"])
        add_tx(item.revoke_tx, "revoke", item.institution_id, item.id)
        db.session.flush()
        db.session.add(RevocationLog(certificate_id=item.id, tx=item.revoke_tx))
        audit("certificate_revoked", item.id)
    db.session.commit()
    return jsonify(certificate_json(item))

@registry.get("/certificates/<identifier>/pdf")
@roles("college", "student", "super")
def pdf(identifier):
    item = certificate_or_404(identifier)
    if not item.issue_tx:
        fail("Confirm issuance before downloading the certificate", 409)
    response = send_file(BytesIO(item.pdf), mimetype="application/pdf", as_attachment=True, download_name=f"{identifier}.pdf")
    response.headers["Cache-Control"] = "private, no-store"
    return response

@registry.get("/certificates/<identifier>/qr")
@roles("college", "student", "super")
def qr(identifier):
    item = certificate_or_404(identifier)
    return send_file(qr_image(verification_url(item.id)), mimetype="image/png")

def lookup(identifier, file_digest):
    item = db.session.get(Certificate, identifier) if identifier else None
    if not item or not item.issue_tx:
        return "missing", None
    config, _, contract = connected()
    (digest, issuer, _, revoked), authorized = record(contract, item.id)
    if issuer.lower() == ZERO:
        return "missing", None
    if issuer.lower() != item.issuer.lower() or Web3.to_hex(digest) != item.digest:
        raise ChainUnavailable()
    if revoked:
        return "revoked", item
    if not authorized:
        return "issuer", item
    if file_digest:
        return ("active" if Web3.to_hex(digest) == file_digest else "mismatch"), item
    return "record_active", item

@registry.post("/verify")
@limiter.limit("25/minute")
def verify():
    upload = request.files.get("file")
    digest = None
    if upload:
        contents = upload.stream.read()
        if not upload.filename.lower().endswith(".pdf") or not contents.startswith(b"%PDF-"):
            fail("Upload a valid PDF document")
        digest = "0x"+hashlib.sha256(contents).hexdigest()
        identifier = request.form.get("id", "").strip()
        if not identifier:
            exact = Certificate.query.filter_by(digest=digest).first()
            embedded = re.search(rb"CertiChain ID (0x[a-fA-F0-9]{64})", contents)
            identifier = exact.id if exact else embedded[1].decode() if embedded else ""
        method = "pdf"
    else:
        data = fields()
        identifier = value(data,"id",66)
        method = "qr" if data.get("method") == "qr" else "id"
    if identifier and not ID.fullmatch(identifier):
        fail("Enter a valid 0x-prefixed certificate ID")
    checked = now()
    try:
        outcome, item = lookup(identifier.lower(), digest)
    except ChainUnavailable:
        outcome, item = "unavailable", None
    db.session.add(VerificationLog(certificate_id=item.id if item else None, status=outcome, method=method, created_at=checked))
    db.session.commit()
    result = dict(status=outcome, label=RESULTS[outcome], verifiedAt=utc(checked), method=method)
    if item:
        result.update(id=item.id, institution=item.institution_name, date=utc(item.issued_at), tx=item.issue_tx)
    return jsonify(result), 503 if outcome == "unavailable" else 200

@registry.get("/stats")
def stats():
    return jsonify(certificates=Certificate.query.filter(Certificate.issue_tx.is_not(None)).count(),
                   institutions=Institution.query.filter_by(status="active").count(),
                   verifications=VerificationLog.query.count())

@registry.get("/analytics")
@roles("super", "college", "hr", "student")
def analytics():
    certs = scoped_certificates().all() if g.user.role != "hr" else []
    issued = [item for item in certs if item.issue_tx]
    months = {}
    for item in sorted(issued, key=lambda row: row.issued_at):
        month = item.issued_at.strftime("%Y-%m")
        months[month] = months.get(month, 0)+1
    logs = db.session.query(VerificationLog.status, func.count()).group_by(VerificationLog.status)
    txs = Transaction.query
    users = Student.query
    if g.user.role == "college":
        logs = logs.join(Certificate).filter(Certificate.institution_id == g.user.institution_id)
        txs = txs.filter_by(institution_id=g.user.institution_id)
        users = users.filter_by(institution_id=g.user.institution_id)
    scoped = g.user.role in ("college","super")
    counts = dict(logs.all()) if scoped else {}
    return jsonify(issued=len(issued), revoked=sum(bool(item.revoke_tx) for item in issued),
                   students=users.count() if scoped else 0,
                   institutions=Institution.query.filter_by(status="active").count() if g.user.role == "super" else 0,
                   verification=counts, monthly=[dict(month=k, issued=v) for k,v in months.items()],
                   transactions=[dict(hash=t.hash, action=t.action, date=utc(t.created_at), certificate=t.certificate_id)
                                 for t in txs.order_by(Transaction.created_at.desc()).limit(20)] if scoped else [])

@registry.get("/audit")
@roles("super")
def audit_logs():
    return jsonify([dict(id=item.id, actor=item.actor_id, action=item.action, target=item.target, date=utc(item.created_at))
                    for item in AuditLog.query.order_by(AuditLog.id.desc()).limit(200)])
