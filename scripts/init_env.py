import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / ".env"
if not target.exists():
    template = (root / ".env.example").read_text()
    target.write_text(template.replace("JWT_SECRET_KEY=", f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}"))
