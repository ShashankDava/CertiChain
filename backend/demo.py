from pathlib import Path
import click
from flask import current_app
from werkzeug.security import generate_password_hash
from models import db, Certificate, Institution, Student, User

DEMO_PASSWORD = "DemoCertiChain!2026"

def register_commands(app):
    @app.cli.command("seed-demo")
    def seed_demo():
        if not current_app.config["DEMO_MODE"]:
            raise click.ClickException("Set DEMO_MODE=1 to enable fictional accounts.")
        site = Institution.query.filter_by(name="Northstar Institute of Technology").first()
        if not site:
            site = Institution(name="Northstar Institute of Technology", university="Aster Bay University")
            db.session.add(site)
        for role, name in (("super","Morgan Reed"), ("college","Taylor Quinn"), ("student","Avery Rowan"), ("hr","Jamie Ellis")):
            email = f"{role}@certichain.example"
            if User.query.filter_by(email=email).first():
                continue
            user = User(email=email, name=name, role=role, password=generate_password_hash(DEMO_PASSWORD),
                        institution=site if role in ("college","student") else None)
            db.session.add(user)
            if role == "student":
                db.session.flush()
                db.session.add(Student(user=user, institution_id=site.id, roll="DEMO-001"))
        db.session.commit()
        click.echo("Demo accounts ready. Sign in with a role email from README.md.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt=True)
    @click.password_option()
    def create_admin(email, name, password):
        if len(password) < 12 or len(password) > 128:
            raise click.ClickException("Use a password with 12 to 128 characters.")
        db.session.add(User(email=email.strip().lower(), name=name.strip(), role="super",
                            password=generate_password_hash(password)))
        db.session.commit()
        click.echo("Super administrator created.")

    @app.cli.command("export-demo")
    @click.argument("original")
    @click.argument("revoked")
    def export_demo(original, revoked):
        if not current_app.config["DEMO_MODE"]:
            raise click.ClickException("Demo mode is required.")
        active = db.session.get(Certificate, original)
        inactive = db.session.get(Certificate, revoked)
        if not active or not active.issue_tx or active.revoke_tx or not inactive or not inactive.revoke_tx:
            raise click.ClickException("Pass the IDs of one issued and one revoked demo certificate.")
        target = Path(__file__).resolve().parents[1] / "sample-data"
        (target / "original-certificate.pdf").write_bytes(active.pdf)
        (target / "modified-certificate.pdf").write_bytes(active.pdf + b"\n% Demo modification\n")
        (target / "revoked-certificate.pdf").write_bytes(inactive.pdf)
        click.echo(f"Exported samples to {target}")
