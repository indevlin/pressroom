"""Apache virtual hosts for a site, from its site.toml."""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urlsplit

CLOUDFLARE_INCLUDE = '/etc/apache2/pressroom-cloudflare.conf'
#: www.cloudflare.com/ips, for when it can't be read
CLOUDFLARE_RANGES = (
    '173.245.48.0/20', '103.21.244.0/22', '103.22.200.0/22', '103.31.4.0/22', '141.101.64.0/18', '108.162.192.0/18',
    '190.93.240.0/20', '188.114.96.0/20', '197.234.240.0/22', '198.41.128.0/17', '162.158.0.0/15', '104.16.0.0/13',
    '104.24.0.0/14', '172.64.0.0/13', '131.0.72.0/22',
    '2400:cb00::/32', '2606:4700::/32', '2803:f800::/32', '2405:b500::/32', '2405:8100::/32', '2a06:98c0::/29', '2c0f:f248::/32',
)

TLS = {
    'cloudflare': ('/etc/ssl/cloudflare/{zone}.pem', '/etc/ssl/cloudflare/{zone}.key'),
    'letsencrypt': ('/etc/letsencrypt/live/{zone}/fullchain.pem', '/etc/letsencrypt/live/{zone}/privkey.pem'),
}


def zone(host: str) -> str:
    return '.'.join(host.split('.')[-2:])


def proxy_include(deploy: dict) -> str:
    """The file each virtual host includes for its proxy: [deploy] proxy_include, or Pressroom's own for Cloudflare."""
    if deploy.get('proxy_include'):
        return str(deploy['proxy_include'])
    return CLOUDFLARE_INCLUDE if str(deploy.get('tls', '')) == 'cloudflare' else ''


def cloudflare_ranges(timeout: float = 10) -> tuple[str, ...]:
    """Cloudflare's addresses, as it publishes them now; the copy above when that can't be read."""
    import urllib.request

    found: list[str] = []
    try:
        for part in ('ips-v4', 'ips-v6'):
            with urllib.request.urlopen(f'https://www.cloudflare.com/{part}', timeout=timeout) as r:
                found += [x.strip() for x in r.read().decode().split() if x.strip()]
    except (OSError, ValueError):
        return CLOUDFLARE_RANGES
    ok = [x for x in found if re.fullmatch(r'[0-9a-fA-F:.]+/\d{1,3}', x)]
    return tuple(ok) if len(ok) >= 10 else CLOUDFLARE_RANGES


def cloudflare_conf(ranges: tuple[str, ...] = CLOUDFLARE_RANGES) -> str:
    """Logs and access rules see the visitor's address rather than Cloudflare's."""
    return (
        '# Cloudflare in front of these sites, written by: pressroom server apply\n'
        '<IfModule remoteip_module>\n'
        '    RemoteIPHeader CF-Connecting-IP\n'
        + ''.join(f'    RemoteIPTrustedProxy {r}\n' for r in ranges)
        + '</IfModule>\n'
    )


def render(base_url: str, deploy: dict, root: str, name: str, policy: Optional[str] = None) -> str:
    """policy: the Content-Security-Policy to send; [deploy] csp as written when not given."""
    main = urlsplit(base_url).hostname or ''
    others = [str(x) for x in deploy.get('redirects', [])]
    tls = str(deploy.get('tls', 'letsencrypt'))
    cert, key = TLS.get(tls, (deploy.get('tls_cert', ''), deploy.get('tls_key', '')))
    include = proxy_include(deploy)
    proxy = f'    Include {include}\n' if include else ''
    logs = f'    ErrorLog ${{APACHE_LOG_DIR}}/{name}-error.log\n    CustomLog ${{APACHE_LOG_DIR}}/{name}-access.log {name}_noip\n'

    def ssl(host: str) -> str:
        z = zone(host)
        return f'    SSLEngine on\n    SSLCertificateFile    {cert.format(zone=z)}\n    SSLCertificateKeyFile {key.format(zone=z)}\n'

    out = [
        f'# {main}, written by: pressroom server vhost',
        '',
        f'LogFormat "%t \\"%r\\" %>s %O \\"%{{Referer}}i\\" \\"%{{User-Agent}}i\\"" {name}_noip',
        '',
    ]
    names = [main, *others]
    out.append(
        '<VirtualHost *:80>\n'
        + f'    ServerName {main}\n'
        + ''.join(f'    ServerAlias {h}\n' for h in others)
        + proxy
        + f'    Redirect permanent / {base_url}\n'
        + logs
        + '</VirtualHost>\n'
    )
    zones: dict[str, list[str]] = {}
    for h in names[1:]:
        zones.setdefault(zone(h), []).append(h)
    for hosts in zones.values():
        out.append(
            '<VirtualHost *:443>\n'
            + f'    ServerName {hosts[0]}\n'
            + ''.join(f'    ServerAlias {h}\n' for h in hosts[1:])
            + proxy
            + ssl(hosts[0])
            + f'    Redirect permanent / {base_url}\n'
            + logs
            + '</VirtualHost>\n'
        )
    policy = str(deploy.get('csp', '')) if policy is None else policy
    if policy.strip().lower() == 'auto':
        raise ValueError('csp = "auto" has to be worked out from the site first')
    csp = f'    Header always set Content-Security-Policy "{policy}"\n' if policy else ''
    live = f'{root}/{name}/live'
    out.append(f"""<VirtualHost *:443>
    ServerName {main}
    DocumentRoot {live}
{proxy}    <IfModule http2_module>
        Protocols h2 http/1.1
    </IfModule>

{ssl(main)}    SSLProtocol -all +TLSv1.2 +TLSv1.3
    SSLSessionTickets off

{logs}
    Header always set Strict-Transport-Security "max-age=31536000"
    Header always set X-Content-Type-Options "nosniff"
    Header always set Referrer-Policy "strict-origin-when-cross-origin"
{csp}
    AddType video/mp4 .mp4
    AddType video/webm .webm
    AddType image/webp .webp
    AddType font/woff2 .woff2

    ErrorDocument 404 /404.html
    <Directory {root}/{name}>
        Require all denied
        AllowOverride None
    </Directory>
    <Directory {live}>
        Require all granted
        AllowOverride None
        Options -Indexes -MultiViews +FollowSymLinks
        DirectoryIndex index.html
        FileETag MTime Size
        Header set Cache-Control "public, max-age=60, must-revalidate"
        <FilesMatch "\\.(css|js|woff2|svg|png|jpe?g|webp|avif|gif|mp4|webm)$">
            Header set Cache-Control "public, max-age=86400"
        </FilesMatch>
    </Directory>
</VirtualHost>
""")
    return '\n'.join(out)
