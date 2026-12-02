"""Gamification: aktive Lernminuten in Anki und Saber werden zu XP, Leveln,
Serien (Streaks) und Erfolgen – als Langzeitprojekt über mehrere hundert Stunden.

Ohne D-Bus und ohne Uhr, damit sich alles leicht testen lässt. Welche App
gerade *aktiv* benutzt wird, entscheidet service.py (siehe `active_app`).

- 1 aktive Minute = 1 XP. Erfolge bringen Extra-XP.
- Level n braucht insgesamt 12·n·(n−1) XP: Level 2 nach 24 min, Level 5 nach
  4 h, Level 10 nach 18 h, Level 20 nach 76 h, Level 30 nach 174 h,
  Level 40 nach 312 h, Level 50 nach 490 h.
- Erfolge sind über Wochen und Monate verteilt (Stunden, Tage mit Tagesziel,
  Serien, Wochen/Monate, Tageszeiten). Für noch gesperrte zeigt
  `snapshot()` den Fortschritt.
- Tagesziel (`daily_goal_minutes`) an aufeinanderfolgenden Tagen = Serie.
  Eine gerissene Serie kostet nichts, sie beginnt einfach neu.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from typing import Callable

APPS = ("anki", "saber")
APP_NAMES = {"anki": "Anki", "saber": "Saber"}
SESSION_GAP = 180.0  # so lange Pause (Sekunden) unterbricht eine Lerneinheit nicht
MAX_DT = 5.0
STATE_VERSION = 2
SLOT_MIN = 15 * 60  # so viele Sekunden früh/spät zählen einen Tag als Frühaufsteher/Nachteule
BOTH_MIN = 15 * 60  # je App an einem Tag für Allrounder
WEEKEND_MIN = 60 * 60  # an einem Wochenende für Wochenend-Held
COMEBACK_GAP = 7  # Tage ohne Tagesziel vor einem Comeback

# (ab Level, Rang, Symbol)
RANKS = [
    (1, "Neuling", "🌱"),
    (5, "Karteikarten-Knappe", "🃏"),
    (10, "Notiz-Ninja", "🥷"),
    (15, "Wissens-Wanderer", "🧭"),
    (20, "Gedächtnis-Magier", "🧙"),
    (25, "Synapsen-Schmied", "⚒️"),
    (30, "Lern-Legende", "🏆"),
    (40, "Großmeister des Wissens", "👑"),
    (50, "Unaufhaltsam", "🚀"),
]


@dataclass(frozen=True)
class Achievement:
    id: str
    icon: str
    title: str
    text: str
    xp: int
    metric: str = ""  # Name in Game.metrics(); leer = nur durch ein Ereignis
    target: float = 0
    unit: str = ""


def _h(hours: int, icon: str, title: str, xp: int, ach_id: str, app: str = "") -> Achievement:
    where = f" in {APP_NAMES[app]}" if app else " insgesamt"
    return Achievement(ach_id, icon, title, f"{hours} Stunden{where} gelernt.", xp,
                       f"hours_{app}" if app else "hours", hours, "h")


ACHIEVEMENTS = [
    # Stunden insgesamt
    _h(10, "🧱", "Fundament", 60, "std_10"),
    _h(25, "🪜", "Dranbleiber", 100, "std_25"),
    _h(50, "📚", "Halbes Hundert", 150, "std_50"),
    _h(100, "💯", "Hundert Stunden", 300, "std_100"),
    _h(200, "🎓", "Zweihundert", 500, "std_200"),
    _h(300, "🏛️", "Dreihundert", 700, "std_300"),
    _h(500, "🏆", "Fünfhundert", 1000, "std_500"),
    # je App
    _h(50, "🃏", "Karteikarten-Profi", 150, "anki_50", "anki"),
    _h(150, "🗃️", "Karteikarten-Meister", 400, "anki_150", "anki"),
    _h(50, "✒️", "Feder-Virtuose", 150, "saber_50", "saber"),
    _h(150, "📐", "Notiz-Architekt", 400, "saber_150", "saber"),
    # Tage mit Tagesziel
    Achievement("ziel_10", "🎯", "Gewohnheit", "An 10 Tagen das Tagesziel geschafft.", 60, "goal_days", 10, "Tage"),
    Achievement("ziel_50", "📅", "Routine", "An 50 Tagen das Tagesziel geschafft.", 200, "goal_days", 50, "Tage"),
    Achievement("ziel_100", "🗓️", "Hundert Tage", "An 100 Tagen das Tagesziel geschafft.", 400, "goal_days", 100, "Tage"),
    Achievement("ziel_250", "🌳", "Lebensstil", "An 250 Tagen das Tagesziel geschafft.", 800, "goal_days", 250, "Tage"),
    # Serien
    Achievement("serie_7", "🔥", "Wochenserie", "7 Tage in Folge das Tagesziel.", 60, "best_streak", 7, "Tage"),
    Achievement("serie_14", "🔥", "Zwei Wochen", "14 Tage in Folge das Tagesziel.", 120, "best_streak", 14, "Tage"),
    Achievement("serie_30", "☄️", "Monatsserie", "30 Tage in Folge das Tagesziel.", 250, "best_streak", 30, "Tage"),
    Achievement("serie_60", "🌋", "Zwei Monate", "60 Tage in Folge das Tagesziel.", 450, "best_streak", 60, "Tage"),
    Achievement("serie_100", "💎", "Unzerstörbar", "100 Tage in Folge das Tagesziel.", 700, "best_streak", 100, "Tage"),
    Achievement("serie_365", "👑", "Ein ganzes Jahr", "365 Tage in Folge das Tagesziel.", 2000, "best_streak", 365, "Tage"),
    # Lerneinheiten
    Achievement("deep_work", "🌊", "Deep Work", "90 Minuten am Stück gelernt.", 60, "best_session", 90, "min"),
    Achievement("marathon", "🏃", "Marathon", "3 Stunden am Stück gelernt.", 150, "best_session", 180, "min"),
    # Wochen und Monate
    Achievement("starke_woche", "💪", "Starke Woche", "10 Stunden in einer Woche (Mo–So).", 150, "best_week", 10, "h"),
    Achievement("monatsmeister", "🌕", "Monatsmeister", "30 Stunden in einem Kalendermonat.", 300, "best_month", 30, "h"),
    # Vielseitigkeit und Tageszeiten
    Achievement("allrounder", "🔀", "Allrounder", "An 10 Tagen je 15 min in Anki und in Saber.", 120, "both_days", 10, "Tage"),
    Achievement("fruehaufsteher", "🌅", "Frühaufsteher", "An 10 Tagen 15 min zwischen 4 und 7 Uhr gelernt.", 100, "early_days", 10, "Tage"),
    Achievement("nachteule", "🦉", "Nachteule", "An 10 Tagen 15 min zwischen 23 und 4 Uhr gelernt.", 100, "night_days", 10, "Tage"),
    Achievement("wochenende", "🏖️", "Wochenend-Held", "An 10 Wochenenden je 1 Stunde gelernt.", 120, "weekends", 10, "Wochenenden"),
    Achievement("comeback", "🔄", "Comeback", f"Nach mindestens {COMEBACK_GAP} Tagen Pause wieder das Tagesziel geschafft.", 60),
]
ACHIEVEMENT_BY_ID = {a.id: a for a in ACHIEVEMENTS}

ENCOURAGEMENTS = [
    "Weiter so!",
    "Dein Gehirn sagt danke.",
    "Stark!",
    "Das bleibt hängen.",
    "Läuft bei dir!",
    "Schritt für Schritt zur Legende.",
]


def xp_for_level(level: int) -> int:
    """Gesamt-XP (= Minuten plus Erfolgs-XP), ab denen man `level` erreicht."""
    return 12 * level * (level - 1)


def level_for_xp(xp: float) -> int:
    level = 1
    while xp_for_level(level + 1) <= xp:
        level += 1
    return level


def rank_for_level(level: int) -> tuple[str, str]:
    name, icon = RANKS[0][1], RANKS[0][2]
    for start, n, i in RANKS:
        if level >= start:
            name, icon = n, i
    return name, icon


def day_key(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


@dataclass
class GameState:
    version: int = STATE_VERSION
    total: dict = field(default_factory=lambda: {a: 0.0 for a in APPS})  # Sekunden je App
    days: dict = field(default_factory=dict)  # "YYYY-MM-DD" -> {"anki": s, "saber": s}
    early: dict = field(default_factory=dict)  # "YYYY-MM-DD" -> Sekunden zwischen 4 und 7 Uhr
    night: dict = field(default_factory=dict)  # "YYYY-MM-DD" -> Sekunden zwischen 23 und 4 Uhr
    achievements: dict = field(default_factory=dict)  # id -> "YYYY-MM-DD"
    level: int = 1  # zuletzt gemeldetes Level
    streak: int = 0
    best_streak: int = 0
    last_goal_day: str = ""  # letzter Tag mit erreichtem Tagesziel
    goal_announced: str = ""  # Tag, an dem das Tagesziel schon gemeldet wurde
    session: float = 0.0  # aktive Sekunden der laufenden Lerneinheit
    session_last: float = 0.0  # Zeitpunkt der letzten aktiven Sekunde
    best_session: float = 0.0

    @classmethod
    def from_dict(cls, d: dict | None) -> "GameState":
        s = cls()
        if d is not None:
            s.version = 1  # alte Stände haben kein Feld "version"
        for k, v in (d or {}).items():
            if hasattr(s, k):
                setattr(s, k, v)
        for a in APPS:
            s.total.setdefault(a, 0.0)
        return s


@dataclass
class Popup:
    kind: str  # level_up, achievement, daily_goal
    icon: str
    title: str
    text: str
    level: int = 0
    progress: float = 0.0  # 0..1 bis zum nächsten Level

    def to_dict(self) -> dict:
        return asdict(self)


class Game:
    def __init__(self, daily_goal_minutes: float = 30, state: GameState | None = None,
                 now: float | None = None):
        self.daily_goal_minutes = daily_goal_minutes
        self.state = state or GameState()
        self.active_app: str | None = None
        self._encourage = 0
        self._last_check_minute = -1
        if self.state.version < STATE_VERSION:
            self._migrate(now if now is not None else datetime.now().timestamp())

    def _migrate(self, now: float) -> None:
        """Ältere Stände (0.4.0): Minuten, Tage und Serien bleiben. Erfolge werden
        nach den neuen, schwereren Regeln neu bewertet, ohne Pop-ups."""
        st = self.state
        st.achievements = {}
        st.version = STATE_VERSION
        for a in ACHIEVEMENTS:
            if a.metric and self.metric(a.metric) >= a.target:
                st.achievements[a.id] = day_key(now)
        st.level = self.level

    # --- Werte ------------------------------------------------------------
    @property
    def bonus_xp(self) -> int:
        return sum(ACHIEVEMENT_BY_ID[i].xp for i in self.state.achievements if i in ACHIEVEMENT_BY_ID)

    @property
    def xp(self) -> float:
        return sum(self.state.total.values()) / 60 + self.bonus_xp

    @property
    def level(self) -> int:
        return level_for_xp(self.xp)

    def progress(self) -> tuple[float, int, int]:
        """(Anteil bis zum nächsten Level, XP im Level, XP fürs ganze Level)."""
        lvl = self.level
        lo, hi = xp_for_level(lvl), xp_for_level(lvl + 1)
        into = self.xp - lo
        return into / (hi - lo), int(into), hi - lo

    def today(self, now: float) -> dict:
        return self.state.days.get(day_key(now), {})

    def today_minutes(self, now: float) -> float:
        return sum(self.today(now).values()) / 60

    def current_streak(self, now: float) -> int:
        """Serie, wie sie heute zählt (gestern geschafft = läuft noch)."""
        st = self.state
        if not st.last_goal_day:
            return 0
        today = date.fromisoformat(day_key(now))
        last = date.fromisoformat(st.last_goal_day)
        return st.streak if (today - last).days <= 1 else 0

    # --- Kennzahlen für Erfolge ----------------------------------------------
    def metric(self, name: str) -> float:
        st = self.state
        fn: dict[str, Callable[[], float]] = {
            "hours": lambda: sum(st.total.values()) / 3600,
            "hours_anki": lambda: st.total.get("anki", 0) / 3600,
            "hours_saber": lambda: st.total.get("saber", 0) / 3600,
            "goal_days": self._goal_days,
            "best_streak": lambda: st.best_streak,
            "best_session": lambda: st.best_session / 60,
            "best_week": lambda: self._best_period(lambda d: d.isocalendar()[:2]),
            "best_month": lambda: self._best_period(lambda d: (d.year, d.month)),
            "both_days": lambda: sum(1 for v in st.days.values()
                                     if all(v.get(a, 0) >= BOTH_MIN for a in APPS)),
            "early_days": lambda: sum(1 for s in st.early.values() if s >= SLOT_MIN),
            "night_days": lambda: sum(1 for s in st.night.values() if s >= SLOT_MIN),
            "weekends": self._weekends,
        }
        return float(fn[name]())

    def _goal_days(self) -> int:
        goal = self.daily_goal_minutes * 60
        if goal <= 0:
            return 0
        return sum(1 for v in self.state.days.values() if sum(v.values()) >= goal)

    def _best_period(self, key) -> float:
        sums: dict = {}
        for k, v in self.state.days.items():
            p = key(date.fromisoformat(k))
            sums[p] = sums.get(p, 0) + sum(v.values())
        return max(sums.values(), default=0) / 3600

    def _weekends(self) -> int:
        sums: dict = {}
        for k, v in self.state.days.items():
            d = date.fromisoformat(k)
            if d.weekday() >= 5:
                wk = d.isocalendar()[:2]
                sums[wk] = sums.get(wk, 0) + sum(v.values())
        return sum(1 for s in sums.values() if s >= WEEKEND_MIN)

    # --- Takt -------------------------------------------------------------
    def tick(self, now: float, dt: float, app: str | None) -> list[Popup]:
        """Eine Sekunde (dt) weiter. `app` = "anki", "saber" oder None (nicht aktiv)."""
        self.active_app = app if app in APPS else None
        dt = dt if 0 < dt <= MAX_DT else 0.0
        if self.active_app is None or dt == 0:
            return []
        st = self.state
        key = day_key(now)
        day = st.days.setdefault(key, {})
        day[app] = day.get(app, 0.0) + dt
        st.total[app] = st.total.get(app, 0.0) + dt
        hour = datetime.fromtimestamp(now).hour
        if 4 <= hour < 7:
            st.early[key] = st.early.get(key, 0.0) + dt
        elif hour >= 23 or hour < 4:
            st.night[key] = st.night.get(key, 0.0) + dt

        if now - st.session_last > SESSION_GAP:
            st.session = 0.0
        st.session += dt
        st.session_last = now
        st.best_session = max(st.best_session, st.session)

        popups: list[Popup] = []
        popups += self._check_goal(now, key)
        minute = int(sum(st.total.values()) // 60)
        if minute != self._last_check_minute:  # Erfolge reicht einmal pro Minute
            self._last_check_minute = minute
            popups += self._check_achievements(now)
        popups += self._check_level()
        return popups

    def _unlock(self, ach_id: str, now: float) -> list[Popup]:
        if ach_id in self.state.achievements:
            return []
        a = ACHIEVEMENT_BY_ID[ach_id]
        self.state.achievements[ach_id] = day_key(now)
        return [Popup("achievement", a.icon, f"Erfolg: {a.title}", f"{a.text} +{a.xp} XP")]

    def _check_goal(self, now: float, key: str) -> list[Popup]:
        st = self.state
        goal = self.daily_goal_minutes
        if goal <= 0:
            return []
        minutes = sum(st.days[key].values()) / 60
        if minutes < goal or st.goal_announced == key:
            return []
        st.goal_announced = key
        today = date.fromisoformat(key)
        gap = (today - date.fromisoformat(st.last_goal_day)).days if st.last_goal_day else None
        st.streak = st.streak + 1 if gap == 1 else (st.streak if gap == 0 else 1)
        st.last_goal_day = key
        st.best_streak = max(st.best_streak, st.streak)
        if st.streak > 1:
            text = f"🔥 {st.streak} Tage in Folge!"
        else:
            text = "Morgen wieder, dann startet deine Serie 🔥"
        popups = [Popup("daily_goal", "🎯", "Tagesziel geschafft!", f"{goal:g} min gelernt. {text}")]
        if gap is not None and gap > COMEBACK_GAP:
            popups += self._unlock("comeback", now)
        popups += self._check_achievements(now)  # Serien und Zieltage sofort
        return popups

    def _check_achievements(self, now: float) -> list[Popup]:
        popups: list[Popup] = []
        cache: dict[str, float] = {}
        for a in ACHIEVEMENTS:
            if not a.metric or a.id in self.state.achievements:
                continue
            if a.metric not in cache:
                cache[a.metric] = self.metric(a.metric)
            if cache[a.metric] >= a.target:
                popups += self._unlock(a.id, now)
        return popups

    def _check_level(self) -> list[Popup]:
        st = self.state
        lvl = self.level
        if lvl <= st.level:
            return []
        old_rank = rank_for_level(st.level)
        st.level = lvl
        rank, icon = rank_for_level(lvl)
        if (rank, icon) != old_rank:
            text = f"Neuer Rang: {icon} {rank}"
        else:
            text = ENCOURAGEMENTS[self._encourage % len(ENCOURAGEMENTS)]
            self._encourage += 1
        return [Popup("level_up", "⭐", f"Level {lvl}!", text, level=lvl, progress=self.progress()[0])]

    # --- Anzeige ----------------------------------------------------------
    def achievement_list(self, now: float) -> list[dict]:
        st = self.state
        cache: dict[str, float] = {}
        out = []
        for a in ACHIEVEMENTS:
            done = a.id in st.achievements
            value = 0.0
            if a.metric:
                if a.metric not in cache:
                    cache[a.metric] = self.metric(a.metric)
                value = min(cache[a.metric], a.target)
            out.append({
                "id": a.id, "icon": a.icon, "title": a.title, "text": a.text, "xp": a.xp,
                "done": done, "date": st.achievements.get(a.id, ""),
                "value": round(value, 1), "target": a.target, "unit": a.unit,
            })
        return out

    def snapshot(self, now: float, enabled: bool = True) -> dict:
        st = self.state
        frac, into, need = self.progress()
        rank, icon = rank_for_level(self.level)
        today = self.today(now)
        next_rank = next(((lv, n, i) for lv, n, i in RANKS if lv > self.level), None)
        return {
            "enabled": enabled,
            "level": self.level,
            "rank": rank,
            "rank_icon": icon,
            "next_rank": {"level": next_rank[0], "rank": next_rank[1], "icon": next_rank[2]} if next_rank else None,
            "xp": int(self.xp),
            "level_xp": into,
            "level_need": need,
            "progress": round(frac, 3),
            "today_minutes": round(self.today_minutes(now), 1),
            "today": {a: round(today.get(a, 0) / 60, 1) for a in APPS},
            "goal_minutes": self.daily_goal_minutes,
            "streak": self.current_streak(now),
            "best_streak": st.best_streak,
            "total_minutes": {a: round(st.total.get(a, 0) / 60, 1) for a in APPS},
            "session_minutes": round(st.session / 60, 1) if now - st.session_last <= SESSION_GAP else 0,
            "best_session_minutes": round(st.best_session / 60, 1),
            "active_app": self.active_app,
            "achievements": self.achievement_list(now),
        }

    def week(self, now: float) -> list[tuple[str, float]]:
        """Die letzten 7 Tage (älteste zuerst): (Wochentag, Minuten)."""
        names = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
        today = date.fromisoformat(day_key(now))
        out = []
        for i in range(6, -1, -1):
            d = today - timedelta(days=i)
            out.append((names[d.weekday()], sum(self.state.days.get(d.isoformat(), {}).values()) / 60))
        return out

    def state_dict(self) -> dict:
        return asdict(self.state)


def demo_popups() -> list[Popup]:
    """Für `lernsperre level demo`: so sehen die Pop-ups aus."""
    return [
        Popup("level_up", "⭐", "Level 10!", "Neuer Rang: 🥷 Notiz-Ninja", level=10, progress=0.05),
        Popup("achievement", "🌊", "Erfolg: Deep Work", "90 Minuten am Stück gelernt. +60 XP"),
        Popup("daily_goal", "🎯", "Tagesziel geschafft!", "30 min gelernt. 🔥 4 Tage in Folge!"),
    ]
