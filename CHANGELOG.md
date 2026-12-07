# Changelog

Jede Version hat eine Zeile **Nach dem Update**: was du nach dem Installieren der neuen .deb tun musst.

## 0.6.0 – 07.12.2026

**Nach dem Update:** ab- und wieder anmelden (GNOME-Erweiterung geändert).

- Neu: Bonuszeit durch Lern-Apps und Lern-Webseiten. Wer außerhalb einer Sperre eine Lern-App aktiv benutzt, bekommt je `app_bonus_minutes` aktive Minuten (Standard 10) `app_bonus_reward` Minuten (Standard 4) mehr erlaubte Zeit. Ohne Schalter, immer an.
- Standardmäßig ist nur Saber eingetragen. Weitere Apps oder Webseiten (über den Fenstertitel) kommen als `[[bonus_apps]]`-Blöcke in `config.toml`.
- Aktiv heißt: vorne und eine Eingabe in den letzten `app_bonus_idle_seconds` (60 s), wie bei Saber in der Gamification. Läuft gleichzeitig ein Ziel wie YouTube, zählt nichts.
- Fortschritt im Menü (✍) und in `lernsperre status`, eine Benachrichtigung bei jedem Gewinn.
- Die neuen Einstellungen und der Saber-Block werden einmalig in deine Datei eingefügt.

## 0.5.2 – 03.12.2026

**Nach dem Update:** ab- und wieder anmelden.

- Behoben: Nach jedem Login hat LernSperre 2,5 Minuten lang alle 5 Sekunden die Erweiterungen-App (`gjs … org.gnome.Shell.Extensions`) gestartet. Der Dienst fragt jetzt GNOME Shell direkt (Busname `org.gnome.Shell`) und startet dabei nichts mehr. Nach dem ersten erfolgreichen Login ist Ruhe.
- Eine selbst ausgeschaltete Erweiterung bleibt aus: LernSperre schaltet sie nur bei einer frischen Installation einmal ein, nicht wenn sie in GNOMEs Liste der ausgeschalteten Erweiterungen steht.
- Der Dienst startet nicht mehr auf dem Anmeldebildschirm (Systembenutzer wie `gdm`). Den alten Ordner `/var/lib/gdm3/seat0/config/lernsperre/` kannst du löschen, er stört aber nicht.

## 0.5.1 – 02.12.2026

**Nach dem Update:** ab- und wieder anmelden (GNOME-Erweiterung geändert).

- Neu: Gamification zurücksetzen, z. B. um nach 0.5.0 mit der höheren Schwierigkeit bei Level 1 anzufangen. Im Menü unter ⭐ Level „Fortschritt zurücksetzen …“ (mit Bestätigungsdialog) oder `lernsperre level reset` (fragt nach, `--ja` überspringt die Frage).
- Zurückgesetzt werden XP, Level, Serien und Erfolge. Restzeit und Sperre bleiben, der alte Stand wird in `state.db` gesichert.

## 0.5.0 – 02.12.2026

**Nach dem Update:** ab- und wieder anmelden (GNOME-Erweiterung geändert).

- Gamification ist jetzt ein Langzeitprojekt über mehrere hundert Stunden: Level n braucht 12·n·(n−1) XP (Level 10 nach 18 h, Level 30 nach 174 h, Level 50 nach 490 h), die Ränge sind entsprechend verteilt.
- 30 neue, schwerere Erfolge über Wochen und Monate: 10 bis 500 Stunden, 50/150 h je App, 10 bis 250 Tage mit Tagesziel, Serien bis 365 Tage, 90 min und 3 h am Stück, 10 h pro Woche, 30 h pro Monat, Allrounder, Frühaufsteher, Nachteule und Wochenend-Held je an 10 Tagen bzw. Wochenenden.
- Fortschritt bei gesperrten Erfolgen (z. B. `37/100 h`) und der nächste Rang stehen im Menü und in `lernsperre level`.
- Deine Lernminuten, Tage und Serien bleiben erhalten. Die bisherigen leichten Erfolge und ihre Extra-XP entfallen, Erfolge nach den neuen Regeln, die du schon geschafft hast, werden ohne Pop-up freigeschaltet. Dein Level wird dadurch niedriger.

## 0.4.0 – 01.12.2026

**Nach dem Update:** ab- und wieder anmelden (GNOME-Erweiterung geändert).

- Neu: Gamification (Standard an, abschaltbar im Menü, mit `lernsperre gamification an|aus` oder `gamification = false`). Aktive Minuten in Anki und Saber bringen XP und Level mit Rängen, ein Tagesziel (`daily_goal_minutes`, Standard 30) baut eine Serie 🔥 auf, dazu 20 Erfolge. Keine Strafen, eine gerissene Serie beginnt einfach neu.
- Pop-ups oben in der Mitte bei Level-up (mit Konfetti), Erfolgen und Tagesziel. Vorschau: „Pop-ups ansehen“ im Menü oder `lernsperre level demo`. Abschaltbar mit `gamification_popups = false`.
- Anki zählt als aktiv, wenn es vorne ist und die letzte Antwort höchstens `idle_seconds` her ist. Saber zählt, wenn es vorne ist und in den letzten `saber_idle_seconds` getippt, geschrieben oder die Maus bewegt wurde (Eingabezeit von GNOME).
- Level im Panel (`⭐7`, abschaltbar mit `show_level = false`), Details im Menü und mit `lernsperre level`.
- Die neuen Einstellungen werden automatisch in deine Datei eingefügt.

## 0.3.0 – 24.11.2026

**Nach dem Update:** ab- und wieder anmelden (GNOME-Erweiterung geändert).

- Neu: Bonuszeit durch freiwilliges Lernen. Schalter „Bonuszeit durch Lernen“ im Panel-Menü oder `lernsperre bonus an|aus`. Ist er an, bringen je `bonus_cards` Karten (Standard 10) außerhalb einer Sperre `bonus_minutes` (Standard 5) mehr erlaubte Zeit. Der Fortschritt steht oben im Menü und in `lernsperre status`.
- Der Modus lässt sich nicht einschalten, solange ein Ziel läuft, und schaltet sich aus, sobald ein Ziel geöffnet wird, etwas abspielt oder eine Sperre beginnt. Eine Benachrichtigung nennt jeweils den Grund.
- Die Kopie der Anki-Sammlung wird außerhalb einer Sperre nur benutzt, wenn der Schalter an ist.
- Die neuen Einstellungen `bonus_cards` und `bonus_minutes` werden automatisch in deine Datei eingefügt.

## 0.2.3 – 23.11.2026

**Nach dem Update:** `systemctl --user restart lernsperre` reicht (oder im Panel-Menü „Dienst neu starten“), kein Ab- und Anmelden nötig.

- Karten werden wieder genau gezählt, auch wenn Anki offen ist. Ein Deck öffnen zählt nicht mehr mit, Rückgängig zieht eine Antwort wieder ab. Dafür liest LernSperre während der Sperre eine Kopie der Anki-Sammlung in `~/.cache/lernsperre`. Die Kopie wird nie zurückgeschrieben und nach der Sperre gelöscht, Ankis Dateien und die Synchronisierung bleiben unberührt.

## 0.2.2 – 23.11.2026

**Nach dem Update:** `systemctl --user restart lernsperre` reicht (oder im Panel-Menü „Dienst neu starten“), kein Ab- und Anmelden nötig.

- Behoben: Karten in der Anki-Desktop-App wurden nicht gezählt, die Sperre zeigte „database is locked“. Anki sperrt seine Datenbank, solange es offen ist. LernSperre erkennt Antworten dann an Änderungen der Datei `collection.anki2-wal`. Die Kartenzahl ist in diesem Fall ungefähr (z. B. kann auch Rückgängig mitzählen).
- Während einer Sperre wird jede Sekunde geprüft.
- `lernsperre status` zeigt, ob genau oder ungefähr gezählt wird, und wann die letzte Antwort war.

## 0.2.1 – 23.11.2026

**Nach dem Update:** ab- und wieder anmelden (GNOME-Erweiterung geändert).

- Panel-Menü: „Dienst neu starten“ (`systemctl --user restart lernsperre`) und „Erweiterung neu laden“ (`gnome-extensions disable/enable`). Fährst du mit der Maus drüber, wird der Befehl angezeigt.
- Entsperren einfacher einstellen: `unlock_mode` fällt weg. Es zählt, was von `learn_minutes` und `min_cards` nicht auskommentiert ist (beide = beides nötig, keins = 5 min). Deine Datei wird automatisch umgestellt, ohne dass sich etwas ändert.
- `lernsperre reset-config` setzt die Einstellungen zurück, `lernsperre reset-config --behalten` schreibt sie neu und übersichtlich mit deinen Werten. Die alte Datei wird als `.bak` gesichert.
- Behoben: Das X/Twitter-Ziel hat „Twitter“ im Fenstertitel nicht erkannt.
- Tab-Vervollständigung im Terminal: `lernsperre ` und zweimal Tab zeigt alle Befehle (Bash und Zsh, ggf. neues Terminal öffnen)

## 0.2.0 – 23.11.2026

**Nach dem Update:** ab- und wieder anmelden (GNOME-Erweiterung geändert).

- Panel-Menü: Pausieren (15 / 30 / 60 min), Pause beenden, Einstellungen, Anleitung, GitHub-Seite, Beenden/Starten
- Entsperren nach Lernzeit, nach Anzahl Karten oder beidem (`unlock_mode`, `min_cards`)
- Emojis im Panel einstellbar
- Einstellungen werden nach dem Speichern automatisch übernommen, neue Optionen werden in deine Datei eingefügt
- Mehrere Bildschirme: Text der Sperre nur auf dem Hauptbildschirm, die anderen werden abgedunkelt
- Anki wählbar mit `anki_launch`; `lernsperre detect-ankis` und `lernsperre use-anki N`
- Neue Befehle: `pause`, `resume`, `edit`, `quit`, `start`, `hilfe`
- Anleitung in `docs/ANLEITUNG.md`

## 0.1.0 – 23.11.2026

**Nach der Installation:** ab- und wieder anmelden.

- Erste Version: Zeit auf YouTube, Instagram, TikTok, Netflix, Reddit und X/Twitter zählen, Warnung 1 min vorher, Sperre bis zum Lernen in Anki
- Restzeit oben im Panel
- .deb-Paket mit Autostart
