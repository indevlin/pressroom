"""What a site needs from other sites, and the server settings that send its policy."""

import re
import sys
from pathlib import Path

import pytest

from pressroom import csp, deploy
from pressroom.admin import vhost
from pressroom.admin.config import Config
from pressroom.admin.ops import Ops

posix = pytest.mark.skipif(sys.platform == 'win32', reason='the server side runs in bash')
HELPER = Path(deploy.__file__).resolve().parent / 'host' / 'pressroom-host'
KUMO = (
    "default-src 'self'; img-src 'self' *.youtube.com *.ytimg.com data:; style-src 'self'; "
    "script-src 'self' cloudflareinsights.com static.cloudflareinsights.com; connect-src 'self' cloudflareinsights.com "
    "static.cloudflareinsights.com; frame-src https://www.youtube-nocookie.com; frame-ancestors 'none'; base-uri 'self'"
)


def test_sources_match_as_browsers_do():
    p = csp.parse(KUMO)
    assert csp.allows(p, 'img-src', 'https://img.youtube.com/vi_webp/x/maxresdefault.webp')
    assert csp.allows(p, 'img-src', 'https://i.ytimg.com/vi/x/0.jpg')
    assert not csp.allows(p, 'img-src', 'https://youtube.com/x.png')
    assert csp.allows(p, 'script-src', 'https://static.cloudflareinsights.com/beacon.min.js')
    assert csp.allows(p, 'frame-src', 'https://www.youtube-nocookie.com/embed/x')
    assert not csp.allows(p, 'frame-src', 'https://player.twitch.tv/')
    assert not csp.allows(csp.parse("default-src 'self'; img-src 'self' data:"), 'img-src', 'https://img.youtube.com')
    assert csp.allows(csp.parse('img-src https:'), 'img-src', 'https://anything.example/x.png')
    assert not csp.allows(csp.parse("frame-src 'none'"), 'frame-src', 'https://a.example')
    assert csp.allows(csp.parse('default-src https://a.example'), 'frame-src', 'https://a.example/x')


def test_auto_holds_what_the_site_uses():
    n = csp.Needs()
    n.add('frame-src', 'https://www.youtube-nocookie.com', 'a player')
    for o in csp.YOUTUBE_IMAGES:
        n.add('img-src', o, 'posters')
    n.analytics('cloudflare')
    policy = csp.auto(n)
    assert csp.blocked(policy, n) == []
    assert policy.startswith("default-src 'self'; img-src 'self' https://img.youtube.com https://i.ytimg.com data:")
    assert "frame-ancestors 'none'" in policy and "connect-src 'self' https://static.cloudflareinsights.com" in policy
    assert (
        csp.auto(csp.Needs())
        == "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'self'"
    )


def site(make, tmp_path, extra=''):
    (tmp_path / 'srv').mkdir(exist_ok=True)
    (tmp_path / 'sites').mkdir(exist_ok=True)
    deploy_toml = (
        f'[deploy]\nssh = ["bash", "-c"]\nname = "t"\nroot = "{tmp_path.as_posix()}/srv"\nhelper = "{HELPER.as_posix()}"\n'
        f'sites = "{tmp_path.as_posix()}/sites"\napache_test = "true"\napache_reload = "touch {tmp_path.as_posix()}/reloaded"\n{extra}'
    )
    project, _ = make(toml=deploy_toml)
    return Ops('t', project, Config())


def test_check_names_what_a_written_policy_blocks(make, tmp_path):
    ops = site(make, tmp_path, """csp = "default-src 'self'; img-src 'self' data:; frame-src https://www.youtube-nocookie.com"\n""")
    page = ops.content / 'hello.md'
    page.write_text(
        '---\ntitle: Hello\nposter: https://img.youtube.com/vi/abc/0.jpg\n---\n{{< video "https://youtu.be/aBcDeFgHiJk" >}}\n', encoding='utf-8'
    )
    found = {m.groups() for p in ops.check() if (m := re.search(r'csp blocks (\S+) \(.*\): add it to ([a-z-]+),', p))}
    assert ('https://img.youtube.com', 'img-src') in found
    assert not any(o == 'https://www.youtube-nocookie.com' for o, _ in found)


@posix
def test_auto_and_apply_and_drift(make, tmp_path):
    ops = site(make, tmp_path, 'csp = "auto"\nanalytics = "cloudflare"\n')
    (ops.content / 'hello.md').write_text('---\ntitle: Hello\n---\n{{< video "https://youtu.be/aBcDeFgHiJk" >}}\n', encoding='utf-8')
    policy = ops.policy()
    p = csp.parse(policy)
    assert csp.allows(p, 'frame-src', 'https://www.youtube-nocookie.com/embed/aBcDeFgHiJk')
    assert csp.allows(p, 'img-src', 'https://i.ytimg.com/vi/aBcDeFgHiJk/hqdefault.jpg')
    assert csp.allows(p, 'script-src', 'https://static.cloudflareinsights.com/beacon.min.js')
    assert ops.server_drift() == f'the server has no {tmp_path.as_posix()}/sites/t.conf'
    ops.apply_server()
    assert (tmp_path / 'reloaded').exists() and policy in (tmp_path / 'sites' / 't.conf').read_text()
    assert ops.server_drift() is None
    (ops.content / 'more.md').write_text('---\ntitle: More\n---\n![x](https://pics.example.com/a.png)\n', encoding='utf-8')
    assert 'not what site.toml asks for' in ops.server_drift()


@posix
def test_apache_refusing_keeps_the_old_file(make, tmp_path):
    ops = site(make, tmp_path)
    conf = tmp_path / 'sites' / 't.conf'
    conf.write_text('old\n')
    srv = ops.server
    srv.test_cmd = 'false'
    try:
        srv.apply_config('new\n')
    except deploy.DeployError as exc:
        assert 'keeps what it had' in str(exc)
    else:
        raise AssertionError('should have failed')
    assert conf.read_text() == 'old\n'


def test_cloudflare_gets_pressroom_s_own_include():
    text = vhost.render('https://a.org/', {'tls': 'cloudflare'}, '/srv/pressroom', 'a', '')
    assert f'Include {vhost.CLOUDFLARE_INCLUDE}' in text
    assert 'Include /etc/x.conf' in vhost.render('https://a.org/', {'tls': 'cloudflare', 'proxy_include': '/etc/x.conf'}, '/srv/pressroom', 'a', '')
    assert 'Include' not in vhost.render('https://a.org/', {'tls': 'letsencrypt'}, '/srv/pressroom', 'a', '')
    conf = vhost.cloudflare_conf()
    assert 'RemoteIPHeader CF-Connecting-IP' in conf and 'RemoteIPTrustedProxy 2606:4700::/32' in conf
