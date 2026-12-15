"""Apache virtual hosts for a site, from its site.toml."""

from __future__ import annotations

from urllib.parse import urlsplit

TLS = {
    'cloudflare': ('/etc/ssl/cloudflare/{zone}.pem', '/etc/ssl/cloudflare/{zone}.key'),
    'letsencrypt': ('/etc/letsencrypt/live/{zone}/fullchain.pem', '/etc/letsencrypt/live/{zone}/privkey.pem'),
}


def zone(host: str) -> str:
    return '.'.join(host.split('.')[-2:])


def render(base_url: str, deploy: dict, root: str, name: str) -> str:
    main = urlsplit(base_url).hostname or ''
    others = [str(x) for x in deploy.get('redirects', [])]
    tls = str(deploy.get('tls', 'letsencrypt'))
    cert, key = TLS.get(tls, (deploy.get('tls_cert', ''), deploy.get('tls_key', '')))
    proxy = f'    Include {deploy["proxy_include"]}\n' if deploy.get('proxy_include') else ''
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
    csp = f'    Header always set Content-Security-Policy "{deploy["csp"]}"\n' if deploy.get('csp') else ''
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
