import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'src'), *(str(ROOT / 'vendor' / kit / 'src') for kit in ('indevlin-appkit', 'indevlin-conduits'))]


@pytest.fixture(autouse=True)
def own_settings(tmp_path, monkeypatch):
    monkeypatch.setenv('PRESSROOM_CONFIG_DIR', str(tmp_path / 'settings'))
    monkeypatch.setenv('PRESSROOM_OFFLINE', '1')


@pytest.fixture
def make(tmp_path):
    """make(theme, toml) -> Project; put(path, text) writes below site/."""
    from pressroom.project import Project

    def build(theme='webcomic', toml=''):
        site = tmp_path / 'shop' / 'site'
        (site / 'content').mkdir(parents=True)
        (site / 'site.toml').write_text(
            f'title = "T"\nbase_url = "https://t.example/"\ntheme = "{theme}"\ntimezone = "America/Chicago"\n{toml}', encoding='utf-8'
        )
        project = Project.open(tmp_path / 'shop')

        def put(rel, text):
            path = site / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text) if isinstance(text, bytes) else path.write_text(text, encoding='utf-8')
            return path

        return project, put

    return build
