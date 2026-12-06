"""Install Omokage into the interpreter that runs WebUI, before WebUI imports extensions."""


def install_requirements(path, run_pip) -> None:
    """Hand each requirement to the WebUI launcher, which skips the ones already installed."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if requirement := line.split("#", 1)[0].strip():
            run_pip(f'install "{requirement}"', f"Omokage: {requirement}")
