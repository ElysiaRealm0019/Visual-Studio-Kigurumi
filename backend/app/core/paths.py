import os
import sys
from pathlib import Path


def user_settings_path() -> Path:
    if sys.platform == 'darwin':
        root = Path.home() / 'Library' / 'Application Support'
    elif sys.platform == 'win32':
        root = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local')
    else:
        root = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return root / 'Visual Studio Kigurumi' / 'settings-overrides.json'


def repo_root() -> Path:
    if getattr(sys, "frozen", False):
        # The desktop launcher sets cwd to the user's Application Support directory.
        return Path.cwd()
    return Path(__file__).resolve().parents[3]


def resolve_repo_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return repo_root() / path
