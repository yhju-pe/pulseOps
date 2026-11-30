"""Real local servers used as monitoring targets (no mocks)."""

import pytest

from support.target_server import HttpTarget, TcpTarget, free_port


@pytest.fixture(scope="session")
def http_url():
    server = HttpTarget()
    server.start()
    yield server.url
    server.stop()


@pytest.fixture
def tcp_port():
    """A listening port."""
    server = TcpTarget()
    server.start()
    yield server.port
    server.stop()


@pytest.fixture
def closed_port():
    """A port number nothing is listening on."""
    return free_port()


@pytest.fixture(scope="module")
def ca_environment():
    """Private CA ports for one test module."""
    from pulseops.ca_env import apply_local_defaults
    from support.ca_harness import isolated_ca_environment

    patch = pytest.MonkeyPatch()
    for key, value in isolated_ca_environment().items():
        patch.setenv(key, value)
    apply_local_defaults()
    yield
    patch.undo()
