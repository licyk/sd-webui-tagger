"""Install into the interpreter selected by the WebUI launcher."""

from pathlib import Path

if __name__ == "__main__":
    import launch

    from sd_webui_tagger.dependencies import install_requirements

    install_requirements(Path(__file__).with_name("requirements.txt"), launch.run_pip)
