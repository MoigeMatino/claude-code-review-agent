import pytest


@pytest.fixture(autouse=True)
def no_saving_in_your_home(tmp_path_factory, monkeypatch):
    """Every test saves under a temporary folder, never in ~/.local/share."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path_factory.mktemp("data")))
