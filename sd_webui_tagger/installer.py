"""Small, idempotent launcher installer, without importing the model hub.

WebUI's ``run_pip`` hands its command to a shell, and the shell strips the quotes a PEP 508
environment marker needs: ``pip install "onnxruntime-gpu; platform_system == "Windows""`` reaches pip
as ``onnxruntime-gpu; platform_system == Windows``, which pip refuses with "Expected a marker
variable or quoted string". The marker is therefore evaluated here, against the interpreter that is
about to install, and pip is handed only the part of the line that names a distribution.
"""

import re
from pathlib import Path

from .package_analyzer import (
    evaluate_marker,
    format_requirement,
    get_parse_bindings,
    is_package_installed,
    parse_requirement,
)

_COMMENT = re.compile(r"(^|\s+)#.*$")
"""A comment starts at a ``#`` in the first column or after whitespace, so ``#egg=`` survives."""


def requirement_for_pip(
    line: str,
) -> str | None:
    """Reduce one requirements line to what pip can install, without its environment marker

    Args:
        line (str):
            One line of the requirements file, with its comment already removed

    Returns:
        str | None: The requirement to install, or ``None`` when the marker excludes this
            interpreter and nothing should be installed
    """
    parsed = parse_requirement(line, get_parse_bindings())
    if not evaluate_marker(parsed.marker):
        return None

    if isinstance(parsed.specifier, str):
        # A URL requirement: the address is the version specifier.
        extras = f"[{','.join(parsed.extras)}]" if parsed.extras else ""
        return f"{parsed.name}{extras} @ {parsed.specifier}"

    return format_requirement(parsed.name, parsed.extras, parsed.specifier)


def install_requirements(
    path: Path,
    run_pip,
) -> None:
    """Install every requirement of ``path`` that applies here and is not already satisfied

    Args:
        path (Path):
            The requirements file shipped with the extension
        run_pip:
            WebUI's ``launch.run_pip``, which takes a pip command and a description
    """
    for line in path.read_text(encoding="utf-8").splitlines():
        line = _COMMENT.sub("", line).strip()
        if not line:
            continue

        if line.startswith("-"):
            # A pip option (``--index-url``, ``-r``, ``-e``): pip reads the line itself.
            requirement = line
        else:
            try:
                requirement = requirement_for_pip(line)
            except (ValueError, IndexError):
                # Not a declaration this parser knows; let pip report what is wrong with it.
                requirement = line
            if requirement is None:
                continue

        if is_package_installed(requirement):
            continue

        # The requirements file is shipped with the extension, not user input, and a marker-free
        # requirement carries no quote for the shell to remove.
        run_pip(f'install "{requirement}"', f"Omokage: {line}")
