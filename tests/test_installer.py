"""What the launcher installer hands pip: a marker-free requirement, or nothing at all.

WebUI runs ``pip`` through a shell, so a PEP 508 marker's quotes do not survive the command line.
"""

from pathlib import Path

import pytest

from sd_webui_tagger import installer
from sd_webui_tagger.package_analyzer import get_parse_bindings

REPORTED_LINE = 'onnxruntime-gpu; (platform_system == "Windows" or platform_system == "Linux") and (platform_machine == "AMD64" or platform_machine == "x86_64")'


@pytest.fixture
def markers(monkeypatch):
    """Evaluate markers against a chosen platform instead of the one running the tests."""

    def use(**overrides):
        bindings = {
            **get_parse_bindings(),
            "platform_system": "Windows",
            "platform_machine": "AMD64",
            "sys_platform": "win32",
            "os_name": "nt",
            "python_version": "3.11",
            **overrides,
        }
        monkeypatch.setattr(installer, "get_parse_bindings", lambda: bindings)

    return use


def install(path: Path, monkeypatch, installed=()):
    """Run the installer, returning the ``(command, description)`` pairs it gave WebUI."""
    calls = []
    monkeypatch.setattr(installer, "is_package_installed", lambda requirement: requirement.split(";")[0].split("=")[0].split("[")[0].strip().lower() in installed)
    installer.install_requirements(path, lambda command, desc: calls.append((command, desc)))
    return calls


def write(tmp_path, *lines):
    path = tmp_path / "requirements.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_the_reported_line_reaches_pip_without_its_marker(tmp_path, monkeypatch):
    """pip refused ``onnxruntime-gpu; platform_system == Windows``: the shell had eaten the quotes."""
    calls = install(write(tmp_path, REPORTED_LINE), monkeypatch)
    assert calls == [('install "onnxruntime-gpu"', f"Omokage: {REPORTED_LINE}")]


def test_a_marker_that_excludes_this_interpreter_installs_nothing(tmp_path, monkeypatch, markers):
    markers(platform_system="Windows")
    assert install(write(tmp_path, 'onnxruntime; platform_system == "Darwin"'), monkeypatch) == []


def test_a_marker_is_evaluated_against_the_installing_interpreter(tmp_path, monkeypatch, markers):
    """The other half of the reported file: the same two lines decide differently on macOS."""
    markers(platform_system="Darwin", platform_machine="arm64", sys_platform="darwin")
    assert install(write(tmp_path, REPORTED_LINE, 'onnxruntime; platform_system == "Darwin"'), monkeypatch) == [
        ('install "onnxruntime"', 'Omokage: onnxruntime; platform_system == "Darwin"')
    ]


def test_a_satisfied_requirement_is_not_reinstalled(tmp_path, monkeypatch):
    assert install(write(tmp_path, "starlette", "torch"), monkeypatch, installed={"starlette"}) == [('install "torch"', "Omokage: torch")]


def test_extras_and_version_specifiers_survive_the_marker(tmp_path, monkeypatch):
    calls = install(write(tmp_path, 'omokage[gpu]>=0.2.6,<1; sys_platform == "win32"'), monkeypatch)
    assert calls == [('install "omokage[gpu]>=0.2.6,<1"', 'Omokage: omokage[gpu]>=0.2.6,<1; sys_platform == "win32"')]


def test_a_url_requirement_keeps_its_address(tmp_path, monkeypatch):
    line = 'omokage @ https://example.com/omokage-0.2.6-py3-none-any.whl; python_version >= "3.11"'
    assert install(write(tmp_path, line), monkeypatch) == [('install "omokage @ https://example.com/omokage-0.2.6-py3-none-any.whl"', f"Omokage: {line}")]


def test_comments_and_blank_lines_are_skipped(tmp_path, monkeypatch):
    """The comment is not part of the requirement, so the description does not repeat it."""
    assert install(write(tmp_path, "", "# a comment", "  torch  # pinned by the host", "   "), monkeypatch) == [('install "torch"', "Omokage: torch")]


def test_a_fragment_that_only_looks_like_a_comment_is_kept(tmp_path, monkeypatch):
    line = "omokage @ git+https://example.com/omokage.git#egg=omokage"
    assert install(write(tmp_path, line), monkeypatch) == [(f'install "{line}"', f"Omokage: {line}")]


def test_a_pip_option_is_passed_through(tmp_path, monkeypatch):
    line = "--find-links https://example.com/wheels"
    assert install(write(tmp_path, line), monkeypatch) == [(f'install "{line}"', f"Omokage: {line}")]


def test_a_line_this_parser_cannot_read_is_left_to_pip(tmp_path, monkeypatch):
    """A declaration the parser refuses must not break the launch: pip reports it instead."""
    line = "git+https://example.com/omokage.git"
    assert install(write(tmp_path, line), monkeypatch) == [(f'install "{line}"', f"Omokage: {line}")]


def test_the_shipped_file_names_no_marker_in_any_command(monkeypatch):
    """Whatever the file says, pip never sees a marker and the shell never sees a nested quote."""
    calls = install(Path(__file__).resolve().parents[1] / "requirements.txt", monkeypatch)
    assert calls, "the shipped file should ask for something on this interpreter"
    for command, _desc in calls:
        requirement = command.removeprefix('install "').removesuffix('"')
        assert ";" not in requirement
        assert '"' not in requirement
