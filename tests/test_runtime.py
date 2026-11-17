"""Desktop resource/data separation, using synthetic paths and temporary storage."""
import sys
from pathlib import Path
import pytest
from app import runtime


def test_source_data_stays_in_checkout(monkeypatch):
    monkeypatch.delenv('GUANYAO_DATA_DIR', raising=False)
    monkeypatch.delattr(sys, 'frozen', raising=False)
    assert runtime.data_directory() == runtime.resource_root() / 'data'
    assert runtime.instance_root() == runtime.resource_root()


def test_custom_data_does_not_follow_bundle(monkeypatch, tmp_path):
    assets = tmp_path / 'read-only-bundle'
    user = tmp_path / 'private-user-data'
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, '_MEIPASS', str(assets), raising=False)
    monkeypatch.setenv('GUANYAO_DATA_DIR', str(user))
    assert runtime.resource_root() == assets
    assert runtime.data_directory() == user
    assert runtime.instance_root() == user
    assert not assets.exists() and not user.exists()


def test_source_data_override_has_separate_instance(monkeypatch, tmp_path):
    monkeypatch.delattr(sys, 'frozen', raising=False)
    monkeypatch.setenv('GUANYAO_DATA_DIR', str(tmp_path))
    assert runtime.instance_root() == tmp_path


@pytest.mark.parametrize('system,parts', [
    ('darwin', ('Library', 'Application Support', 'Guanyao')),
    ('linux', ('.local', 'share', 'guanyao')),
])
def test_frozen_data_uses_current_user(monkeypatch, tmp_path, system, parts):
    monkeypatch.delenv('GUANYAO_DATA_DIR', raising=False)
    monkeypatch.delenv('XDG_DATA_HOME', raising=False)
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'platform', system)
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path))
    assert runtime.data_directory() == tmp_path.joinpath(*parts)


def test_linux_xdg_location(monkeypatch, tmp_path):
    monkeypatch.delenv('GUANYAO_DATA_DIR', raising=False)
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'platform', 'linux')
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'xdg'))
    assert runtime.data_directory() == tmp_path / 'xdg' / 'guanyao'


@pytest.mark.parametrize('version,expected', [('old-version', False), (None, False), ('current', True)])
def test_launcher_does_not_reuse_an_old_running_version(monkeypatch, version, expected):
    import io
    import json
    from scripts import launch
    reply = dict(application='zsby-local', reading_pages=205, instance_id=launch.INSTANCE_ID,
                 app_version=launch.APP_VERSION if version == 'current' else version)
    class LocalProbe:
        def open(self, url, timeout):
            assert url == 'http://127.0.0.1:8765/api/meta'
            return io.BytesIO(json.dumps(reply).encode())
    monkeypatch.setattr(launch.urllib.request, 'build_opener', lambda *args: LocalProbe())
    assert launch.is_our_server(8765) is expected


@pytest.mark.parametrize('settings', [False, True])
def test_upgrade_opens_a_versioned_page_url(settings):
    from urllib.parse import urlsplit, parse_qs
    from scripts import launch
    address = urlsplit(launch.browser_url(8765, settings))
    assert address.netloc == '127.0.0.1:8765'
    assert address.path == ('/settings' if settings else '/')
    assert parse_qs(address.query) == {'v': [launch.APP_VERSION]}
