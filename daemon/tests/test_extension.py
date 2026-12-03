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
