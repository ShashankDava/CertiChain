import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from app import create_app
from models import Transaction

app = create_app()
with app.app_context():
    if not Path(app.config["DEPLOYMENT"]).exists() and Transaction.query.first():
        sys.exit("The database already contains Ethereum transactions. Restore deployment.json and the matching Ethereum data.")
