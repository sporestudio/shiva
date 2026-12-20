"""App configuration for the IRC client."""

from django.apps import AppConfig


class IrcClientConfig(AppConfig):
    """The connections to IRC. Not called ``irc``, which is the library."""

    name = "irc_client"
