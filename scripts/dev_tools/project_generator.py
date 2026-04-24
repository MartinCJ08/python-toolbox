"""Generate quick Python project scaffolds."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.file_utils import ensure_dir, write_text
from core.logger import get_logger, setup_logging

TEMPLATES: dict[str, dict[str, object]] = {
    "basic": {
        "dirs": ["src", "tests"],
        "files": {
            "README.md": "# {{project_name}}\n\nGenerated with python-toolbox project generator.\n",
            ".gitignore": "__pycache__/\n*.pyc\n.venv/\n",
            "requirements.txt": "",
            "src/main.py": "def main() -> None:\n    print('Hello from {{project_name}}')\n\n\nif __name__ == '__main__':\n    main()\n",
            "tests/test_main.py": "def test_placeholder() -> None:\n    assert True\n",
        },
    },
    "package": {
        "dirs": ["src/{{package_name}}", "tests"],
        "files": {
            "README.md": "# {{project_name}}\n\nPython package scaffold.\n",
            "pyproject.toml": "[build-system]\nrequires = ['setuptools>=61.0']\nbuild-backend = 'setuptools.build_meta'\n\n[project]\nname = '{{project_name}}'\nversion = '0.1.0'\ndescription = ''\nrequires-python = '>=3.10'\n",
            "src/{{package_name}}/__init__.py": "__all__ = []\n",
            "src/{{package_name}}/main.py": "def main() -> None:\n    print('Running {{package_name}}')\n",
            "tests/test_smoke.py": "from {{package_name}}.main import main\n\n\ndef test_import() -> None:\n    assert callable(main)\n",
        },
    },
    "cli": {
        "dirs": ["{{package_name}}", "tests"],
        "files": {
            "README.md": "# {{project_name}}\n\nCLI-focused project scaffold.\n",
            "requirements.txt": "",
            "{{package_name}}/__init__.py": "",
            "{{package_name}}/cli.py": "import argparse\n\n\ndef main() -> int:\n    parser = argparse.ArgumentParser(prog='{{project_name}}')\n    parser.add_argument('--name', default='world')\n    args = parser.parse_args()\n    print(f'Hello, {args.name}!')\n    return 0\n\n\nif __name__ == '__main__':\n    raise SystemExit(main())\n",
            "tests/test_cli.py": "def test_placeholder() -> None:\n    assert True\n",
        },
    },
}


def _to_package_name(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", name.strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_").lower()
    return cleaned or "app"


def _render(template: str, project_name: str, package_name: str) -> str:
    return template.replace("{{project_name}}", project_name).replace("{{package_name}}", package_name)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a Python project scaffold.")
    parser.add_argument("name", help="Project folder name.")
    parser.add_argument("--path", default=".", help="Parent path where project is created.")
    parser.add_argument("--template", choices=sorted(TEMPLATES), default="basic", help="Template type.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing files when needed.")
    parser.add_argument("--git-init", action="store_true", help="Run 'git init' in generated project.")
    parser.add_argument("--log-level", default="INFO", help="Logging level.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(level=args.log_level)
    logger = get_logger(__name__)

    project_name = args.name.strip()
    package_name = _to_package_name(project_name)
    base_path = Path(args.path).expanduser().resolve()
    project_root = base_path / project_name
    template = TEMPLATES[args.template]

    if project_root.exists() and any(project_root.iterdir()) and not args.force:
        logger.error(
            "Project folder already exists and is not empty: %s (use --force to continue)",
            project_root,
        )
        return 1

    ensure_dir(project_root)
    created_dirs = 0
    created_files = 0
    skipped_files = 0

    for relative_dir in template["dirs"]:  # type: ignore[index]
        rendered_dir = _render(str(relative_dir), project_name, package_name)
        ensure_dir(project_root / rendered_dir)
        created_dirs += 1

    for relative_file, body in template["files"].items():  # type: ignore[index]
        rendered_file = _render(str(relative_file), project_name, package_name)
        target = project_root / rendered_file
        if target.exists() and not args.force:
            skipped_files += 1
            continue
        write_text(target, _render(str(body), project_name, package_name))
        created_files += 1

    if args.git_init:
        subprocess.run(["git", "init"], cwd=project_root, check=False, capture_output=True, text=True)

    logger.info("Project generated at %s", project_root)
    logger.info("Created directories: %d", created_dirs)
    logger.info("Created files: %d", created_files)
    logger.info("Skipped files: %d", skipped_files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
