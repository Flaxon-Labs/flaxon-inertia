import getpass
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "2.0.0"
os.chdir(Path(__file__).resolve().parent.parent)

def run(*cmd, **kwargs):
    print("$", " ".join(cmd))
    subprocess.run(cmd, check=True, **kwargs)


if "init_app" not in Path("src/flaxon_inertia/plugin.py").read_text():
    sys.exit("The patch is not applied here.")

# Set the version (PyPI already has 1.0.0)
for name in ("pyproject.toml", "src/flaxon_inertia/__init__.py",
             "src/flaxon_inertia/plugin.py", "README.md"):
    path = Path(name)
    data = path.read_bytes().replace(b"0.2.0", VERSION.encode())
    data = data.replace(b"Upgrading from 0.1.0", b"Upgrading from 1.x")
    data = data.replace(b"#upgrading-from-010", b"#upgrading-from-1x")
    path.write_bytes(data)

# Test and build in a clean environment
for folder in (".release-venv", "dist", "build"):
    shutil.rmtree(folder, ignore_errors=True)
run(sys.executable, "-m", "venv", ".release-venv")
py = str(Path(".release-venv/bin/python").absolute())
run(py, "-m", "pip", "install", "-q", "-e", ".[dev]")
run(py, "-m", "pytest", "-q")
run(py, "-m", "ruff", "check", "src", "tests")
run(py, "-m", "build")
files = [str(p) for p in Path("dist").iterdir() if re.search(r"\.(whl|tar\.gz)$", p.name)]
run(py, "-m", "twine", "check", *files)

# Upload (the token is hidden and not saved)
token = getpass.getpass("Paste your PyPI token and press Enter: ").strip()
env = {**os.environ, "TWINE_USERNAME": "__token__", "TWINE_PASSWORD": token}
run(py, "-m", "twine", "upload", *files, env=env)
shutil.rmtree(".release-venv")
print(f"Done: https://pypi.org/project/flaxon-inertia/{VERSION}/")