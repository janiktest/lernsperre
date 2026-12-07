"""Einstellungen laden (~/.config/lernsperre/config.toml)."""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "lernsperre"
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "lernsperre"
CONFIG_FILE = CONFIG_DIR / "config.toml"

DEFAULT_CONFIG = """\
# LernSperre – Einstellungen
# Änderungen werden nach dem Speichern automatisch übernommen.
# Anleitung: https://github.com/janiktest/lernsperre/blob/main/docs/ANLEITUNG.md
#
# LernSperre ist ein unabhängiges Projekt und nicht mit Anki oder Ankitects verbunden.

# --- Zeit zum Schauen -------------------------------------------------------

# Erlaubte Zeit auf Zielen, bis gesperrt wird (Minuten)
allowed_minutes = 20

# Warnung so viele Sekunden vor der Sperre (0 = aus)
warn_seconds = 60

# --- Entsperren durch Lernen in Anki -----------------------------------------

# Es zählt, was hier NICHT auskommentiert ist (# davor = aus):
#   nur learn_minutes  -> entsperrt nach der Lernzeit
#   nur min_cards      -> entsperrt nach so vielen beantworteten Karten, ohne Zeitvorgabe
#   beide              -> entsperrt erst, wenn beides erreicht ist
#   keins von beiden   -> Standard: 5 Minuten Lernzeit
learn_minutes = 5      # Lernzeit in Minuten
# min_cards = 20       # Mindestanzahl beantworteter Karten

# Lernzeit zählt nur, wenn Anki vorne ist und die letzte beantwortete Karte
# höchstens so viele Sekunden her ist (sonst pausiert die Lernzeit)
idle_seconds = 60

# Während der Sperre laufende Wiedergabe (Video/Musik) pausieren
pause_media_on_lock = true

# --- Bonuszeit durch freiwilliges Lernen ------------------------------------

# Wird im Panel-Menü an- und ausgeschaltet („Bonuszeit durch Lernen“).
# Ist sie an, bringen je bonus_cards beantwortete Karten außerhalb einer
# Sperre bonus_minutes mehr erlaubte Zeit.
bonus_cards = 10       # so viele Karten ...
bonus_minutes = 5      # ... bringen so viele Minuten

# --- Bonuszeit durch Lern-Apps und Lern-Webseiten -------------------------

# Aktive Nutzung der Apps/Webseiten unter [[bonus_apps]] (ganz unten) bringt
# außerhalb einer Sperre automatisch Bonuszeit, ohne Schalter:
# je app_bonus_minutes aktive Minuten gibt es app_bonus_reward Minuten mehr erlaubte Zeit.
# Aktiv heißt: vorne und in den letzten app_bonus_idle_seconds getippt, geschrieben
# oder die Maus bewegt. Läuft gleichzeitig ein Ziel (z. B. YouTube), zählt nichts.
# Aus: app_bonus_reward = 0 oder alle [[bonus_apps]] löschen.
app_bonus_minutes = 10       # so viele aktive Minuten ...
app_bonus_reward = 4         # ... bringen so viele Minuten
app_bonus_idle_seconds = 60

# --- Gamification: Level, Serien und Erfolge ------------------------------

# Aktive Minuten in Anki und Saber bringen XP und Level, dazu kleine Pop-ups.
# An/aus auch im Panel-Menü („Gamification“) oder mit `lernsperre gamification an|aus`.
# Aktiv heißt: Anki ist vorne und die letzte Antwort ist höchstens idle_seconds her,
# bzw. Saber ist vorne und du hast in den letzten saber_idle_seconds getippt,
# geschrieben oder die Maus bewegt. Deinen Stand zeigt `lernsperre level`.
gamification = true
daily_goal_minutes = 30       # Tagesziel; an Tagen in Folge erreicht = Serie 🔥
gamification_popups = true    # Pop-ups bei Level-up, Erfolgen und Tagesziel
show_level = true             # Level oben im Panel anzeigen (⭐ 7)
saber_idle_seconds = 60
saber_app_ids = ["com.adilhanney.saber", "saber"]

# --- Pausieren ---------------------------------------------------------------

# Auswahl im Menü „Pausieren“ (Minuten). Während einer Sperre geht Pausieren nicht.
pause_minutes = [15, 30, 60]

# --- Anzeige oben im Panel ---------------------------------------------------

icon_free = "⏳"              # normal, mit verbleibender Zeit
icon_locked = "🔒"            # Sperre aktiv
icon_paused = "☕"            # pausiert
icon_learning = "▶"           # Lernzeit läuft gerade
icon_learning_paused = "⏸"    # Lernzeit wartet (Anki nicht vorne / keine Antwort)
show_time = true              # Zeit neben dem Emoji anzeigen

# --- Sonstiges ---------------------------------------------------------------

# Programm zum Öffnen dieser Datei über „Einstellungen“, z. B. "gedit"
# oder "gnome-text-editor". Leer = Standard-Texteditor.
editor = ""

# Woran das Anki-Fenster erkannt wird (App-ID / WM_CLASS, Teilstring, ohne Groß/klein)
anki_app_ids = ["net.ankiweb.Anki", "anki"]

# Welches Anki gestartet wird. Alle Installationen zeigt `lernsperre detect-ankis`,
# auswählen mit `lernsperre use-anki N`.
# Leer = über anki_desktop_id. Sonst ein Befehl (z. B. "flatpak run net.ankiweb.Anki"),
# ein Programm (z. B. "/usr/local/bin/anki") oder ein Ordner, in dem Anki liegt.
anki_launch = ""

# Desktop-Datei zum Starten von Anki (wenn anki_launch leer ist)
anki_desktop_id = "net.ankiweb.Anki.desktop"

# Pfad zu collection.anki2. Leer = automatisch suchen (Flatpak und normale Installation)
anki_collection = ""

# Lern-Apps und Lern-Webseiten für Bonuszeit (siehe app_bonus_minutes oben).
# Eine passt, wenn das vordere Fenster einen der `titles` im Titel hat (Webseiten in
# Firefox: Seitentitel, z. B. titles = ["Khan Academy"]) oder die App-ID / WM_CLASS
# einen der `apps` enthält. Weitere einfach als neuen [[bonus_apps]]-Block anhängen.
[[bonus_apps]]
name = "Saber"
apps = ["com.adilhanney.saber", "saber"]

# Ziele: ein Ziel passt, wenn der Fenstertitel einen der `titles` enthält,
# die App-ID / WM_CLASS einen der `apps` enthält oder die Adresse eine der `urls`.
# Titel mit "re:" am Anfang sind reguläre Ausdrücke.

[[targets]]
name = "YouTube"
titles = ["YouTube"]
urls = ["youtube.com", "youtu.be"]

[[targets]]
name = "Instagram"
titles = ["Instagram"]
urls = ["instagram.com"]

[[targets]]
name = "TikTok"
titles = ["TikTok"]
urls = ["tiktok.com"]

[[targets]]
name = "Netflix"
titles = ["Netflix"]
urls = ["netflix.com"]

[[targets]]
name = "Reddit"
titles = ["Reddit"]
urls = ["reddit.com"]

[[targets]]
name = "X/Twitter"
titles = ['re:/ X( [—-] |$)', 're:\\bTwitter\\b']
urls = ["x.com", "twitter.com"]
"""


_BONUS_COMMENT = "# Lern-Apps und Lern-Webseiten für Bonuszeit"
_TARGETS_COMMENT = "# Ziele: ein Ziel passt"
# Kopf der Datei (alle einfachen Optionen) und die Blöcke danach
DEFAULT_HEAD = DEFAULT_CONFIG[:DEFAULT_CONFIG.index(_BONUS_COMMENT)]
DEFAULT_BONUS_APPS = DEFAULT_CONFIG[DEFAULT_CONFIG.index(_BONUS_COMMENT):DEFAULT_CONFIG.index(_TARGETS_COMMENT)]
DEFAULT_TARGETS_HELP = DEFAULT_CONFIG[DEFAULT_CONFIG.index(_TARGETS_COMMENT):DEFAULT_CONFIG.index("[[targets]]")]


@dataclass
class Target:
    name: str
    titles: list[str] = field(default_factory=list)
    apps: list[str] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)


@dataclass
class Config:
    allowed_minutes: float = 20
    learn_minutes: float | None = 5  # None = Lernzeit zählt nicht
    warn_seconds: float = 60
    idle_seconds: float = 60
    pause_media_on_lock: bool = True
    min_cards: int | None = None  # None = Kartenzahl zählt nicht
    pause_minutes: list[int] = field(default_factory=lambda: [15, 30, 60])
    icon_free: str = "⏳"
    icon_locked: str = "🔒"
    icon_paused: str = "☕"
    icon_learning: str = "▶"
    icon_learning_paused: str = "⏸"
    show_time: bool = True
    bonus_cards: int = 10
    bonus_minutes: float = 5
    gamification: bool = True
    daily_goal_minutes: float = 30
    gamification_popups: bool = True
    show_level: bool = True
    saber_idle_seconds: float = 60
    saber_app_ids: list[str] = field(default_factory=lambda: ["com.adilhanney.saber", "saber"])
    app_bonus_minutes: float = 10
    app_bonus_reward: float = 4
    app_bonus_idle_seconds: float = 60
    bonus_apps: list[Target] = field(default_factory=list)
    editor: str = ""
    anki_app_ids: list[str] = field(default_factory=lambda: ["net.ankiweb.Anki", "anki"])
    anki_desktop_id: str = "net.ankiweb.Anki.desktop"
    anki_launch: str = ""
    anki_collection: str = ""
    targets: list[Target] = field(default_factory=list)

    @property
    def allowed_seconds(self) -> float:
        return max(1.0, self.allowed_minutes * 60)

    @property
    def learn_seconds(self) -> float:
        return max(1.0, self.learn_minutes * 60) if self.learn_minutes is not None else 0.0

    @property
    def unlock_mode(self) -> str:
        """"time", "cards" oder "both" – je nachdem, was in der Datei steht."""
        if self.learn_minutes is not None and self.min_cards is not None:
            return "both"
        return "cards" if self.min_cards is not None else "time"


def _targets(raw: dict, key: str) -> list[Target]:
    return [
        Target(
            name=str(t.get("name", "?")),
            titles=[str(x) for x in t.get("titles", [])],
            apps=[str(x) for x in t.get("apps", [])],
            urls=[str(x) for x in t.get("urls", [])],
        )
        for t in raw.get(key, [])
    ]


def parse_config(text: str) -> Config:
    raw = tomllib.loads(text)
    cfg = Config(targets=_targets(raw, "targets"), bonus_apps=_targets(raw, "bonus_apps"))
    for key in (
        "allowed_minutes", "learn_minutes", "warn_seconds", "idle_seconds",
        "pause_media_on_lock", "pause_minutes",
        "icon_free", "icon_locked", "icon_paused", "icon_learning",
        "icon_learning_paused", "show_time", "editor", "bonus_cards", "bonus_minutes",
        "gamification", "daily_goal_minutes", "gamification_popups", "show_level",
        "saber_idle_seconds", "saber_app_ids",
        "app_bonus_minutes", "app_bonus_reward", "app_bonus_idle_seconds",
        "anki_app_ids", "anki_desktop_id", "anki_collection", "anki_launch",
    ):
        if key in raw:
            setattr(cfg, key, raw[key])
    # Entsperren: was in der Datei steht, zählt. Steht keins von beiden da: 5 min.
    cfg.learn_minutes = float(raw["learn_minutes"]) if "learn_minutes" in raw else None
    cfg.min_cards = max(1, int(raw["min_cards"])) if "min_cards" in raw else None
    if cfg.learn_minutes is None and cfg.min_cards is None:
        cfg.learn_minutes = 5.0
    cfg.bonus_cards = max(1, int(cfg.bonus_cards))
    cfg.bonus_minutes = max(0.0, float(cfg.bonus_minutes))
    cfg.app_bonus_minutes = max(1.0, float(cfg.app_bonus_minutes))
    cfg.app_bonus_reward = max(0.0, float(cfg.app_bonus_reward))
    cfg.app_bonus_idle_seconds = max(5.0, float(cfg.app_bonus_idle_seconds))
    cfg.gamification = bool(cfg.gamification)
    cfg.daily_goal_minutes = max(0.0, float(cfg.daily_goal_minutes))
    cfg.saber_idle_seconds = max(5.0, float(cfg.saber_idle_seconds))
    cfg.pause_minutes = [int(m) for m in cfg.pause_minutes if int(m) > 0]
    return cfg


def add_missing_options(text: str) -> str:
    """Ergänzt in einer älteren Einstellungsdatei neue Optionen mit Standardwert.

    Die Zeilen kommen vor die erste Tabelle ([[targets]]), damit sie in TOML
    nicht zu einem Ziel gehören. Eigene Werte bleiben unverändert.
    """
    # learn_minutes/min_cards darf man absichtlich auskommentieren
    present = set(tomllib.loads(text)) | {"learn_minutes", "min_cards"}
    default_lines = DEFAULT_HEAD.splitlines()
    missing = []
    for i, line in enumerate(default_lines):
        key = line.split("=")[0].strip() if "=" in line and not line.lstrip().startswith("#") else ""
        if key and key not in present:
            comments = []
            j = i - 1
            while j >= 0 and default_lines[j].startswith("#") and not default_lines[j].startswith("# ---"):
                comments.insert(0, default_lines[j])
                j -= 1
            missing += comments + [line, ""]
    if not missing:
        return text
    if "app_bonus_minutes" not in present and "bonus_apps" not in present:
        # 0.6.0: Standard-Lern-App einmalig mitbringen. Wer sie später löscht, bekommt sie nicht wieder.
        text = text.rstrip("\n") + "\n\n" + DEFAULT_BONUS_APPS
    block = "# --- Neu hinzugekommene Einstellungen ---\n" + "\n".join(missing) + "\n"
    lines = text.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        if line.lstrip().startswith("["):
            return "".join(lines[:idx]) + block + "".join(lines[idx:])
    return text.rstrip("\n") + "\n\n" + block


_OLD_UNLOCK_COMMENTS = {
    "# Wie wird entsperrt?",
    '#   "time"  = nach einer Lernzeit (learn_minutes)',
    '#   "cards" = nach einer Anzahl beantworteter Karten (min_cards), ohne Zeitvorgabe',
    '#   "both"  = erst wenn beides erreicht ist',
    '# Lernzeit zum Entsperren (Minuten), gilt bei "time" und "both"',
    '# Mindestanzahl beantworteter Karten, gilt bei "cards" und "both"',
}
UNLOCK_HELP = [line for line in DEFAULT_CONFIG.splitlines() if line.startswith("#")
               and ("NICHT auskommentiert" in line or "->" in line)]


def migrate_unlock_mode(text: str) -> str:
    """Wandelt das alte `unlock_mode` (0.2.0) um: Nicht benutztes wird auskommentiert."""
    raw = tomllib.loads(text)
    if "unlock_mode" not in raw:
        return text
    mode = raw["unlock_mode"]
    off = {"time": "min_cards", "cards": "learn_minutes"}.get(mode)
    out: list[str] = []
    inserted = False
    for line in text.splitlines():
        stripped = line.strip()
        if re.match(r"^unlock_mode\s*=", stripped) or stripped in _OLD_UNLOCK_COMMENTS:
            continue
        key = re.match(r"^#?\s*(learn_minutes|min_cards)\s*=", stripped)
        if key and not inserted:
            out += UNLOCK_HELP
            inserted = True
        if key and key.group(1) == off and not stripped.startswith("#"):
            line = "# " + line
        if key and out and out[-1] == "" and re.match(r"^#?\s*(learn_minutes|min_cards)\s*=", out[-2] if len(out) > 1 else ""):
            out.pop()  # beide direkt untereinander
        out.append(line)
    result = re.sub(r"\n{3,}", "\n\n", "\n".join(out)) + "\n"
    return result


def upgrade_old_config(text: str) -> str:
    """Bringt Einstellungsdateien älterer Versionen auf den aktuellen Stand."""
    # 0.1/0.2: der Twitter-Ausdruck war wegen TOML-Escapes kaputt (\\b = Backspace)
    text = text.replace('"re:\\bTwitter\\b"', "'re:\\bTwitter\\b'")
    return migrate_unlock_mode(text)


def load_config(path: Path = CONFIG_FILE) -> Config:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(DEFAULT_CONFIG, encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    cfg = parse_config(text)  # Fehler erst melden, bevor etwas geändert wird
    updated = add_missing_options(upgrade_old_config(text))
    if updated != text:
        path.write_text(updated, encoding="utf-8")
        cfg = parse_config(updated)
    return cfg


def set_gamification(on: bool, path: Path = CONFIG_FILE) -> None:
    """Schaltet `gamification` in der Einstellungsdatei um, der Rest bleibt, wie er ist."""
    from .detect import set_options

    load_config(path)  # legt die Datei an und ergänzt fehlende Optionen
    text = path.read_text(encoding="utf-8")
    path.write_text(set_options(text, {"gamification": "true" if on else "false"}), encoding="utf-8")


def _toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:g}"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str):
        out = v.replace("\\", "\\\\").replace('"', '\\"')
        out = "".join(f"\\u{ord(ch):04x}" if ord(ch) < 0x20 else ch for ch in out)
        return '"' + out + '"'
    if isinstance(v, list):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    raise TypeError(type(v))


_OPTION_LINE = re.compile(r"^(?P<off>#\s*)?(?P<key>[a-z_]+)\s*=\s*(?P<value>[^#]*?)(?P<comment>\s+#.*)?$")


def fresh_config(keep_from: str | None = None) -> str:
    """Neue, aufgeräumte Einstellungsdatei. Mit keep_from werden deren Werte übernommen."""
    if keep_from is None:
        return DEFAULT_CONFIG
    old = tomllib.loads(upgrade_old_config(keep_from))
    lines = []
    for line in DEFAULT_HEAD.splitlines():
        m = _OPTION_LINE.match(line)
        if m:
            key, comment = m.group("key"), m.group("comment") or ""
            if key in old:
                line = f"{key} = {_toml_value(old[key])}{comment}"
            elif key in ("learn_minutes", "min_cards"):
                line = f"# {key} = {m.group('value').strip()}{comment}"
        lines.append(line)
    text = "\n".join(lines).rstrip("\n") + "\n\n"

    def blocks(key: str) -> str:
        out = []
        for t in old.get(key, []):
            b = [f"[[{key}]]"] + [f"{k} = {_toml_value(t[k])}" for k in ("name", "titles", "apps", "urls") if k in t]
            out.append("\n".join(b) + "\n")
        return "\n".join(out)

    if "bonus_apps" in old or "app_bonus_minutes" in old:
        text += DEFAULT_BONUS_APPS.partition("\n[[bonus_apps]]")[0] + "\n" + blocks("bonus_apps") + "\n"
    else:  # Einstellungen von vor 0.6.0: Standard-Lern-App mitbringen
        text += DEFAULT_BONUS_APPS
    return text + DEFAULT_TARGETS_HELP + blocks("targets")
