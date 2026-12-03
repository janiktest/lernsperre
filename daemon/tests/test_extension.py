from pathlib import Path

from lernsperre import extension
from lernsperre.extension import DONE, ENABLE, RETRY, decide

UUID = "lernsperre@janiktest.github.io"
ROOT = Path(__file__).resolve().parents[2]


def test_shell_bus_not_extensions_app():
    # org.gnome.Shell.Extensions würde die Erweiterungen-App (gjs) per D-Bus starten
    assert extension.SHELL_BUS == "org.gnome.Shell"


def test_unknown_extension_retries():
    assert decide(UUID, {}, []) == RETRY
    assert decide(UUID, None, []) == RETRY


def test_fresh_install_enables():
    assert decide(UUID, {"uuid": UUID, "enabled": False}, []) == ENABLE


def test_already_enabled_is_remembered():
    assert decide(UUID, {"uuid": UUID, "enabled": True}, []) == DONE


def test_deliberately_disabled_stays_off():
    assert decide(UUID, {"uuid": UUID, "enabled": False}, ["other@x", UUID]) == DONE


def test_unit_skips_login_screen():
    unit = (ROOT / "systemd" / "lernsperre.service").read_text()
    assert "ConditionUser=!@system" in unit.split("[Service]")[0]


def test_login_screen_users():
    from lernsperre.__main__ import is_login_screen
    assert is_login_screen(120)      # klassischer Benutzer gdm
    assert is_login_screen(60578)    # dynamischer gdm-greeter (Ubuntu 26.04)
    assert is_login_screen(60705)
    assert not is_login_screen(1000)
    assert not is_login_screen(60001)  # systemd-homed-Benutzer


def test_run_exits_on_login_screen(monkeypatch):
    from lernsperre import __main__ as cli
    monkeypatch.setattr(cli.os, "getuid", lambda: 60578)
    cli.main(["run"])  # kehrt zurück, ohne den Dienst (gi) zu laden
