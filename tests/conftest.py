import socket

import pytest

from kiddycody.config import load_settings
from kiddycody.studio import Studio


@pytest.fixture(autouse=True)
def prohibit_network(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Network is prohibited in foundation tests")
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(socket, "create_connection", denied)


@pytest.fixture
def studio(tmp_path):
    application = Studio(load_settings(tmp_path, {}))
    application.db.initialize()
    return application
