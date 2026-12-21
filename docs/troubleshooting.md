# Troubleshooting

For anything not here, run the same thing again with `--debug` and send the log it writes:
[Problems and bug reports](problems.md).

- **`Permission denied (publickey)`**: run `ssh HOST true`. Publishing to your own
  server uses the same keys and never asks for a password.
- **A page didn't appear on time**: `pressroom status` shows what's being
  served and what's next; `pressroom log` shows each switch. A page scheduled
  after the last push isn't on the server: push again.
- **`the scheduler is not installed there yet`**: `pressroom server setup`.
- **60 publish times or more are queued**: a push carries the first 59. Push
  again before they run out.
- **A web host doesn't accept your keys**: it asks for the password. In a script,
  set `PRESSROOM_SFTP_PASSWORD`.
- **`HOST answered with a different key than before`**: the server was reinstalled,
  or something is between you and it. Ask the host before removing the old key
  from `~/.ssh/known_hosts`.
- **`it needs paramiko`** or **`needs textual`** or **`needs PySide6`**: that part
  wasn't installed. A download has them all; from the source, [build.sh --deps](building.md)
  installs them.
- **A video has an empty player, or a poster doesn't show**: the site's `csp`
  blocks it, or on Twitch the page isn't at the address in `base_url`.
  `pressroom check` finds the first. If `site.toml` already allows it, the server
  is still sending the old policy: `pressroom server apply`.
- **The site can't be built**: the message names the file. Front matter is YAML, so a
  title with a colon in it needs quotes.
- **`## A heading` shows as text**: it's straight after an HTML tag such as
  `<section>`. Leave a blank line after the tag, and before the closing one.

```sh
pressroom doctor
pressroom check
```
