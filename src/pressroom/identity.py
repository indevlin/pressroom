"""The application's name and every string derived from it. Nothing else spells it out."""

NAME = 'Pressroom'
SLUG = 'pressroom'
HOME = 'https://github.com/indevlin/pressroom'
#: Environment variable prefix (PRESSROOM_CONFIG_DIR, ...).
ENV_PREFIX = SLUG.upper()
#: Entry point group add-on plugins register under.
PLUGIN_GROUP = f'{SLUG}.plugins'

#: What to type to run a command. A host application sets its own.
COMMAND = SLUG


def app():
    """Who Pressroom is, to the window and the debug log."""
    from indevlin.appkit import App

    from . import __version__
    from .legal import DISCLAIMER

    return App(NAME, __version__, env=ENV_PREFIX, app_id=f'com.indevlin.{SLUG}', about='Websites, written in Markdown and published on a schedule.', disclaimer=DISCLAIMER)
