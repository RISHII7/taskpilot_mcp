"""Tests for the address settings (``taskpilot_mcp.config``).

The functions take the environment as a mapping, so these tests never read or change the real
environment. The last tests check that the server, the demo client and the agent chat really use
the settings.
"""

import runpy
from typing import Any

import pytest
from fastmcp import FastMCP
from fastmcp.client.transports import StreamableHttpTransport

from taskpilot_mcp import client as demo
from taskpilot_mcp import config, server
from taskpilot_mcp import langchain_client as agent

# ----------------------------------------------------------------------------------- defaults


def test_everything_defaults_to_the_documented_local_address() -> None:
    assert config.resolve_host({}) == "127.0.0.1"
    assert config.resolve_port({}) == 8000
    assert config.resolve_url({}) == "http://127.0.0.1:8000/mcp"


def test_the_functions_read_the_real_environment_when_given_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(config.HOST_ENV, "10.1.2.3")
    monkeypatch.setenv(config.PORT_ENV, "9123")
    monkeypatch.delenv(config.URL_ENV, raising=False)

    assert config.resolve_host() == "10.1.2.3"
    assert config.resolve_port() == 9123
    assert config.resolve_url() == "http://10.1.2.3:9123/mcp"


# ---------------------------------------------------------------------------------------- host


def test_the_host_variable_wins_over_fastmcps_own_setting() -> None:
    env = {config.HOST_ENV: "192.168.0.5", config.FASTMCP_HOST_ENV: "0.0.0.0"}  # noqa: S104
    assert config.resolve_host(env) == "192.168.0.5"


def test_fastmcps_host_setting_still_works_on_its_own() -> None:
    """The Docker recipe documented FASTMCP_HOST first; it must keep working."""
    assert config.resolve_host({config.FASTMCP_HOST_ENV: "0.0.0.0"}) == "0.0.0.0"  # noqa: S104


@pytest.mark.parametrize("blank", ["", "   ", "\t"])
def test_a_blank_host_counts_as_not_set(blank: str) -> None:
    env = {config.HOST_ENV: blank, config.FASTMCP_HOST_ENV: blank}
    assert config.resolve_host(env) == "127.0.0.1"


def test_the_host_is_stripped() -> None:
    assert config.resolve_host({config.HOST_ENV: "  localhost  "}) == "localhost"


# ---------------------------------------------------------------------------------------- port


@pytest.mark.parametrize(
    ("text", "expected"), [("1", 1), ("8001", 8001), (" 9000 ", 9000), ("65535", 65535)]
)
def test_a_valid_port_is_read_as_a_number(text: str, expected: int) -> None:
    assert config.resolve_port({config.PORT_ENV: text}) == expected


@pytest.mark.parametrize("blank", ["", "  "])
def test_a_blank_port_counts_as_not_set(blank: str) -> None:
    assert config.resolve_port({config.PORT_ENV: blank}) == 8000


@pytest.mark.parametrize(
    "bad", ["0", "65536", "-1", "80.5", "eight", "8_000", "+8000", "0x50", "99999999"]
)
def test_an_invalid_port_is_rejected_with_a_clear_message(bad: str) -> None:
    with pytest.raises(config.ConfigError, match=r"TASKPILOT_PORT .* 1 to 65535") as error:
        config.resolve_port({config.PORT_ENV: bad})
    assert repr(bad) in str(error.value)


def test_a_config_error_is_a_value_error() -> None:
    assert issubclass(config.ConfigError, ValueError)


@pytest.mark.parametrize(("text", "expected"), [("8000", 8000), (" 9 ", 9)])
def test_parse_port_reads_plain_text(text: str, expected: int) -> None:
    assert config.parse_port(text) == expected


def test_parse_port_names_what_it_was_reading_in_the_error() -> None:
    with pytest.raises(config.ConfigError, match="--port must be a whole number"):
        config.parse_port("nope", "--port")


# ----------------------------------------------------------------------------------------- url


def test_the_url_is_built_from_the_host_and_the_port() -> None:
    env = {config.HOST_ENV: "myhost", config.PORT_ENV: "9001"}
    assert config.resolve_url(env) == "http://myhost:9001/mcp"


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("0.0.0.0", "http://127.0.0.1:8000/mcp"),  # noqa: S104
        ("::", "http://[::1]:8000/mcp"),
        ("[::]", "http://[::1]:8000/mcp"),
        ("::1", "http://[::1]:8000/mcp"),
        ("[::1]", "http://[::1]:8000/mcp"),
        ("fe80::1", "http://[fe80::1]:8000/mcp"),
    ],
)
def test_the_clients_never_dial_a_wildcard_and_ipv6_is_bracketed(host: str, expected: str) -> None:
    assert config.resolve_url({config.HOST_ENV: host}) == expected


def test_an_explicit_url_wins_over_the_host_and_the_port() -> None:
    env = {
        config.URL_ENV: "https://tasks.example.com/mcp",
        config.HOST_ENV: "somewhere",
        config.PORT_ENV: "9999",
    }
    assert config.resolve_url(env) == "https://tasks.example.com/mcp"


def test_an_explicit_url_is_used_as_given_apart_from_surrounding_whitespace() -> None:
    assert config.resolve_url({config.URL_ENV: "  http://h:1/custom  "}) == "http://h:1/custom"


def test_a_blank_url_counts_as_not_set() -> None:
    assert config.resolve_url({config.URL_ENV: "  "}) == "http://127.0.0.1:8000/mcp"


@pytest.mark.parametrize("bad", ["localhost:8000/mcp", "ftp://host/mcp", "http://", "8000", "/mcp"])
def test_an_unusable_url_is_rejected_with_a_clear_message(bad: str) -> None:
    with pytest.raises(config.ConfigError, match=r"TASKPILOT_URL .* http:// or https://"):
        config.resolve_url({config.URL_ENV: bad})


def test_a_bad_port_also_fails_when_the_url_is_built() -> None:
    with pytest.raises(config.ConfigError, match="TASKPILOT_PORT"):
        config.resolve_url({config.PORT_ENV: "nope"})


def test_a_bad_port_is_ignored_when_an_explicit_url_is_given() -> None:
    env = {config.URL_ENV: "http://h:1/mcp", config.PORT_ENV: "nope"}
    assert config.resolve_url(env) == "http://h:1/mcp"


# ------------------------------------------------------------------ the three programs use it


def test_the_server_listens_where_the_settings_say(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(self: FastMCP[Any], **kwargs: Any) -> None:
        calls.append(kwargs)

    monkeypatch.setattr(FastMCP, "run", fake_run)
    monkeypatch.setenv(config.HOST_ENV, "0.0.0.0")  # noqa: S104
    monkeypatch.setenv(config.PORT_ENV, "9100")

    runpy.run_path(server.__file__, run_name="__main__")

    assert calls == [{"transport": "http", "host": "0.0.0.0", "port": 9100}]  # noqa: S104


def test_the_demo_client_connects_where_the_settings_say(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.HOST_ENV, "localhost")
    monkeypatch.setenv(config.PORT_ENV, "9100")
    monkeypatch.delenv(config.URL_ENV, raising=False)

    namespace = runpy.run_path(demo.__file__, run_name="not_main")

    transport = namespace["client"].transport
    assert isinstance(transport, StreamableHttpTransport)
    assert transport.url == "http://localhost:9100/mcp"


def test_the_agent_chat_connects_where_the_settings_say(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.URL_ENV, "http://example.test:7000/mcp")

    namespace = runpy.run_path(agent.__file__, run_name="not_main")

    transport = namespace["mcp_adapter"].client.transport
    assert isinstance(transport, StreamableHttpTransport)
    assert transport.url == "http://example.test:7000/mcp"
