"""Run the shipped requirements through a real pip, in the interpreter WebUI installs with.

    E:/Softwares/stable-diffusion-webui-forge-neo/python/python.exe tests/smoke_install_requirements.py

``modules/launch_utils.py`` builds one string and runs it with ``shell=True``. A PEP 508 marker in
that string loses its quotes on the way, and pip refuses the line with "Invalid requirement ...
Expected a marker variable or quoted string", which fails the whole WebUI launch. This drives the
installer the way ``install.py`` does and asks pip to resolve each command it produces, without
installing anything.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from sd_webui_tagger.installer import install_requirements

    checked = []

    def run_pip(command, desc=None, live=None):
        # ``--dry-run --no-deps`` resolves the requirement and stops; nothing is installed.
        line = f'"{sys.executable}" -m pip {command} --prefer-binary --dry-run --no-deps'
        result = subprocess.run(line, check=False, shell=True, capture_output=True, encoding="utf8", errors="ignore")
        print(f"pip {command} -> {result.returncode}")
        if result.returncode != 0:
            print(result.stdout, result.stderr)
        assert result.returncode == 0, f"pip rejected {command!r}: {result.stdout}{result.stderr}"
        assert ";" not in command, f"a marker reached the shell: {command!r}"
        checked.append((command, desc))

    install_requirements(ROOT / "requirements.txt", run_pip)
    print(f"PASS: {len(checked)} requirement(s) accepted by pip in {sys.executable}")
    for command, desc in checked:
        print(f"  {command}  ({desc})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
