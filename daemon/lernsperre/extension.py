"""Entscheidung, ob LernSperre die GNOME-Erweiterung einmalig einschaltet (ohne gi, testbar)."""
from __future__ import annotations

# GNOME Shell selbst stellt die Schnittstelle org.gnome.Shell.Extensions unter dem
# Busnamen org.gnome.Shell bereit. Der gleichnamige Busname org.gnome.Shell.Extensions
# gehört zur Erweiterungen-App (gjs) und würde bei jedem Aufruf gestartet.
SHELL_BUS = "org.gnome.Shell"
SHELL_PATH = "/org/gnome/Shell"
SHELL_IFACE = "org.gnome.Shell.Extensions"

RETRY = "retry"    # Shell noch nicht bereit oder kennt die Erweiterung (noch) nicht
DONE = "done"      # nichts tun und merken: nie wieder versuchen
ENABLE = "enable"  # einschalten (frische Installation)


def decide(uuid: str, info: dict | None, disabled: list[str]) -> str:
    """info: Ergebnis von GetExtensionInfo, disabled: gsettings org.gnome.shell disabled-extensions."""
    if not info:
        return RETRY
    if uuid in disabled:  # GNOME trägt sie dort ein, wenn jemand sie ausschaltet
        return DONE
    if info.get("enabled"):
        return DONE
    return ENABLE
