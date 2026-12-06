"""Проверка кода: server.py и его части из srv склеиваются в один текст (как они и выполняются) и проходят pyflakes."""
import ast
import re
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
server = (root / "server.py").read_text(encoding="utf-8")
parts = ast.literal_eval(re.search(r"SRV_PARTS = (\[.*?\])", server).group(1))
head, tail = server.split("# ---------- разделы сервера ----------", 1)
tail = tail.split("\nimport hub", 1)[1]
body = head + "\n".join((root / "srv" / f"{p}.py").read_text(encoding="utf-8") for p in parts) + "\nimport hub" + tail
with tempfile.NamedTemporaryFile("w", suffix="_server_full.py", delete=False, encoding="utf-8") as fh:
    fh.write(body)
others = [str(p) for p in root.glob("*.py") if p.name != "server.py"]
r = subprocess.run([sys.executable, "-m", "pyflakes", fh.name, *others])
sys.exit(r.returncode)
