import io
import json

import pytest

from lernsperre import __main__ as cli
from lernsperre.gamification import Game


def _fake_call(calls):
    def call(method, args=None):
        calls.append(method)
        if method == "GetState":
            return (json.dumps({"game": Game().snapshot(0)}),)
        return ()
    return call


class Tty(io.StringIO):
    def isatty(self):
        return True


def test_reset_needs_confirmation(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(cli, "_call", _fake_call(calls))
    monkeypatch.setattr("sys.stdin", Tty("nein\n"))
    cli.main(["level", "reset"])
    assert "ResetGame" not in calls
    assert "Abgebrochen" in capsys.readouterr().out

    monkeypatch.setattr("sys.stdin", Tty("ja\n"))
    cli.main(["level", "reset"])
    assert calls.count("ResetGame") == 1


def test_reset_without_terminal_needs_flag(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "_call", _fake_call(calls))
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    with pytest.raises(SystemExit):
        cli.main(["level", "reset"])
    assert "ResetGame" not in calls
    cli.main(["level", "reset", "--ja"])
    assert "ResetGame" in calls
