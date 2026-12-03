"""Kommandozeile: `lernsperre [run|status|lock|reset|reload|config]`."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys

# systemd vergibt dynamische Benutzer für Anmeldebildschirme (GDM ab Ubuntu 26.04,
# z. B. gdm-greeter) aus diesem Bereich. ConditionUser=!@system erfasst sie nicht.
GREETER_UIDS = range(60578, 60706)


def is_login_screen(uid: int) -> bool:
    return uid < 1000 or uid in GREETER_UIDS


HELP = """\
LernSperre – Befehle

  lernsperre                 Zustand anzeigen (wie: lernsperre status)
  lernsperre status          verbleibende Zeit, was gerade zählt, Sperre
  lernsperre lock            Sperre jetzt aktivieren
  lernsperre pause [MIN]     Zählen für MIN Minuten pausieren (Standard 30, nicht während einer Sperre)
  lernsperre resume          Pause beenden
  lernsperre bonus an|aus    Bonuszeit durch freiwilliges Lernen an- oder ausschalten
  lernsperre level           Gamification: Level, XP, Tagesziel, Serie, Erfolge, letzte 7 Tage
  lernsperre level demo      die Pop-ups einmal zeigen
  lernsperre level reset     XP, Level, Serien und Erfolge auf null setzen (mit Sicherheitsabfrage)
  lernsperre gamification an|aus
                             Gamification (Level, Pop-ups) an- oder ausschalten
  lernsperre reset           Zähler zurücksetzen bzw. Sperre aufheben (Notfall)
  lernsperre edit            Einstellungen im Texteditor öffnen
  lernsperre detect-ankis    alle Anki-Installationen suchen (Flatpak, Snap, deb, Installer, pip, AppImage)
  lernsperre use-anki N      Installation Nr. N aus detect-ankis für LernSperre einstellen
  lernsperre config          Pfad der Einstellungsdatei ausgeben
  lernsperre reset-config    Einstellungen auf Standard zurücksetzen (alte Datei wird als .bak gesichert)
  lernsperre reset-config --behalten
                             Datei neu und übersichtlich schreiben, deine Werte und Ziele bleiben
  lernsperre reload          Einstellungen sofort neu laden (passiert sonst automatisch)
  lernsperre quit            LernSperre beenden (bis zur nächsten Anmeldung)
  lernsperre start           LernSperre wieder starten
  lernsperre json            Zustand als JSON
  lernsperre run             Dienst im Vordergrund starten (zum Testen)
  lernsperre hilfe           diese Übersicht

Anleitung: https://github.com/janiktest/lernsperre/blob/main/docs/ANLEITUNG.md
GitHub:    https://github.com/janiktest/lernsperre

LernSperre ist ein unabhängiges Projekt und nicht mit Anki oder Ankitects verbunden.
"""


def _call(method: str, args=None):
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib

    from .service import BUS_NAME, IFACE, OBJECT_PATH

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    try:
        res = bus.call_sync(
            BUS_NAME, OBJECT_PATH, IFACE, method, args, None,
            Gio.DBusCallFlags.NO_AUTO_START, 2000, None,
        )
    except GLib.Error as e:
        if "ServiceUnknown" in e.message or "NameHasNoOwner" in e.message:
            print("LernSperre läuft nicht. Starten mit: lernsperre start", file=sys.stderr)
        else:
            msg = e.message.split(": ", 1)[1] if e.message.startswith("GDBus.Error:") and ": " in e.message else e.message
            print(f"Fehler: {msg}", file=sys.stderr)
        sys.exit(1)
    return res.unpack() if res is not None else ()


def _fmt(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def _bar(frac: float, width: int = 20) -> str:
    full = max(0, min(width, round(frac * width)))
    return "▰" * full + "▱" * (width - full)


def _num(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".") if x != int(x) else str(int(x))


def format_level(g: dict) -> str:
    if not g:
        return "Diese LernSperre-Version kennt noch keine Gamification.\n"
    lines = []
    if not g.get("enabled"):
        lines.append("Gamification ist aus. Einschalten: lernsperre gamification an\n")
    lines.append(f"⭐ Level {g['level']} – {g['rank_icon']} {g['rank']}")
    lines.append(f"   {_bar(g['progress'])} {g['level_xp']}/{g['level_need']} XP bis Level {g['level'] + 1} (gesamt {g['xp']} XP)")
    nr = g.get("next_rank")
    if nr:
        lines.append(f"   Nächster Rang: {nr['icon']} {nr['rank']} ab Level {nr['level']}")
    goal = g["goal_minutes"]
    today = g["today_minutes"]
    if goal:
        done = " ✓" if today >= goal else ""
        lines.append(f"🎯 Heute {today:g} von {goal:g} min{done}  (Anki {g['today']['anki']:g}, Saber {g['today']['saber']:g})")
    streak = g["streak"]
    lines.append(f"🔥 Serie: {streak} {'Tag' if streak == 1 else 'Tage'} (Rekord {g['best_streak']})")
    tot = g["total_minutes"]
    lines.append(f"⏱️  Gesamt: Anki {tot['anki'] / 60:.1f} h, Saber {tot['saber'] / 60:.1f} h · längste Lerneinheit {g['best_session_minutes']:g} min")
    if g.get("active_app"):
        lines.append(f"▶  Zählt gerade: {'Anki' if g['active_app'] == 'anki' else 'Saber'} (laufende Einheit {g['session_minutes']:g} min)")
    week = g.get("week") or []
    if week:
        top = max([m for _, m in week] + [goal or 1, 1])
        lines.append("\nLetzte 7 Tage:")
        for name, m in week:
            lines.append(f"   {name} {_bar(m / top, 15)} {m:.0f} min")
    ach = g.get("achievements") or []
    done = [a for a in ach if a["done"]]
    lines.append(f"\nErfolge ({len(done)}/{len(ach)}):")
    for a in ach:
        if a["done"]:
            lines.append(f"   {a['icon']} {a['title']} – {a['text']} ({a['date']})")
        else:
            prog = ""
            if a.get("target"):
                prog = f"  {_bar(a['value'] / a['target'], 10)} {_num(a['value'])}/{_num(a['target'])} {a['unit']}"
            lines.append(f"   🔒 {a['title']} – {a['text']}{prog}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(
        prog="lernsperre", description="LernSperre – Ablenkung sperren, in Anki lernen.",
        epilog="Alle Befehle: lernsperre hilfe",
    )
    ap.add_argument(
        "command", nargs="?", default="status",
        choices=["run", "status", "lock", "pause", "resume", "reset", "reload", "edit",
                 "config", "quit", "start", "json", "hilfe", "help", "detect-ankis", "use-anki", "reset-config", "bonus",
                 "level", "gamification"],
    )
    ap.add_argument("arg", nargs="?", default=None, help="Minuten für pause, Nummer für use-anki, an/aus für bonus und gamification, demo oder reset für level")
    ap.add_argument("--ja", action="store_true", help="bei level reset: ohne Rückfrage")
    ap.add_argument("--behalten", action="store_true", help="bei reset-config: eigene Werte und Ziele übernehmen")
    args = ap.parse_args(argv)
    args.number = None
    if args.arg is not None and args.command not in ("bonus", "gamification", "level"):
        try:
            args.number = int(args.arg)
        except ValueError:
            ap.error(f"{args.arg!r} ist keine Zahl")

    minutes = args.number if args.number is not None else 30
    if args.command == "reset-config":
        import shutil
        import time

        from .config import CONFIG_FILE, fresh_config, parse_config

        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        old = CONFIG_FILE.read_text(encoding="utf-8") if CONFIG_FILE.exists() else None
        if args.behalten and old is not None:
            try:
                new = fresh_config(old)
                parse_config(new)
            except Exception as e:  # noqa: BLE001
                print(f"Deine Datei ist fehlerhaft, Werte können nicht übernommen werden: {e}", file=sys.stderr)
                print("Ohne --behalten wird sie auf Standard zurückgesetzt.", file=sys.stderr)
                sys.exit(1)
        else:
            new = fresh_config()
        if old is not None:
            backup = CONFIG_FILE.with_name(f"config.toml.bak-{time.strftime('%Y%m%d-%H%M%S')}")
            shutil.copy2(CONFIG_FILE, backup)
            print(f"Alte Datei gesichert: {backup}")
        CONFIG_FILE.write_text(new, encoding="utf-8")
        print("Einstellungen neu geschrieben" + (" (deine Werte und Ziele übernommen)." if args.behalten else " (Standardwerte)."))
        print(f"Datei: {CONFIG_FILE}  – LernSperre übernimmt das automatisch.")
        return
    if args.command == "detect-ankis":
        from .config import load_config
        from .detect import detect, format_installs

        cfg = load_config()
        installs = detect()
        print(format_installs(installs), end="")
        current = cfg.anki_launch or f"automatisch über {cfg.anki_desktop_id}"
        print(f"Aktuell eingestellt: {current}")
        print(f"Anki-Sammlung:       {cfg.anki_collection or 'automatisch (zuletzt benutztes Profil)'}")
        if installs:
            print("\nAuswählen mit: lernsperre use-anki NUMMER")
    elif args.command == "use-anki":
        from .config import CONFIG_FILE, load_config
        from .detect import detect, set_options, toml_str

        installs = detect()
        if args.number is None or not 1 <= args.number <= len(installs):
            print(f"Bitte eine Nummer von 1 bis {len(installs)} angeben (siehe lernsperre detect-ankis).", file=sys.stderr)
            sys.exit(1)
        inst = installs[args.number - 1]
        load_config()  # legt die Datei an und ergänzt fehlende Optionen
        col = inst.newest_collection
        values = {
            "anki_launch": toml_str(inst.launch),
            "anki_collection": toml_str(str(col) if col else ""),
        }
        if inst.desktop_id:
            values["anki_desktop_id"] = toml_str(inst.desktop_id)
        CONFIG_FILE.write_text(set_options(CONFIG_FILE.read_text(encoding="utf-8"), values), encoding="utf-8")
        print(f"Eingestellt: {inst.kind} – {inst.launch}")
        print(f"Anki-Sammlung: {col or 'automatisch'}")
        if len(inst.profiles) > 1:
            print("Mehrere Profile gefunden, genommen wurde das zuletzt benutzte. Ändern über anki_collection in den Einstellungen.")
        print("LernSperre übernimmt das automatisch.")
    elif args.command in ("hilfe", "help"):
        print(HELP, end="")
    elif args.command == "start":
        import subprocess

        sys.exit(subprocess.call(["systemctl", "--user", "start", "lernsperre.service"]))
    elif args.command == "edit":
        import shutil
        import subprocess

        from .config import CONFIG_FILE, load_config

        cfg = load_config()
        for cmd in ([cfg.editor] if cfg.editor else []) + ["gnome-text-editor", "gedit", "xdg-open"]:
            if shutil.which(cmd.split()[0]):
                subprocess.Popen(cmd.split() + [str(CONFIG_FILE)])
                break
        else:
            print(CONFIG_FILE)
    elif args.command == "pause":
        import gi

        gi.require_version("GLib", "2.0")
        from gi.repository import GLib

        _call("Pause", GLib.Variant("(u)", (max(1, minutes),)))
        print(f"Pausiert für {minutes} min")
    elif args.command == "bonus":
        import gi

        gi.require_version("GLib", "2.0")
        from gi.repository import GLib

        if args.arg not in ("an", "aus", "on", "off"):
            print("Bitte: lernsperre bonus an  oder  lernsperre bonus aus", file=sys.stderr)
            sys.exit(1)
        on = args.arg in ("an", "on")
        _call("SetBonus", GLib.Variant("(b)", (on,)))
        print("Bonuszeit an" if on else "Bonuszeit aus")
    elif args.command == "gamification":
        import gi

        gi.require_version("GLib", "2.0")
        from gi.repository import GLib

        if args.arg not in ("an", "aus", "on", "off"):
            print("Bitte: lernsperre gamification an  oder  lernsperre gamification aus", file=sys.stderr)
            sys.exit(1)
        on = args.arg in ("an", "on")
        _call("SetGamification", GLib.Variant("(b)", (on,)))
        print("Gamification an – viel Spaß beim Leveln!" if on else "Gamification aus (dein Stand bleibt gespeichert)")
    elif args.command == "level":
        if args.arg == "demo":
            _call("DemoPopup")
            print("Pop-ups werden gezeigt")
            return
        if args.arg == "reset":
            (raw,) = _call("GetState")
            g = json.loads(raw).get("game") or {}
            done = sum(1 for a in g.get("achievements", []) if a["done"])
            mins = sum((g.get("total_minutes") or {}).values())
            print(f"Das setzt deine Gamification komplett zurück: Level {g.get('level', '?')}, "
                  f"{g.get('xp', 0)} XP, {mins / 60:.1f} h, {done} Erfolge, Serie {g.get('streak', 0)}.")
            print("Danach startest du bei Level 1. Der alte Stand bleibt als Sicherung in state.db.")
            if not args.ja:
                if not sys.stdin.isatty():
                    print("Ohne Terminal bitte: lernsperre level reset --ja", file=sys.stderr)
                    sys.exit(1)
                if input("Zum Bestätigen ja eintippen: ").strip().lower() != "ja":
                    print("Abgebrochen, nichts geändert.")
                    return
            _call("ResetGame")
            print("Zurückgesetzt. Willkommen bei Level 1!")
            return
        if args.arg not in (None, "demo", "reset"):
            print("Bitte: lernsperre level, lernsperre level demo oder lernsperre level reset", file=sys.stderr)
            sys.exit(1)
        (raw,) = _call("GetState")
        print(format_level(json.loads(raw).get("game") or {}), end="")
    elif args.command in ("resume", "quit"):
        _call({"resume": "Resume", "quit": "Quit"}[args.command])
        print("OK")
    elif args.command == "run":
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
        if is_login_screen(os.getuid()):
            logging.info("Anmeldebildschirm (UID %d): LernSperre läuft hier nicht", os.getuid())
            return
        from .service import Service

        Service().run()
    elif args.command == "config":
        from .config import CONFIG_FILE, load_config

        load_config()
        print(CONFIG_FILE)
    elif args.command in ("lock", "reset", "reload"):
        _call({"lock": "LockNow", "reset": "Reset", "reload": "Reload"}[args.command])
        print("OK")
    else:
        (raw,) = _call("GetState")
        s = json.loads(raw)
        if args.command == "json":
            print(json.dumps(s, indent=2, ensure_ascii=False))
            return
        print(f"LernSperre {s['version']}")
        print("Überwachung (GNOME-Erweiterung):", "aktiv" if s["monitoring"] else "MELDET SICH NICHT")
        if s.get("config_error"):
            print("EINSTELLUNGEN FEHLERHAFT:", s["config_error"])
        if s["mode"] == "locked":
            print(f"GESPERRT – Ziel: {s['unlock_goal']}")
            if s["unlock_mode"] in ("time", "both"):
                state = "läuft" if s["learning_active"] else "wartet, bis Anki vorne ist und du Karten beantwortest"
                print(f"  Lernzeit: noch {_fmt(s['learn_remaining'])} ({state})")
            if s["unlock_mode"] in ("cards", "both"):
                print(f"  Karten: {s['cards_done']} von {s['min_cards']}")
            if s["anki_collection"]:
                print("Anki-Sammlung:", s["anki_collection"])
            if s.get("anki_mode") == "kopie":
                print("Anki ist offen und sperrt seine Datenbank, gelesen wird eine Kopie in ~/.cache/lernsperre")
            if s.get("last_answer_ago") is not None:
                print(f"Letzte Antwort vor {s['last_answer_ago']} s")
            if s.get("anki_launch_argv"):
                print("Anki-Start:", " ".join(s["anki_launch_argv"]))
            if s["anki_note"]:
                print("Hinweis:", s["anki_note"])
        elif s["paused"]:
            print(f"Pausiert – noch {_fmt(s['paused_remaining'])}, danach noch {_fmt(s['remaining'])} erlaubt")
        else:
            print(f"Frei – noch {_fmt(s['remaining'])} von {_fmt(s['allowed'])} erlaubt")
        if s.get("bonus_on"):
            print(f"Bonuszeit an: {s['bonus_progress']} von {s['bonus_cards']} Karten bis +{s['bonus_minutes']:g} min"
                  + (f" (bisher +{s['bonus_gained_minutes']:g} min)" if s["bonus_gained_minutes"] else ""))
            if s["target"]:
                print(f"Zählt gerade: {s['target']} ({s['reason']})")
        fw = s.get("focused_window")
        if fw:
            print(f"Vorderes Fenster: {fw['title']} (App-ID: {fw['app_id'] or '–'}, WM_CLASS: {fw['wm_class'] or '–'})")
        for p in s["players"]:
            print(f"Wiedergabe: {p['name']} – {'läuft' if p['playing'] else 'pausiert'} – {p['title']}")
        g = s.get("game") or {}
        if g.get("enabled"):
            print(f"Level {g['level']} ({g['rank']}), heute {g['today_minutes']:g}/{g['goal_minutes']:g} min, "
                  f"Serie {g['streak']} – mehr mit: lernsperre level")
        print("\nAlle Befehle: lernsperre hilfe (oder: lernsperre + zweimal Tab)")


if __name__ == "__main__":
    main()
