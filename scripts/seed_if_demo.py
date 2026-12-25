import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app import create_app

app = create_app()
if app.config["DEMO_MODE"]:
    result = app.test_cli_runner().invoke(args=["seed-demo"])
    print(result.output, end="")
    if result.exception:
        raise result.exception
