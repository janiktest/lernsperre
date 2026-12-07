"""Hintergrunddienst: D-Bus-Schnittstelle, MPRIS, Benachrichtigungen, Takt."""

from __future__ import annotations

import json
import logging
import time

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import __version__, extension  # noqa: E402
from .anki import AnkiActivity, resolve_launch  # noqa: E402
from .config import CONFIG_FILE, DATA_DIR, load_config, set_gamification  # noqa: E402
from .engine import Engine, Signals, State  # noqa: E402
from .gamification import Game, GameState, Popup, day_key, demo_popups  # noqa: E402
from .matcher import Player, Window, bonus_app_for_window, is_saber  # noqa: E402
from .store import Store  # noqa: E402

log = logging.getLogger("lernsperre")

BUS_NAME = "io.github.janiktest.LernSperre"
OBJECT_PATH = "/io/github/janiktest/LernSperre"
IFACE = "io.github.janiktest.LernSperre"
IFACE_XML = f"""
<node>
  <interface name="{IFACE}">
    <method name="ReportWindows"><arg type="s" name="windows_json" direction="in"/></method>
    <method name="GetState"><arg type="s" name="state_json" direction="out"/></method>
    <method name="LockNow"/>
    <method name="Reset"/>
    <method name="Reload"/>
    <method name="Pause"><arg type="u" name="minutes" direction="in"/></method>
    <method name="Resume"/>
    <method name="SetBonus"><arg type="b" name="on" direction="in"/></method>
    <method name="SetGamification"><arg type="b" name="on" direction="in"/></method>
    <method name="DemoPopup"/>
    <method name="ResetGame"/>
    <method name="Quit"/>
    <signal name="StateChanged"><arg type="s" name="state_json"/></signal>
    <signal name="Celebrate"><arg type="s" name="popup_json"/></signal>
  </interface>
</node>
"""

EXTENSION_UUID = "lernsperre@janiktest.github.io"
WINDOWS_STALE_AFTER = 15.0  # Sekunden ohne Meldung der GNOME-Erweiterung
MPRIS_PREFIX = "org.mpris.MediaPlayer2."


class Service:
    def __init__(self) -> None:
        self.cfg = load_config()
        self.store = Store(DATA_DIR / "state.db")
        self.engine = Engine(self.cfg, State.from_dict(self.store.load_state()))
        self.anki = AnkiActivity(self.cfg.anki_collection)
        raw_game = self.store.get("game")
        self.game = Game(self.cfg.daily_goal_minutes, GameState.from_dict(json.loads(raw_game) if raw_game else None))
        self.input_idle: float | None = None  # Sekunden ohne Eingabe (Mutter), None = unbekannt
        self.conn: Gio.DBusConnection | None = None
        self.windows: list[Window] = []
        self.windows_at = 0.0
        self.players: list[Player] = []
        self.players_at = 0.0
        self.last_answer: float | None = None
        self.last_answer_at = 0.0
        self.cards_since_lock: int | None = None
        self.cards_since_bonus: int | None = None
        self.config_mtime = self._config_mtime()
        self.config_error = ""
        self.last_mono = time.monotonic()
        self.ticks = 0
        self.loop = GLib.MainLoop()

    # --- Start ----------------------------------------------------------
    def run(self) -> None:
        Gio.bus_own_name(
            Gio.BusType.SESSION,
            BUS_NAME,
            Gio.BusNameOwnerFlags.NONE,
            self._on_bus_acquired,
            None,
            self._on_name_lost,
        )
        GLib.timeout_add(1000, self._tick)
        for sig in (15, 2):  # SIGTERM (systemctl stop), SIGINT: sauber beenden, Kopie löschen
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, self._on_signal)
        log.info("LernSperre %s läuft (Einstellungen: %s)", __version__, CONFIG_FILE)
        try:
            self.loop.run()
        finally:
            self.store.save_state(self.engine.state_dict())
            self._save_game()
            self.store.close()
            self.anki.cleanup()

    def _on_signal(self) -> bool:
        self.loop.quit()
        return False

    def _on_bus_acquired(self, conn: Gio.DBusConnection, name: str) -> None:
        self.conn = conn
        node = Gio.DBusNodeInfo.new_for_xml(IFACE_XML)
        conn.register_object(OBJECT_PATH, node.interfaces[0], self._on_method_call, None, None)
        if not self.store.get("extension_auto_enabled"):
            self._enable_tries = 0
            GLib.timeout_add_seconds(5, self._try_enable_extension)

    def _try_enable_extension(self) -> bool:
        """Schaltet die GNOME-Erweiterung einmalig ein (z. B. nach Installation per .deb).

        Hast du sie selbst ausgeschaltet (steht in disabled-extensions), bleibt sie aus.
        """
        self._enable_tries += 1
        try:
            info = self.conn.call_sync(
                extension.SHELL_BUS, extension.SHELL_PATH, extension.SHELL_IFACE,
                "GetExtensionInfo", GLib.Variant("(s)", (EXTENSION_UUID,)),
                GLib.VariantType("(a{sv})"), Gio.DBusCallFlags.NO_AUTO_START, 2000, None,
            ).unpack()[0]
            action = extension.decide(EXTENSION_UUID, info, self._disabled_extensions())
            if action == extension.ENABLE:
                ok = self.conn.call_sync(
                    extension.SHELL_BUS, extension.SHELL_PATH, extension.SHELL_IFACE,
                    "EnableExtension", GLib.Variant("(s)", (EXTENSION_UUID,)),
                    GLib.VariantType("(b)"), Gio.DBusCallFlags.NO_AUTO_START, 2000, None,
                ).unpack()[0]
                if ok:
                    log.info("GNOME-Erweiterung eingeschaltet")
                    action = extension.DONE
            if action == extension.DONE:
                self.store.set("extension_auto_enabled", "1")
                return False
        except GLib.Error as e:
            log.debug("Erweiterung einschalten: %s", e.message)
        if self._enable_tries >= 30:  # etwa 2,5 min lang versuchen
            log.info("GNOME-Erweiterung nicht automatisch eingeschaltet, nächster Versuch beim nächsten Login")
            return False
        return True

    @staticmethod
    def _disabled_extensions() -> list[str]:
        source = Gio.SettingsSchemaSource.get_default()
        schema = source.lookup("org.gnome.shell", True) if source else None
        if schema is None or not schema.has_key("disabled-extensions"):
            return []
        return list(Gio.Settings.new_full(schema, None, None).get_strv("disabled-extensions"))

    def _on_name_lost(self, conn, name) -> None:
        log.error("D-Bus-Name %s nicht verfügbar (läuft LernSperre schon?)", name)
        self.loop.quit()

    # --- D-Bus-Methoden -------------------------------------------------
    def _on_method_call(self, conn, sender, path, iface, method, params, invocation) -> None:
        try:
            if method == "ReportWindows":
                (raw,) = params.unpack()
                self.windows = [Window.from_dict(d) for d in json.loads(raw)]
                self.windows_at = time.time()
                invocation.return_value(None)
            elif method == "GetState":
                invocation.return_value(GLib.Variant("(s)", (json.dumps(self._snapshot()),)))
            elif method == "LockNow":
                self._handle(self.engine.lock(time.time()))
                invocation.return_value(None)
            elif method == "Reset":
                self._handle(self.engine.reset())
                self.anki.cleanup()
                invocation.return_value(None)
            elif method == "Reload":
                self._reload(force=True)
                if self.config_error:
                    invocation.return_dbus_error(f"{IFACE}.ConfigError", self.config_error)
                else:
                    invocation.return_value(None)
            elif method == "Pause":
                (minutes,) = params.unpack()
                events = self.engine.pause(time.time(), minutes)
                if not events:
                    invocation.return_dbus_error(f"{IFACE}.Error", "Während einer Sperre geht Pausieren nicht")
                    return
                self._handle(events)
                invocation.return_value(None)
            elif method == "SetBonus":
                (on,) = params.unpack()
                events = self.engine.set_bonus(time.time(), bool(on))
                self._handle(events)
                refused = [ev[1] for ev in events if ev[0] == "bonus_refused"]
                if refused:
                    invocation.return_dbus_error(f"{IFACE}.Error", refused[0])
                else:
                    invocation.return_value(None)
            elif method == "SetGamification":
                (on,) = params.unpack()
                set_gamification(bool(on))
                self._reload(force=True)
                if self.config_error:
                    invocation.return_dbus_error(f"{IFACE}.ConfigError", self.config_error)
                    return
                self._emit_state()
                invocation.return_value(None)
            elif method == "ResetGame":
                self._reset_game()
                invocation.return_value(None)
            elif method == "DemoPopup":
                for i, p in enumerate(demo_popups()):
                    GLib.timeout_add(300 * i, self._celebrate, p, True)
                invocation.return_value(None)
            elif method == "Resume":
                self._handle(self.engine.resume())
                invocation.return_value(None)
            elif method == "Quit":
                log.info("Beendet über das Menü")
                invocation.return_value(None)
                GLib.idle_add(self.loop.quit)
            else:
                invocation.return_dbus_error(f"{IFACE}.Error", f"Unbekannte Methode {method}")
        except Exception as e:  # noqa: BLE001
            log.exception("Fehler in %s", method)
            invocation.return_dbus_error(f"{IFACE}.Error", str(e))

    # --- Einstellungen -------------------------------------------------
    @staticmethod
    def _config_mtime() -> float:
        try:
            return CONFIG_FILE.stat().st_mtime
        except OSError:
            return 0.0

    def _reload(self, force: bool = False) -> None:
        mtime = self._config_mtime()
        if not force and mtime == self.config_mtime:
            return
        self.config_mtime = mtime
        try:
            cfg = load_config()
        except Exception as e:  # noqa: BLE001
            msg = f"Fehler in {CONFIG_FILE.name}: {e}"
            if msg != self.config_error:
                self._notify("Einstellungen fehlerhaft", f"{msg}\nDie alten Einstellungen bleiben aktiv.")
            self.config_error = msg
            log.warning(msg)
            return
        self.config_error = ""
        self.config_mtime = self._config_mtime()
        self.cfg = cfg
        self.engine.cfg = cfg
        self.anki = AnkiActivity(cfg.anki_collection)
        self.game.daily_goal_minutes = cfg.daily_goal_minutes
        log.info("Einstellungen neu geladen")

    # --- Signale sammeln ------------------------------------------------
    def _poll_players(self) -> None:
        if self.conn is None:
            return
        players: list[Player] = []
        try:
            names = self.conn.call_sync(
                "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                "ListNames", None, GLib.VariantType("(as)"), Gio.DBusCallFlags.NONE, 500, None,
            ).unpack()[0]
        except GLib.Error as e:
            log.warning("ListNames fehlgeschlagen: %s", e.message)
            return
        for name in names:
            if not name.startswith(MPRIS_PREFIX):
                continue
            try:
                player = self._get_all(name, "org.mpris.MediaPlayer2.Player")
                root = self._get_all(name, "org.mpris.MediaPlayer2")
            except GLib.Error:
                continue
            meta = player.get("Metadata") or {}
            players.append(
                Player(
                    bus_name=name,
                    playing=player.get("PlaybackStatus") == "Playing",
                    identity=str(root.get("Identity") or ""),
                    desktop_entry=str(root.get("DesktopEntry") or ""),
                    title=str(meta.get("xesam:title") or ""),
                    url=str(meta.get("xesam:url") or ""),
                )
            )
        self.players = players

    def _get_all(self, name: str, iface: str) -> dict:
        assert self.conn is not None
        res = self.conn.call_sync(
            name, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll",
            GLib.Variant("(s)", (iface,)), GLib.VariantType("(a{sv})"),
            Gio.DBusCallFlags.NONE, 300, None,
        )
        return res.unpack()[0]

    def _pause_players(self) -> None:
        if self.conn is None:
            return
        for p in self.players:
            if p.playing:
                self.conn.call(
                    p.bus_name, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player",
                    "Pause", None, None, Gio.DBusCallFlags.NONE, 500, None, None,
                )
                p.playing = False

    def _notify(self, summary: str, body: str, replace_id: int = 0) -> None:
        if self.conn is None:
            return
        self.conn.call(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications",
            "org.freedesktop.Notifications", "Notify",
            GLib.Variant(
                "(susssasa{sv}i)",
                ("LernSperre", replace_id, "alarm-symbolic", summary, body, [], {}, 8000),
            ),
            None, Gio.DBusCallFlags.NONE, 1000, None, None,
        )

    # --- Takt -----------------------------------------------------------
    def _signals(self, now: float) -> Signals:
        windows = self.windows if now - self.windows_at <= WINDOWS_STALE_AFTER else None
        return Signals(
            windows=windows, players=self.players, last_answer=self.last_answer,
            cards_since_lock=self.cards_since_lock, cards_since_bonus=self.cards_since_bonus,
            input_idle=self.input_idle,
        )

    def _update_input_idle(self, sig: Signals) -> None:
        """Eingabezeit nur abfragen, wenn Saber oder eine Lern-App für Bonuszeit vorne ist."""
        focused = sig.focused
        if is_saber(self.cfg, focused) or bonus_app_for_window(self.cfg, focused):
            self.input_idle = self._poll_input_idle()
        else:
            self.input_idle = None
        sig.input_idle = self.input_idle

    def _tick(self) -> bool:
        now = time.time()
        mono = time.monotonic()
        dt, self.last_mono = mono - self.last_mono, mono
        try:
            if now - self.players_at >= 2:
                self._poll_players()
                self.players_at = now
            if self.ticks % 2 == 0:
                self._reload()
            if self.engine.state.mode == "locked":
                # jede Sekunde; kopiert/gelesen wird nur, wenn Anki etwas geschrieben hat
                self.last_answer, self.cards_since_lock = self.anki.poll(now, self.engine.state.lock_started)
                self.last_answer_at = now
                self.cards_since_bonus = None
            elif self.engine.bonus_counting():
                # Bonuszeit an: auch außerhalb der Sperre Antworten zählen
                self.last_answer, self.cards_since_bonus = self.anki.poll(now, self.engine.state.bonus_since)
                self.cards_since_lock = None
            else:
                self.cards_since_lock = self.cards_since_bonus = None
                if self.cfg.gamification and self.engine.anki_focused:
                    # Gamification: nur die letzte Antwort, nur solange Anki vorne ist
                    self.last_answer, _ = self.anki.poll(now, self._midnight(now))
            sig = self._signals(now)
            self._update_input_idle(sig)
            self._handle(self.engine.tick(now, dt, sig))
            self._game_tick(now, dt, sig)
            self.ticks += 1
            if self.ticks % 10 == 0:
                self.store.save_state(self.engine.state_dict())
                if self.cfg.gamification:
                    self._save_game()
            self._emit_state()
        except Exception:  # noqa: BLE001
            log.exception("Fehler im Takt")
        return True

    # --- Gamification ---------------------------------------------------
    @staticmethod
    def _midnight(now: float) -> float:
        return time.mktime(time.strptime(day_key(now), "%Y-%m-%d"))

    def _poll_input_idle(self) -> float | None:
        """Sekunden seit der letzten Eingabe (Tastatur, Maus, Stift) laut GNOME/Mutter."""
        if self.conn is None:
            return None
        try:
            ms = self.conn.call_sync(
                "org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core",
                "org.gnome.Mutter.IdleMonitor", "GetIdletime", None,
                GLib.VariantType("(t)"), Gio.DBusCallFlags.NONE, 300, None,
            ).unpack()[0]
        except GLib.Error as e:
            log.debug("IdleMonitor: %s", e.message)
            return None
        return ms / 1000.0

    def active_app(self, now: float, sig: Signals) -> str | None:
        """Welche Lern-App gerade wirklich benutzt wird.

        Anki: vorne und die letzte beantwortete Karte ist höchstens idle_seconds her
        (wie bei der Lernzeit in der Sperre).
        Saber: vorne und in den letzten saber_idle_seconds gab es eine Eingabe
        (Tippen, Stift, Maus). Kann GNOME die Eingabezeit nicht liefern, zählt Saber vorne.
        """
        focused = sig.focused
        if self.engine.anki_focused:
            la = self.last_answer
            return "anki" if la is not None and now - la <= self.cfg.idle_seconds else None
        if is_saber(self.cfg, focused):
            idle = sig.input_idle
            return "saber" if idle is None or idle <= self.cfg.saber_idle_seconds else None
        return None

    def _game_tick(self, now: float, dt: float, sig: Signals) -> None:
        if not self.cfg.gamification:
            self.game.active_app = None
            return
        popups = self.game.tick(now, dt, self.active_app(now, sig))
        if popups:
            self._save_game()
            for i, p in enumerate(popups):
                self.store.log("game_" + p.kind, p.title)
                GLib.timeout_add(400 * i, self._celebrate, p, False)

    def _celebrate(self, popup: Popup, force: bool = False) -> bool:
        if self.conn is None or not (force or self.cfg.gamification_popups):
            return False
        if time.time() - self.windows_at <= WINDOWS_STALE_AFTER:
            # Die GNOME-Erweiterung zeigt ein eigenes Pop-up
            self.conn.emit_signal(None, OBJECT_PATH, IFACE, "Celebrate",
                                  GLib.Variant("(s)", (json.dumps(popup.to_dict(), ensure_ascii=False),)))
        else:
            self._notify(f"{popup.icon} {popup.title}", popup.text)
        return False

    def _reset_game(self) -> None:
        """XP, Level, Serien und Erfolge auf null. Der alte Stand bleibt als Sicherung in state.db."""
        now = time.time()
        self.store.set(f"game_backup_{int(now)}", json.dumps(self.game.state_dict()))
        self.game = Game(self.cfg.daily_goal_minutes)
        self._save_game()
        self.store.log("game_reset")
        log.info("Gamification zurückgesetzt (Sicherung: game_backup_%d)", int(now))
        self._notify("Gamification zurückgesetzt", "Level 1, neues Spiel. Viel Erfolg auf dem Weg zur Legende!")
        self._emit_state()

    def _save_game(self) -> None:
        self.store.set("game", json.dumps(self.game.state_dict()))

    def _handle(self, events: list[tuple]) -> None:
        for ev in events:
            kind = ev[0]
            if kind == "warn":
                secs = int(round(ev[1]))
                self._notify("Gleich wird gesperrt", f"Noch {secs} Sekunden, dann ist Lernen in Anki dran.")
            elif kind == "locked":
                self.cards_since_lock = None
                self.last_answer = None
                self.anki.reset()
                self._notify("Gesperrt", f"{self._unlock_goal()} in Anki, dann geht es weiter.")
                if self.cfg.pause_media_on_lock:
                    self._pause_players()
            elif kind == "unlocked":
                self.cards_since_bonus = None
                if not self.engine.state.bonus_on:
                    self.anki.cleanup()
                self._notify("Entsperrt", "Gut gemacht! Die erlaubte Zeit beginnt von vorn.")
            elif kind == "bonus":
                if ev[1]:
                    c = self.cfg
                    self._notify("Bonuszeit an", f"Je {c.bonus_cards} Karten in Anki bringen {c.bonus_minutes:g} min mehr.")
                else:
                    self.cards_since_bonus = None
                    self.anki.cleanup()
            elif kind in ("bonus_refused", "bonus_stopped"):
                if kind == "bonus_stopped":
                    self.cards_since_bonus = None
                    if self.engine.state.mode != "locked":
                        self.anki.cleanup()
                title = "Bonuszeit nicht eingeschaltet" if kind == "bonus_refused" else "Bonuszeit beendet"
                self._notify(title, ev[1])
            elif kind == "bonus_gained":
                self._notify("Bonuszeit", f"+{ev[1]:g} min, gut gelernt! Noch {int(self.engine.snapshot()['remaining'] // 60)} min erlaubt.")
            elif kind == "app_bonus_gained":
                remaining = int(self.engine.snapshot()["remaining"] // 60)
                self._notify("Bonuszeit", f"+{ev[1]:g} min durch {ev[2]}, weiter so! Noch {remaining} min erlaubt.")
            elif kind == "pause_media":
                self._pause_players()
            elif kind == "paused":
                self._notify("Pausiert", f"LernSperre zählt {ev[1]:g} min lang nicht.")
            elif kind == "resumed":
                self._notify("Pause vorbei", "LernSperre zählt wieder.")
            if kind != "pause_media":
                self.store.log(kind)
                self.store.save_state(self.engine.state_dict())
                self._emit_state()

    def _unlock_goal(self) -> str:
        c = self.cfg
        if c.unlock_mode == "cards":
            return f"Beantworte {c.min_cards} Karten"
        if c.unlock_mode == "both":
            return f"Lerne {c.learn_minutes:g} min und beantworte {c.min_cards} Karten"
        return f"Lerne {c.learn_minutes:g} min"

    def _snapshot(self) -> dict:
        snap = self.engine.snapshot()
        now = time.time()
        snap["version"] = __version__
        snap["config_path"] = str(CONFIG_FILE)
        snap["config_error"] = self.config_error
        snap["editor"] = self.cfg.editor
        snap["unlock_goal"] = self._unlock_goal()
        snap["monitoring"] = now - self.windows_at <= WINDOWS_STALE_AFTER
        snap["anki_collection"] = str(self.anki.path) if self.anki.path else ""
        snap["anki_note"] = self.anki.last_error
        snap["anki_mode"] = self.anki.mode
        try:
            snap["anki_launch_argv"] = resolve_launch(self.cfg.anki_launch)
        except ValueError as e:
            snap["anki_launch_argv"] = []
            snap["anki_note"] = str(e)
        snap["last_answer_ago"] = round(now - self.last_answer) if self.last_answer else None
        fw = self._signals(now).focused
        snap["focused_window"] = (
            {"title": fw.title, "app_id": fw.app_id, "wm_class": fw.wm_class} if fw else None
        )
        snap["game"] = self.game.snapshot(now, self.cfg.gamification)
        snap["game"]["popups"] = bool(self.cfg.gamification_popups)
        snap["game"]["show_level"] = bool(self.cfg.show_level)
        snap["game"]["week"] = self.game.week(now)
        snap["game"]["input_idle"] = self.input_idle
        snap["players"] = [
            {"name": p.identity or p.app_key, "playing": p.playing, "title": p.title}
            for p in self.players
        ]
        return snap

    def _emit_state(self) -> None:
        if self.conn is None:
            return
        self.conn.emit_signal(
            None, OBJECT_PATH, IFACE, "StateChanged",
            GLib.Variant("(s)", (json.dumps(self._snapshot()),)),
        )
