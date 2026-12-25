import os
from datetime import timedelta
from pathlib import Path
from flask import Flask, jsonify, send_from_directory
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from dotenv import load_dotenv
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from models import db, User, SessionRevocation
from chain import ChainUnavailable

ROOT = Path(__file__).resolve().parents[1]
limiter = Limiter(get_remote_address, default_limits=["240/minute"])
jwt = JWTManager()

@event.listens_for(Engine, "connect")
def foreign_keys(connection, _):
    if connection.__class__.__module__ == "sqlite3":
        connection.execute("PRAGMA foreign_keys=ON")

@jwt.token_in_blocklist_loader
def invalid_session(_, token):
    user = db.session.get(User, int(token["sub"]))
    return not user or user.version != token.get("version") or bool(db.session.get(SessionRevocation, token["jti"]))

def create_app(overrides=None):
    load_dotenv(ROOT / ".env")
    app = Flask(__name__, static_folder=None)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL") or f"sqlite:///{(ROOT / 'backend' / 'certichain.sqlite').as_posix()}",
        DEPLOYMENT=ROOT / "backend" / "deployment.json",
        RPC_URL=os.getenv("RPC_URL", "http://127.0.0.1:8545"),
        FRONTEND_URL=os.getenv("FRONTEND_URL", "http://127.0.0.1:5173").rstrip("/"),
        DEMO_MODE=os.getenv("DEMO_MODE") == "1",
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY"),
        JWT_TOKEN_LOCATION=["cookies"], JWT_COOKIE_SECURE=os.getenv("COOKIE_SECURE") == "1",
        JWT_COOKIE_SAMESITE="Lax", JWT_ACCESS_TOKEN_EXPIRES=timedelta(hours=1),
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
        RATELIMIT_STORAGE_URI=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
    )
    if overrides:
        app.config.update(overrides)
    if len(app.config["JWT_SECRET_KEY"] or "") < 32:
        raise RuntimeError("Set JWT_SECRET_KEY in .env using setup.bat or a secure random value.")
    db.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)
    Migrate(app, db, directory=str(ROOT / "database" / "migrations"))
    from auth import auth
    from registry import registry
    from demo import register_commands
    app.register_blueprint(auth, url_prefix="/api")
    app.register_blueprint(registry, url_prefix="/api")
    register_commands(app)

    @app.after_request
    def security(response):
        response.headers.update({
            "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "camera=(self), microphone=(), geolocation=()",
        })
        if response.mimetype == "text/html":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        if response.mimetype == "application/json":
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(ChainUnavailable)
    def chain_error(_):
        return jsonify(message="Blockchain temporarily unavailable"), 503

    @app.errorhandler(IntegrityError)
    def conflict(_):
        db.session.rollback()
        return jsonify(message="That record already exists or conflicts with existing data"), 409

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(message="Maximum upload size is 8 MB"), 413

    @app.errorhandler(429)
    def rate_limit(_):
        return jsonify(message="Too many requests. Try again later."), 429

    @app.get("/")
    @app.get("/<path:path>")
    def web(path=""):
        if path == "api" or path.startswith("api/"):
            return jsonify(message="Endpoint not found"), 404
        dist = ROOT / "frontend" / "dist"
        if path.startswith("assets/"):
            return send_from_directory(dist, path)
        return send_from_directory(dist, "index.html")
    return app
