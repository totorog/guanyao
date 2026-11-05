"""Locate bundled read-only resources and keep each user's data outside the app."""
import os
from pathlib import Path
import sys


def resource_root():
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS).resolve()
    return Path(__file__).resolve().parents[1]


def data_directory():
    override = os.environ.get('GUANYAO_DATA_DIR')
    if override:
        return Path(override).expanduser().resolve()
    if not getattr(sys, 'frozen', False):
        return resource_root() / 'data'
    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Application Support' / 'Guanyao'
    if os.name == 'nt':
        return Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local')) / 'Guanyao'
    return Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local' / 'share')) / 'guanyao'


def instance_root():
    # Desktop upgrades reuse the same user's data and running instance.
    return data_directory() if getattr(sys, 'frozen', False) or os.environ.get('GUANYAO_DATA_DIR') else resource_root()
