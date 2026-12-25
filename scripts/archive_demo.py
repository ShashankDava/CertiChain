"""Archive the stopped default SQLite demo and its matching Ethereum state."""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
load_dotenv(root/".env")
if os.getenv("DATABASE_URL") or os.getenv("DEMO_MODE") != "1":
    sys.exit("This script archives the default SQLite demo only.")
if (root/".runtime/services.json").exists():
    sys.exit("Run stop.bat before archiving a stopped demo registry.")
tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
archive = root/".runtime"/f"demo-{tag}"
sources = [root/"backend/certichain.sqlite", root/"backend/deployment.json", root/".runtime/ethereum"]
items = [source for source in sources if source.exists()]
if not items:
    sys.exit("There are no demo records to archive.")
archive.mkdir(parents=True)
moved = []
try:
    for source in items:
        actual_source = source.resolve()
        destination = (archive/source.name).resolve()
        if not actual_source.is_relative_to(root) or not destination.is_relative_to(root):
            raise RuntimeError("Registry paths must remain inside the project.")
        source.rename(destination)
        moved.append((source, destination))
except Exception:
    for source, destination in reversed(moved):
        destination.rename(source)
    raise
print(f"Demo database, chain data and deployment archived at {archive}")
