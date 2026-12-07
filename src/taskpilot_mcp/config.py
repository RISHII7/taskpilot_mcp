"""Where the TaskPilot MCP server listens and where its clients connect.

One place decides the address, so the server, the demo client and the agent chat cannot drift
apart. Everything comes from environment variables; with none set, the address is
``http://127.0.0.1:8000/mcp``.

=====================  ==================================================  ====================
Variable               Meaning                                             Default
=====================  ==================================================  ====================
``TASKPILOT_HOST``     Interface the server listens on                     ``FASTMCP_HOST``, else
                                                                           ``127.0.0.1``
``TASKPILOT_PORT``     Port the server listens on (1 to 65535)             ``8000``
``TASKPILOT_URL``      Full URL the clients connect to                     built from the two above
=====================  ==================================================  ====================

The path is always ``/mcp``. When ``TASKPILOT_URL`` is not set, the clients' URL is built from the
host and the port, so changing the port for both sides takes one variable. A wildcard host such as
``0.0.0.0`` means "every interface" for the server, which is not something a client can dial, so
the clients use ``127.0.0.1`` in that case.

The functions read the environment when they are called (not when the module is imported), so a
``.env`` file loaded by the agent chat is honoured, and the tests can pass their own mapping.
"""

import os
from collections.abc import Mapping
from urllib.parse import urlsplit

#: Environment variable that sets the interface the server listens on.
HOST_ENV = "TASKPILOT_HOST"
#: Environment variable that sets the port the server listens on.
PORT_ENV = "TASKPILOT_PORT"
#: Environment variable that sets the full URL the clients connect to.
URL_ENV = "TASKPILOT_URL"
#: FastMCP's own host setting; still honoured when ``TASKPILOT_HOST`` is not set.
FASTMCP_HOST_ENV = "FASTMCP_HOST"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
#: The URL path of the MCP endpoint. Fixed.
MCP_PATH = "/mcp"

# "Listen on every interface" spellings, mapped to an address a client can actually connect to.
_WILDCARD_CLIENT_HOSTS = {
    "0.0.0.0": "127.0.0.1",  # noqa: S104
    "::": "[::1]",
    "[::]": "[::1]",
}


class ConfigError(ValueError):
    """A TaskPilot environment variable holds a value that cannot be used."""


def _read(env: Mapping[str, str], name: str) -> str:
    """Return a variable's value with surrounding whitespace removed ("" when unset)."""
    return env.get(name, "").strip()


def resolve_host(environ: Mapping[str, str] | None = None) -> str:
    """Decide which interface the server listens on.

    Args:
        environ: The environment to read; defaults to ``os.environ``.

    Returns:
        ``TASKPILOT_HOST`` if set and not blank, else ``FASTMCP_HOST``, else ``127.0.0.1``.
    """
    env = os.environ if environ is None else environ
    return _read(env, HOST_ENV) or _read(env, FASTMCP_HOST_ENV) or DEFAULT_HOST


def resolve_port(environ: Mapping[str, str] | None = None) -> int:
    """Decide which port the server listens on.

    Args:
        environ: The environment to read; defaults to ``os.environ``.

    Returns:
        ``TASKPILOT_PORT`` as a number, or ``8000`` when it is not set or blank.

    Raises:
        ConfigError: If the value is not a whole number from 1 to 65535.
    """
    env = os.environ if environ is None else environ
    text = _read(env, PORT_ENV)
    return parse_port(text, PORT_ENV) if text else DEFAULT_PORT


def parse_port(text: str, source: str = PORT_ENV) -> int:
    """Turn text into a port number.

    Args:
        text: The text to read, for example ``"8000"``.
        source: What to call the value in the error message (a variable or an option name).

    Raises:
        ConfigError: If the text is not a whole number from 1 to 65535.
    """
    text = text.strip()
    if not text.isdecimal() or not 1 <= int(text) <= 65535:
        raise ConfigError(f"{source} must be a whole number from 1 to 65535, got {text!r}.")
    return int(text)


def resolve_url(environ: Mapping[str, str] | None = None) -> str:
    """Decide which URL the clients connect to.

    Args:
        environ: The environment to read; defaults to ``os.environ``.

    Returns:
        ``TASKPILOT_URL`` exactly as given when it is set and not blank; otherwise
        ``http://<host>:<port>/mcp`` built from :func:`resolve_host` and :func:`resolve_port`
        (a wildcard host becomes a loopback address, an IPv6 address is put in brackets).

    Raises:
        ConfigError: If ``TASKPILOT_URL`` is not an ``http://`` or ``https://`` URL, or the port
            is invalid.
    """
    env = os.environ if environ is None else environ
    override = _read(env, URL_ENV)
    if override:
        parts = urlsplit(override)
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            raise ConfigError(
                f"{URL_ENV} must be an http:// or https:// URL, such as "
                f"http://127.0.0.1:8000{MCP_PATH}, got {override!r}."
            )
        return override

    host = resolve_host(env)
    host = _WILDCARD_CLIENT_HOSTS.get(host, host)
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"  # a bare IPv6 address must be bracketed inside a URL
    return f"http://{host}:{resolve_port(env)}{MCP_PATH}"
