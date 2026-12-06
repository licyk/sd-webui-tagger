"""Environment markers, as pip evaluates them: the installer's decision now depends on this."""

import pytest

from sd_webui_tagger.package_analyzer import evaluate_marker, get_parse_bindings, parse_requirement

BINDINGS = {
    **get_parse_bindings(),
    "os_name": "nt",
    "sys_platform": "win32",
    "platform_system": "Windows",
    "platform_machine": "AMD64",
    "platform_python_implementation": "CPython",
    "implementation_name": "cpython",
    "implementation_version": "3.11.15",
    "python_version": "3.11",
    "python_full_version": "3.11.15",
    "platform_release": "10",
    "platform_version": "10.0.26300",
}


def marker(text: str) -> bool:
    return evaluate_marker(parse_requirement(f"pkg; {text}", BINDINGS).marker)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # The reported line and the half that excludes this platform.
        ('(platform_system == "Windows" or platform_system == "Linux") and (platform_machine == "AMD64" or platform_machine == "x86_64")', True),
        ('platform_system == "Darwin"', False),
        # String fields are case sensitive: pip says no to an upper-cased Windows.
        ('platform_system == "WINDOWS"', False),
        ('platform_system != "WINDOWS"', True),
        ('platform_machine == "AMD64"', True),
        ('platform_machine == "amd64"', False),
        ('platform_python_implementation == "CPython"', True),
        # Ordered comparisons on a String field: >= and <= mean ==, > and < are always False.
        ('platform_system >= "Windows"', True),
        ('platform_system <= "Linux"', False),
        ('platform_system > "Linux"', False),
        ('platform_system < "Zebra"', False),
        # Version fields compare as PEP 440 versions, wildcards included.
        ('python_version >= "3.9"', True),
        ('python_version < "3.9"', False),
        ('python_version == "3.11.*"', True),
        ('python_version != "3.11.*"', False),
        ('python_version ~= "3.11.0"', True),
        ('python_full_version >= "3.11.0"', True),
        ('python_full_version < "3.11.2"', False),
        # Version | String: compared as a version where both sides parse as one.
        ('platform_release >= "10"', True),
        ('platform_version >= "10"', False),  # pip treats platform_version as a String
        ('platform_version == "10.0.26300"', True),
        # Containment is string containment, both for String and for Version fields.
        ('sys_platform in "linux darwin"', False),
        ('platform_machine in "x86_64 AMD64"', True),
        ('python_version in "3.10 3.11"', True),
        ('"win" in sys_platform', True),
        # Precedence and parentheses.
        ('os_name == "nt" and sys_platform == "win32" or python_version < "3"', True),
        ('os_name == "nt" and (sys_platform == "win32" or python_version < "3")', True),
        ('os_name == "posix" and sys_platform == "win32"', False),
        # An extra name is compared after PEP 685 normalization.
        ('extra == "gpu"', False),
    ],
)
def test_markers_evaluate_as_pip_does(text, expected):
    assert marker(text) is expected


def test_extra_names_are_normalized_before_comparison():
    bindings = {**BINDINGS, "extra": "gpu_fast"}
    parsed = parse_requirement('pkg; extra == "gpu-fast"', bindings)
    assert evaluate_marker(parsed.marker) is True


def test_a_marker_free_requirement_applies_everywhere():
    assert evaluate_marker(parse_requirement("pkg", BINDINGS).marker) is True
