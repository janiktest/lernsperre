"""Gamification: aktive Lernminuten in Anki und Saber werden zu XP, Leveln,
Serien (Streaks) und Erfolgen.

Ohne D-Bus und ohne Uhr, damit sich alles leicht testen lässt. Welche App
gerade *aktiv* benutzt wird, entscheidet service.py (siehe `active_app`).

- 1 aktive Minute = 1 XP. Erfolge bringen Extra-XP.
- Level n braucht insgesamt 5·n·(n−1) XP: Level 2 nach 10 min, Level 5 nach
  100 min, Level 10 nach 7,5 h, Level 20 nach knapp 32 h.
- Tagesziel (`daily_goal_minutes`) an aufeinanderfolgenden Tagen = Serie.
  Eine gerissene Serie kostet nichts, sie beginnt einfach neu.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta

APPS = ("anki", "saber")
APP_NAMES = {"anki": "Anki", "saber": "Saber"}
SESSION_GAP = 180.0  # so lange Pause (Sekunden) unterbricht eine Lerneinheit nicht
MAX_DT = 5.0

# (ab Level, Rang)
RANKS = [
    (1, "Neuling", "🌱"),
    (3, "Karteikarten-Knappe", "🃏"),
    (5, "Notiz-Ninja", "🥷"),
    (8, "Wissens-Wanderer", "🧭"),
    (12, "Gedächtnis-Magier", "🧙"),
    (16, "Synapsen-Schmied", "⚒️"),
    (20, "Lern-Legende", "🏆"),
    (30, "Großmeister des Wissens", "👑"),
    (40, "Unaufhaltsam", "🚀"),
]


@dataclass(frozen=True)
class Achievement:
    id: str
    icon: str
    title: str
    text: str
    xp: int = 10


ACHIEVEMENTS = [
    Achievement("erste_minute", "👣", "Erste Schritte", "Deine erste aktive Lernminute.", 5),
    Achievement("erste_stunde", "⏱️", "Eine Stunde", "60 Minuten insgesamt gelernt.", 10),
    Achievement("zehn_stunden", "📚", "Zehn Stunden", "10 Stunden insgesamt gelernt.", 30),
    Achievement("fuenfzig_stunden", "🎓", "Fünfzig Stunden", "50 Stunden insgesamt gelernt.", 75),
    Achievement("hundert_stunden", "💯", "Hundert Stunden", "100 Stunden insgesamt gelernt.", 150),
    Achievement("anki_profi", "🃏", "Karteikarten-Profi", "10 Stunden in Anki.", 30),
    Achievement("saber_profi", "✒️", "Feder-Virtuose", "10 Stunden in Saber.", 30),
    Achievement("allrounder", "🔀", "Allrounder", "An einem Tag je 10 min in Anki und in Saber.", 15),
    Achievement("pomodoro", "🍅", "Pomodoro", "25 Minuten am Stück gelernt.", 10),
    Achievement("flow", "🌊", "Im Flow", "60 Minuten am Stück gelernt.", 25),
    Achievement("marathon", "🏃", "Marathon", "2 Stunden am Stück gelernt.", 50),
    Achievement("fruehaufsteher", "🌅", "Frühaufsteher", "Vor 7 Uhr morgens gelernt.", 10),
    Achievement("nachteule", "🦉", "Nachteule", "Nach 23 Uhr gelernt.", 10),
    Achievement("wochenende", "🏖️", "Wochenend-Held", "30 Minuten an einem Samstag oder Sonntag.", 15),
    Achievement("doppelt", "✌️", "Doppelt hält besser", "Das Tagesziel an einem Tag doppelt geschafft.", 20),
    Achievement("comeback", "🔄", "Comeback", "Nach mindestens 3 Tagen Pause wieder das Tagesziel geschafft.", 15),
    Achievement("serie_3", "🔥", "Funke", "3 Tage in Folge das Tagesziel.", 15),
    Achievement("serie_7", "🔥", "Wochenserie", "7 Tage in Folge das Tagesziel.", 35),
    Achievement("serie_30", "☄️", "Monatsserie", "30 Tage in Folge das Tagesziel.", 100),
    Achievement("serie_100", "🌋", "Unzerstörbar", "100 Tage in Folge das Tagesziel.", 300),
]
ACHIEVEMENT_BY_ID = {a.id: a for a in ACHIEVEMENTS}
STREAK_ACHIEVEMENTS = {3: "serie_3", 7: "serie_7", 30: "serie_30", 100: "serie_100"}

ENCOURAGEMENTS = [
    "Weiter so!",
    "Dein Gehirn sagt danke.",
    "Stark!",
    "Wissen ist ein Superpower-Upgrade.",
    "Das bleibt hängen.",
    "Läuft bei dir!",
]


def xp_for_level(level: int) -> int:
    """Gesamt-XP, ab denen man `level` erreicht (Level 1 = 0 XP)."""
    return 5 * level * (level - 1)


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
    total: dict = field(default_factory=lambda: {a: 0.0 for a in APPS})  # Sekunden je App
    days: dict = field(default_factory=dict)  # "YYYY-MM-DD" -> {"anki": s, "saber": s}
    bonus_xp: int = 0  # Extra-XP aus Erfolgen
    achievements: dict = field(default_factory=dict)  # id -> "YYYY-MM-DD"
    level: int = 1  # zuletzt gemeldetes Level
    streak: int = 0
    best_streak: int = 0
    last_goal_day: str = ""  # letzter Tag mit erreichtem Tagesziel
    goal_announced: str = ""  # Tag, an dem das Tagesziel schon gemeldet wurde
    double_announced: str = ""
    session: float = 0.0  # aktive Sekunden der laufenden Lerneinheit
    session_last: float = 0.0  # Zeitpunkt der letzten aktiven Sekunde
    best_session: float = 0.0

    @classmethod
    def from_dict(cls, d: dict | None) -> "GameState":
        s = cls()
        for k, v in (d or {}).items():
            if hasattr(s, k):
                setattr(s, k, v)
        for a in APPS:
            s.total.setdefault(a, 0.0)
        return s


@dataclass
class Popup:
    kind: str  # level_up, achievement, daily_goal, streak, session
    icon: str
    title: str
    text: str
    level: int = 0
    progress: float = 0.0  # 0..1 bis zum nächsten Level

    def to_dict(self) -> dict:
        return asdict(self)


class Game:
    def __init__(self, daily_goal_minutes: float = 30, state: GameState | None = None):
        self.daily_goal_minutes = daily_goal_minutes
        self.state = state or GameState()
        self.active_app: str | None = None
        self._encourage = 0

    # --- Werte ------------------------------------------------------------
    @property
    def xp(self) -> float:
        return sum(self.state.total.values()) / 60 + self.state.bonus_xp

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

        if now - st.session_last > SESSION_GAP:
            st.session = 0.0
        st.session += dt
        st.session_last = now
        st.best_session = max(st.best_session, st.session)

        popups: list[Popup] = []
        popups += self._check_goal(now, key)
        popups += self._check_achievements(now, key)
        popups += self._check_level()
        return popups

    def _unlock(self, ach_id: str, now: float) -> list[Popup]:
        if ach_id in self.state.achievements:
            return []
        a = ACHIEVEMENT_BY_ID[ach_id]
        self.state.achievements[ach_id] = day_key(now)
        self.state.bonus_xp += a.xp
        return [Popup("achievement", a.icon, f"Erfolg: {a.title}", f"{a.text} +{a.xp} XP")]

    def _check_goal(self, now: float, key: str) -> list[Popup]:
        st = self.state
        goal = self.daily_goal_minutes
        if goal <= 0:
            return []
        minutes = sum(st.days[key].values()) / 60
        popups: list[Popup] = []
        if minutes >= goal and st.goal_announced != key:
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
            popups.append(Popup("daily_goal", "🎯", "Tagesziel geschafft!", f"{goal:g} min gelernt. {text}"))
            if gap is not None and gap >= 4:  # mindestens 3 Tage dazwischen ohne Ziel
                popups += self._unlock("comeback", now)
            ach = STREAK_ACHIEVEMENTS.get(st.streak)
            if ach:
                popups += self._unlock(ach, now)
        if minutes >= 2 * goal and st.double_announced != key:
            st.double_announced = key
            popups += self._unlock("doppelt", now)
        return popups

    def _check_achievements(self, now: float, key: str) -> list[Popup]:
        st = self.state
        total_min = sum(st.total.values()) / 60
        day = st.days[key]
        hour = datetime.fromtimestamp(now).hour
        weekday = datetime.fromtimestamp(now).weekday()
        checks = [
            ("erste_minute", total_min >= 1),
            ("erste_stunde", total_min >= 60),
            ("zehn_stunden", total_min >= 600),
            ("fuenfzig_stunden", total_min >= 3000),
            ("hundert_stunden", total_min >= 6000),
            ("anki_profi", st.total.get("anki", 0) >= 600 * 60),
            ("saber_profi", st.total.get("saber", 0) >= 600 * 60),
            ("allrounder", day.get("anki", 0) >= 600 and day.get("saber", 0) >= 600),
            ("pomodoro", st.session >= 25 * 60),
            ("flow", st.session >= 60 * 60),
            ("marathon", st.session >= 120 * 60),
            ("fruehaufsteher", 4 <= hour < 7 and st.session >= 5 * 60),
            ("nachteule", (hour >= 23 or hour < 4) and st.session >= 5 * 60),
            ("wochenende", weekday >= 5 and sum(day.values()) >= 30 * 60),
        ]
        popups: list[Popup] = []
        for ach_id, ok in checks:
            if ok:
                popups += self._unlock(ach_id, now)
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
    def snapshot(self, now: float, enabled: bool = True) -> dict:
        st = self.state
        frac, into, need = self.progress()
        rank, icon = rank_for_level(self.level)
        today = self.today(now)
        return {
            "enabled": enabled,
            "level": self.level,
            "rank": rank,
            "rank_icon": icon,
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
            "achievements": [
                {"id": a.id, "icon": a.icon, "title": a.title, "text": a.text,
                 "done": a.id in st.achievements, "date": st.achievements.get(a.id, "")}
                for a in ACHIEVEMENTS
            ],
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
        Popup("level_up", "⭐", "Level 5!", "Neuer Rang: 🥷 Notiz-Ninja", level=5, progress=0.05),
        Popup("achievement", "🍅", "Erfolg: Pomodoro", "25 Minuten am Stück gelernt. +10 XP"),
        Popup("daily_goal", "🎯", "Tagesziel geschafft!", "30 min gelernt. 🔥 4 Tage in Folge!"),
    ]
