"""Die eigentliche Logik: Zeit zählen, sperren, Lernzeit in Anki zählen.

Ohne D-Bus und ohne Uhr, damit sie sich leicht testen lässt.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .config import Config
from .matcher import (
    Player,
    Window,
    bonus_app_for_window,
    is_anki,
    target_for_player,
    target_for_window,
    window_belongs_to_player,
)

MAX_TICK = 5.0  # größere Sprünge (z. B. Standby) zählen nicht


@dataclass
class Signals:
    windows: list[Window] | None = None  # None = GNOME-Erweiterung meldet sich nicht
    players: list[Player] = field(default_factory=list)
    last_answer: float | None = None  # Unix-Sekunden der letzten Anki-Antwort
    cards_since_lock: int | None = None  # beantwortete Karten seit Beginn der Sperre
    cards_since_bonus: int | None = None  # beantwortete Karten seit bonus_since (außerhalb der Sperre)
    input_idle: float | None = None  # Sekunden seit der letzten Eingabe (GNOME), None = unbekannt

    @property
    def focused(self) -> Window | None:
        for w in self.windows or []:
            if w.focused:
                return w
        return None


@dataclass
class State:
    mode: str = "free"  # "free" oder "locked"
    used: float = 0.0  # gezählte Sekunden auf Zielen seit dem letzten Entsperren
    learned: float = 0.0  # gezählte Lernsekunden in der aktuellen Sperre
    warned: bool = False
    lock_started: float = 0.0
    cards_done: int = 0  # beantwortete Karten in der aktuellen Sperre
    paused_until: float = 0.0
    unmonitored: float = 0.0  # Sekunden ohne Meldung der GNOME-Erweiterung (gesamt)
    bonus_on: bool = False  # Bonuszeit durch freiwilliges Lernen an?
    bonus_since: float = 0.0  # ab hier zählen Karten für Bonuszeit
    bonus_cards: int = 0  # seitdem beantwortete Karten
    bonus_rewards: int = 0  # seitdem gutgeschriebene Bonus-Pakete
    app_bonus_active: float = 0.0  # aktive Sekunden in Lern-Apps, die noch keine Bonuszeit gebracht haben
    app_bonus_gained: float = 0.0  # Minuten Bonuszeit durch Lern-Apps seit dem letzten Entsperren

    @classmethod
    def from_dict(cls, d: dict | None) -> "State":
        s = cls()
        for k, v in (d or {}).items():
            if hasattr(s, k):
                setattr(s, k, v)
        return s


@dataclass
class Activity:
    target: str | None = None
    reason: str = ""  # "vorne", "Wiedergabe", "Wiedergabe im Hintergrund"


def detect_activity(cfg: Config, sig: Signals) -> Activity:
    focused = sig.focused
    if focused is not None:
        t = target_for_window(cfg, focused)
        if t:
            return Activity(t.name, "vorne")
    playing = [p for p in sig.players if p.playing]
    for p in playing:
        t = target_for_player(cfg, p)
        if t:
            return Activity(t.name, "Wiedergabe")
    # Wiedergabe in einem Browser, dessen (Hintergrund-)Fenster ein Ziel zeigt,
    # z. B. YouTube-Tab läuft weiter, während ein anderes Fenster vorne ist.
    for p in playing:
        for w in sig.windows or []:
            if window_belongs_to_player(w, p):
                t = target_for_window(cfg, w)
                if t:
                    return Activity(t.name, "Wiedergabe im Hintergrund")
    return Activity()


class Engine:
    def __init__(self, cfg: Config, state: State | None = None):
        self.cfg = cfg
        self.state = state or State()
        self.activity = Activity()
        self.learning_active = False
        self.anki_focused = False
        self.now = 0.0
        self.bonus_blocker: str | None = None  # Ziel, das gerade läuft (auch während Pause)
        self.bonus_app: str | None = None  # Lern-App, die gerade aktiv benutzt wird und Bonuszeit sammelt

    # --- Aktionen -------------------------------------------------------
    def lock(self, now: float) -> list[tuple]:
        if self.state.mode == "locked":
            return []
        self.state.mode = "locked"
        self.state.learned = 0.0
        self.state.cards_done = 0
        self.state.lock_started = now
        self.state.paused_until = 0.0
        events = [("locked",)]
        if self.state.bonus_on:
            events += self._stop_bonus("Die Sperre hat begonnen. Nach dem Entsperren kannst du sie wieder einschalten.")
        return events

    def unlock(self) -> list[tuple]:
        self.state.mode = "free"
        self._restart_bonus(self.now)
        self.state.used = 0.0
        self.state.app_bonus_gained = 0.0
        self.state.learned = 0.0
        self.state.cards_done = 0
        self.state.warned = False
        return [("unlocked",)]

    def _restart_bonus(self, now: float) -> None:
        self.state.bonus_since = now
        self.state.bonus_cards = 0
        self.state.bonus_rewards = 0

    def set_bonus(self, now: float, on: bool) -> list[tuple]:
        """Bonuszeit an/aus. Gezählt werden nur Karten ab dem Einschalten.

        Einschalten geht nicht, solange ein Ziel läuft oder gesperrt ist.
        """
        if self.state.bonus_on == on:
            return []
        if on and self.state.mode == "locked":
            return [("bonus_refused", "Während einer Sperre geht das nicht, die Karten zählen gerade fürs Entsperren.")]
        if on and self.bonus_blocker:
            return [("bonus_refused", f"{self.bonus_blocker} läuft gerade. Erst schließen oder anhalten, dann einschalten.")]
        self.state.bonus_on = on
        if on:
            self._restart_bonus(now)
        return [("bonus", on)]

    def _stop_bonus(self, reason: str) -> list[tuple]:
        self.state.bonus_on = False
        return [("bonus_stopped", reason)]

    def bonus_counting(self) -> bool:
        return self.state.bonus_on and self.state.mode == "free"

    def _add_time(self, minutes: float) -> None:
        st = self.state
        st.used -= minutes * 60  # kann unter 0 gehen: dann mehr als allowed_minutes übrig
        if self.cfg.allowed_seconds - st.used > self.cfg.warn_seconds:
            st.warned = False

    def _app_bonus_tick(self, dt: float, sig: Signals) -> list[tuple]:
        """Bonuszeit durch aktive Nutzung von Lern-Apps/-Webseiten (bonus_apps).

        Zählt nur außerhalb der Sperre, wenn die App vorne ist, kürzlich eine Eingabe
        kam (kann GNOME die Eingabezeit nicht liefern: vorne reicht) und kein Ziel läuft.
        """
        cfg, st = self.cfg, self.state
        self.bonus_app = None
        if st.mode != "free" or cfg.app_bonus_reward <= 0 or self.bonus_blocker:
            return []
        app = bonus_app_for_window(cfg, sig.focused)
        if app is None or (sig.input_idle is not None and sig.input_idle > cfg.app_bonus_idle_seconds):
            return []
        self.bonus_app = app.name
        st.app_bonus_active += dt
        need = cfg.app_bonus_minutes * 60
        if st.app_bonus_active < need:
            return []
        st.app_bonus_active -= need
        st.app_bonus_gained += cfg.app_bonus_reward
        self._add_time(cfg.app_bonus_reward)
        return [("app_bonus_gained", cfg.app_bonus_reward, app.name)]

    def pause(self, now: float, minutes: float) -> list[tuple]:
        """Pausiert das Zählen. Während einer Sperre nicht möglich."""
        if self.state.mode == "locked" or minutes <= 0:
            return []
        self.state.paused_until = now + minutes * 60
        return [("paused", minutes)]

    def resume(self) -> list[tuple]:
        if self.state.paused_until == 0:
            return []
        self.state.paused_until = 0.0
        return [("resumed",)]

    def is_paused(self, now: float) -> bool:
        return self.state.mode == "free" and now < self.state.paused_until

    def unlock_reached(self) -> bool:
        st, cfg = self.state, self.cfg
        time_ok = st.learned >= cfg.learn_seconds
        cards_ok = cfg.min_cards is not None and st.cards_done >= cfg.min_cards
        if cfg.unlock_mode == "cards":
            return cards_ok
        if cfg.unlock_mode == "both":
            return time_ok and cards_ok
        return time_ok

    def reset(self) -> list[tuple]:
        was_locked = self.state.mode == "locked"
        self.unlock()
        return [("unlocked",)] if was_locked else [("reset",)]

    # --- Takt -----------------------------------------------------------
    def tick(self, now: float, dt: float, sig: Signals) -> list[tuple]:
        events: list[tuple] = []
        dt = dt if 0 < dt <= MAX_TICK else 0.0
        st = self.state
        if sig.windows is None:
            st.unmonitored += dt

        self.anki_focused = is_anki(self.cfg, sig.focused)

        self.now = now
        if st.mode == "free" and st.paused_until and now >= st.paused_until:
            st.paused_until = 0.0
            events.append(("resumed",))
        # Bonuszeit: endet, sobald ein Ziel (z. B. ein YouTube-Video) vorne ist oder abspielt
        self.bonus_blocker = detect_activity(self.cfg, sig).target if st.mode == "free" else None
        if self.bonus_counting() and self.bonus_blocker:
            events += self._stop_bonus(f"{self.bonus_blocker} wurde geöffnet. Bonuszeit gibt es nur, solange nichts davon läuft.")
        if self.bonus_counting() and sig.cards_since_bonus is not None:
            st.bonus_cards = max(st.bonus_cards, sig.cards_since_bonus)
            due = st.bonus_cards // self.cfg.bonus_cards
            if due > st.bonus_rewards:
                minutes = (due - st.bonus_rewards) * self.cfg.bonus_minutes
                st.bonus_rewards = due
                self._add_time(minutes)
                events.append(("bonus_gained", minutes))
        events += self._app_bonus_tick(dt, sig)
        if st.mode == "free" and self.is_paused(now):
            self.learning_active = False
            self.activity = Activity()
        elif st.mode == "free":
            self.learning_active = False
            self.activity = detect_activity(self.cfg, sig)
            if self.activity.target:
                st.used += dt
            remaining = self.cfg.allowed_seconds - st.used
            if (
                self.cfg.warn_seconds > 0
                and not st.warned
                and 0 < remaining <= self.cfg.warn_seconds
            ):
                st.warned = True
                events.append(("warn", remaining))
            if remaining <= 0:
                events += self.lock(now)
        else:
            self.activity = Activity()
            la = sig.last_answer
            self.learning_active = (
                self.anki_focused
                and la is not None
                and la >= st.lock_started
                and now - la <= self.cfg.idle_seconds
            )
            if self.learning_active:
                st.learned += dt
            if sig.cards_since_lock is not None:
                st.cards_done = max(st.cards_done, sig.cards_since_lock)
            if self.unlock_reached():
                events += self.unlock()
            elif self.cfg.pause_media_on_lock and any(p.playing for p in sig.players):
                events.append(("pause_media",))
        return events

    # --- Anzeige --------------------------------------------------------
    def snapshot(self) -> dict:
        st = self.state
        return {
            "mode": st.mode,
            "allowed": self.cfg.allowed_seconds,
            "used": round(st.used, 1),
            "remaining": round(max(0.0, self.cfg.allowed_seconds - st.used), 1),
            "bonus_on": st.bonus_on,
            "bonus_cards": self.cfg.bonus_cards,
            "bonus_minutes": self.cfg.bonus_minutes,
            "bonus_progress": st.bonus_cards % self.cfg.bonus_cards,
            "bonus_gained_minutes": st.bonus_rewards * self.cfg.bonus_minutes,
            "app_bonus": {
                "apps": [a.name for a in self.cfg.bonus_apps] if self.cfg.app_bonus_reward > 0 else [],
                "active": self.bonus_app,
                "progress": round(st.app_bonus_active, 1),
                "need": self.cfg.app_bonus_minutes * 60,
                "reward": self.cfg.app_bonus_reward,
                "gained": st.app_bonus_gained,
            },
            "learn_required": self.cfg.learn_seconds,
            "learned": round(st.learned, 1),
            "learn_remaining": round(max(0.0, self.cfg.learn_seconds - st.learned), 1),
            "learning_active": self.learning_active,
            "unlock_mode": self.cfg.unlock_mode,
            "min_cards": self.cfg.min_cards,
            "cards_done": st.cards_done,
            "paused": self.is_paused(self.now),
            "paused_remaining": round(max(0.0, st.paused_until - self.now)) if self.is_paused(self.now) else 0,
            "pause_minutes": list(self.cfg.pause_minutes),
            "icons": {
                "free": self.cfg.icon_free,
                "locked": self.cfg.icon_locked,
                "paused": self.cfg.icon_paused,
                "learning": self.cfg.icon_learning,
                "learning_paused": self.cfg.icon_learning_paused,
            },
            "show_time": bool(self.cfg.show_time),
            "anki_focused": self.anki_focused,
            "target": self.activity.target,
            "reason": self.activity.reason,
            "anki_app_ids": list(self.cfg.anki_app_ids),
            "anki_desktop_id": self.cfg.anki_desktop_id,
            "idle_seconds": self.cfg.idle_seconds,
        }

    def state_dict(self) -> dict:
        return asdict(self.state)
