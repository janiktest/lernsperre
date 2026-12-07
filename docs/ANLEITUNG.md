# LernSperre – Anleitung

LernSperre zählt, wie lange du auf YouTube, Instagram, TikTok, Netflix, Reddit oder X/Twitter bist. Ist die erlaubte Zeit um, wird der Bildschirm gesperrt, bis du in Anki gelernt hast. Danach beginnt die erlaubte Zeit von vorn.

> LernSperre ist ein unabhängiges Projekt und nicht mit Anki oder Ankitects verbunden.

GitHub: <https://github.com/janiktest/lernsperre>

---

## 1. Installieren

1. Die neueste `lernsperre_…_all.deb` unter [Releases](https://github.com/janiktest/lernsperre/releases/latest) herunterladen.
2. Per Doppelklick installieren oder im Terminal:
   ```bash
   sudo apt install ./Downloads/lernsperre_*_all.deb
   ```
3. **Einmal ab- und wieder anmelden.** GNOME lädt neue Erweiterungen erst bei der nächsten Anmeldung. Danach startet LernSperre bei jeder Anmeldung von selbst.

Voraussetzungen: Ubuntu mit GNOME (ab GNOME 48, z. B. Ubuntu 26.04) und Anki als Flatpak (`net.ankiweb.Anki`). Eine normale Anki-Installation (`~/.local/share/Anki2`) wird auch gefunden.

**Update:** die neue .deb genauso installieren. Ob du dich danach neu anmelden musst oder `systemctl --user restart lernsperre` reicht, steht bei jedem [Release](https://github.com/janiktest/lernsperre/releases) und im [Changelog](../CHANGELOG.md). Deine Einstellungen bleiben erhalten, neue Optionen werden automatisch in deine Einstellungsdatei eingefügt.

**Entfernen:** `sudo apt remove lernsperre`

---

## 2. Das Panel-Symbol

Oben rechts in der GNOME-Leiste, links neben WLAN, Lautstärke und Akku, steht LernSperre:

| Anzeige | Bedeutung |
| --- | --- |
| `⏳ 12:34` | noch 12 min 34 s erlaubt (gelb ab der letzten Minute) |
| `☕ 9:59` | pausiert, noch 9:59 Pause |
| `🔒 4:12 ▶` | gesperrt, Lernzeit läuft gerade |
| `🔒 4:12 ⏸` | gesperrt, Lernzeit wartet (Anki nicht vorne oder keine Karte beantwortet) |
| `🔒 7/20` | gesperrt, 7 von 20 Karten beantwortet (Karten-Modus) |
| `⏳ 12:34 ⭐7` | dazu dein Level, wenn Gamification an ist (abschaltbar mit `show_level = false`) |
| `LS –` | LernSperre läuft nicht |

Die Emojis kannst du in den Einstellungen ändern.

### Menü (auf das Symbol klicken)

| Eintrag | Was passiert |
| --- | --- |
| Statuszeile | was gerade zählt und wie viel Zeit noch übrig ist |
| Anki öffnen | holt Anki nach vorne oder startet es |
| Sperre jetzt aktivieren | sperrt sofort, z. B. wenn du gleich lernen willst |
| Pausieren ▸ 15 / 30 / 60 Minuten | in dieser Zeit wird nichts gezählt (nicht während einer Sperre) |
| Pause beenden | zählt sofort wieder |
| Bonuszeit durch Lernen | Schalter: Ist er an, bringen freiwillig beantwortete Karten mehr erlaubte Zeit (siehe unten) |
| Gamification (Level & Pop-ups) | Schalter: Level, Serien, Erfolge und Pop-ups an oder aus (siehe Abschnitt 5) |
| ⭐ Level 7 · … ▸ | XP bis zum nächsten Level, Tagesziel, Serie, alle Erfolge, „Pop-ups ansehen“ und „Fortschritt zurücksetzen …“ |
| Zähler zurücksetzen | die erlaubte Zeit beginnt von vorn |
| Einstellungen | öffnet die Einstellungsdatei im Texteditor |
| Anleitung | diese Seite |
| GitHub-Seite | das Projekt auf GitHub |
| LernSperre beenden | beendet LernSperre bis zur nächsten Anmeldung (nicht während einer Sperre) |
| LernSperre starten | erscheint, wenn LernSperre nicht läuft |
| Dienst neu starten | führt `systemctl --user restart lernsperre` aus, z. B. nach einem Update ohne Änderung an der Erweiterung |
| Erweiterung neu laden | führt `gnome-extensions disable …` und `enable …` aus, z. B. wenn die Sperre hängt. Neuen Code nach einem Update lädt GNOME trotzdem erst beim Anmelden |

Bei den Einträgen, die einen Befehl ausführen, zeigt das Menü den Befehl an, wenn du mit der Maus darüberfährst.

---

## 3. Was gezählt wird

Die Zeit läuft, wenn

- ein **Ziel-Fenster vorne** ist (z. B. ein Firefox-Fenster mit „YouTube“ im Titel, oder eine App wie die Netflix-App), oder
- gerade **Video oder Ton von einem Ziel läuft**, auch wenn ein anderes Fenster vorne ist (z. B. YouTube-Musik im Hintergrund). Das erkennt LernSperre über MPRIS, die Wiedergabe-Schnittstelle, die auch die Medientasten benutzen.

Eine Minute vor der Sperre kommt eine Benachrichtigung.

Hinweis: Firefox zeigt im Fenstertitel nur den **aktiven Tab**. Ein YouTube-Tab im Hintergrund ohne Ton zählt nicht.

---

## 4. Die Sperre

- Ein Vollbild-Overlay liegt über allem, bei mehreren Bildschirmen über allen. Text und Knöpfe stehen nur auf dem Hauptbildschirm, die anderen werden abgedunkelt. **Nur Anki ist erlaubt.** Wechselst du zu einem anderen Fenster, kommt das Overlay sofort zurück.
- Laufende Wiedergabe (Video, Musik) wird pausiert.
- Mit **„Anki öffnen“** kommst du zu Anki. Läuft Anki schon, wird nur das Fenster nach vorne geholt. Das Deck wählst du in Anki selbst.
- Welches Anki gestartet wird, stellst du mit `anki_launch` ein (siehe [Welches Anki?](#welches-anki)).

### Wie du entsperrst

In den Einstellungen stehen `learn_minutes` und `min_cards` direkt untereinander. **Es zählt, was nicht auskommentiert ist** (`#` am Zeilenanfang = aus):

```toml
learn_minutes = 5      # Lernzeit in Minuten
# min_cards = 20       # Mindestanzahl beantworteter Karten
```

| In der Datei aktiv | Entsperrt, wenn … |
| --- | --- |
| nur `learn_minutes` (Standard) | du so lange gelernt hast. Die Lernzeit läuft nur, solange Anki vorne ist und du Karten beantwortest. Nach `idle_seconds` (60 s) ohne Antwort wartet sie. |
| nur `min_cards` | du so viele Karten beantwortet hast, egal wie lange es dauert. Antworten vom Handy (AnkiDroid/AnkiMobile) zählen auch, sobald sie synchronisiert sind. |
| beide | beides erreicht ist |
| keins von beiden | Standard: 5 Minuten Lernzeit |

Gezählt wird nur, was nach Beginn der Sperre beantwortet wurde. LernSperre liest dafür nur lesend in deiner Anki-Sammlung (Tabelle `revlog`). Es wird kein Anki-Add-on gebraucht und nichts in Anki verändert.

Während einer Sperre prüft LernSperre jede Sekunde. Solange die Anki-Desktop-App offen ist, sperrt sie ihre Datenbank. Dann kopiert LernSperre sie nach `~/.cache/lernsperre` (die große Datei einmal, die kleine `collection.anki2-wal` bei jeder Änderung) und liest die Kopie. Dort stehen auch deine neuesten Antworten, denn Anki schreibt jede Antwort zuerst in die WAL-Datei. Die Kopie wird nur gelesen, nie zurückgeschrieben und nach der Sperre gelöscht. Ankis Dateien und die Synchronisierung bleiben unberührt.

### Bonuszeit durch freiwilliges Lernen

Im Menü gibt es den Schalter **„Bonuszeit durch Lernen“** (oder `lernsperre bonus an` / `aus`). Ist er an, bringen je `bonus_cards` Karten (Standard 10), die du außerhalb einer Sperre in Anki beantwortest, `bonus_minutes` (Standard 5) mehr erlaubte Zeit. Es zählen nur Karten ab dem Einschalten bzw. ab dem letzten Entsperren. Die Restzeit kann dadurch auch über `allowed_minutes` steigen. Den Fortschritt zeigt die erste Zeile im Menü.

Damit Bonuszeit nicht nebenbei beim Schauen entsteht:
- Läuft gerade ein Ziel (z. B. YouTube vorne oder ein Video im Hintergrund), lässt sich der Modus nicht einschalten.
- Wird ein Ziel geöffnet oder spielt etwas ab, während er an ist, schaltet er sich sofort aus. Das gilt auch während einer Pause.
- Beginnt eine Sperre, schaltet er sich aus. Nach dem Entsperren kannst du ihn wieder einschalten.

In allen drei Fällen sagt dir eine Benachrichtigung, warum.

Nur solange der Schalter an ist, liest LernSperre auch außerhalb einer Sperre in Anki mit (über die Kopie in `~/.cache/lernsperre`). Ist er aus, passiert das nur während einer Sperre.

### Bonuszeit durch Lern-Apps und Lern-Webseiten

Ohne Schalter, immer außerhalb einer Sperre: Wer eine der Lern-Apps unter `[[bonus_apps]]` **aktiv** benutzt, sammelt Bonuszeit. Je `app_bonus_minutes` aktive Minuten (Standard 10) gibt es `app_bonus_reward` Minuten (Standard 4) mehr erlaubte Zeit. Angefangene Minuten bleiben erhalten, auch über eine Sperre hinweg. Standardmäßig ist nur **Saber** eingetragen.

Aktiv heißt: Die App ist vorne und du hast in den letzten `app_bonus_idle_seconds` (60 s) getippt, geschrieben oder die Maus bewegt (Eingabezeit von GNOME, Inhalte werden nicht gelesen). Läuft gleichzeitig ein Ziel, z. B. ein YouTube-Video im Hintergrund, zählt nichts. Während einer Sperre zählt nichts, dann ist ohnehin nur Anki erlaubt.

Den Fortschritt zeigt das Menü (✍ Saber: noch 6:20 bis +4 min Bonuszeit) und `lernsperre status`, bei jedem Gewinn kommt eine Benachrichtigung.

Weitere Apps oder Webseiten fügst du am Ende von `config.toml` hinzu, genau wie Ziele: Eine passt, wenn die App-ID / WM_CLASS einen der `apps` enthält oder der Fenstertitel einen der `titles` (bei Webseiten in Firefox der Seitentitel):

```toml
[[bonus_apps]]
name = "Saber"
apps = ["com.adilhanney.saber", "saber"]

[[bonus_apps]]
name = "Khan Academy"
titles = ["Khan Academy"]
```

Ausschalten: `app_bonus_reward = 0` oder alle `[[bonus_apps]]`-Blöcke löschen (sie kommen nicht wieder).

### Notfall

Unten auf dem Overlay ist **„Notfall: Sperre aufheben“**. Zweimal klicken hebt die Sperre auf, z. B. wenn Anki nicht startet. Ohne Overlay geht im Terminal `lernsperre reset`.

---

## 5. Gamification: Level, Serien und Erfolge

Ein Langzeitprojekt über mehrere hundert Stunden, freiwillig und ohne Strafen: Jede Minute, in der du **aktiv** in Anki oder Saber lernst, bringt 1 XP. Mit genug XP steigst du im Level, ab und zu gibt es einen neuen Rang (🌱 Neuling → 🃏 Karteikarten-Knappe → 🥷 Notiz-Ninja → 🧭 Wissens-Wanderer → 🧙 Gedächtnis-Magier → ⚒️ Synapsen-Schmied → 🏆 Lern-Legende → 👑 Großmeister des Wissens → 🚀 Unaufhaltsam).

An- und ausschalten: Schalter **„Gamification (Level & Pop-ups)“** im Menü, `lernsperre gamification an|aus` oder `gamification = true/false` in den Einstellungen. Ausschalten löscht nichts, dein Stand bleibt gespeichert.

**Was als aktiv zählt**

| App | aktiv, wenn … |
| --- | --- |
| Anki | Anki vorne ist und deine letzte beantwortete Karte höchstens `idle_seconds` (60 s) her ist, genau wie bei der Lernzeit in der Sperre. Dazu liest LernSperre nur lesend `revlog`, und zwar nur, solange Anki vorne ist (bei offenem Anki über die Kopie in `~/.cache/lernsperre`). |
| Saber | Saber vorne ist und du in den letzten `saber_idle_seconds` (60 s) etwas eingegeben hast: Tippen, Stift oder Maus. Die Zeit seit der letzten Eingabe kommt von GNOME selbst (`org.gnome.Mutter.IdleMonitor`), Inhalte werden nicht gelesen. Kann GNOME sie nicht liefern, zählt Saber, solange es vorne ist. |

Saber wird an der App-ID `com.adilhanney.saber` (Flatpak) bzw. `saber` erkannt (`saber_app_ids`). Steht bei dir etwas anderes, zeigt `lernsperre status` in der Zeile „Vorderes Fenster“, was du eintragen musst. Eine Pause von bis zu 3 Minuten unterbricht eine Lerneinheit nicht.

**Level:** Level n braucht insgesamt 12·n·(n−1) XP (Minuten plus Erfolgs-XP).

| Level | ungefähr nach | Rang ab hier |
| --- | --- | --- |
| 2 | 24 min | |
| 5 | 4 h | 🃏 Karteikarten-Knappe |
| 10 | 18 h | 🥷 Notiz-Ninja |
| 15 | 42 h | 🧭 Wissens-Wanderer |
| 20 | 76 h | 🧙 Gedächtnis-Magier |
| 25 | 120 h | ⚒️ Synapsen-Schmied |
| 30 | 174 h | 🏆 Lern-Legende |
| 40 | 312 h | 👑 Großmeister des Wissens |
| 50 | 490 h | 🚀 Unaufhaltsam |

**Tagesziel und Serie 🔥:** Schaffst du `daily_goal_minutes` (Standard 30) an einem Tag, gibt es ein Pop-up. An aufeinanderfolgenden Tagen wächst deine Serie. Reißt sie, beginnt einfach eine neue, dein Rekord bleibt.

**Erfolge (30):** Sie verteilen sich über Wochen und Monate, der erste kommt frühestens nach 90 Minuten am Stück oder 10 Stunden insgesamt. Jeder Erfolg bringt Extra-XP.

| Gruppe | Erfolge |
| --- | --- |
| Stunden insgesamt | 🧱 10 h, 🪜 25 h, 📚 50 h, 💯 100 h, 🎓 200 h, 🏛️ 300 h, 🏆 500 h |
| je App | 🃏 50 h / 🗃️ 150 h Anki, ✒️ 50 h / 📐 150 h Saber |
| Tage mit Tagesziel | 🎯 10, 📅 50, 🗓️ 100, 🌳 250 Tage |
| Serien | 🔥 7, 14, ☄️ 30, 🌋 60, 💎 100, 👑 365 Tage in Folge |
| am Stück | 🌊 Deep Work (90 min), 🏃 Marathon (3 h) |
| Wochen und Monate | 💪 10 h in einer Woche, 🌕 30 h in einem Monat |
| Vielseitig | 🔀 an 10 Tagen je 15 min Anki und Saber, 🌅 an 10 Tagen 15 min vor 7 Uhr, 🦉 an 10 Tagen 15 min nach 23 Uhr, 🏖️ 10 Wochenenden mit je 1 h |
| Comeback | 🔄 nach mindestens 7 Tagen Pause wieder das Tagesziel |

Bei noch gesperrten Erfolgen zeigen Menü und `lernsperre level` den Fortschritt, z. B. `37/100 h`.

**Pop-ups:** Level-ups (mit Fortschrittsbalken und Konfetti), Erfolge und das Tagesziel erscheinen oben in der Mitte und verschwinden nach ein paar Sekunden, ein Klick schließt sie sofort. Wie sie aussehen, zeigt „Pop-ups ansehen“ im Menü oder `lernsperre level demo`. Ohne Pop-ups: `gamification_popups = false`. Läuft die GNOME-Erweiterung nicht, kommen sie als normale Benachrichtigung.

**Dein Stand:** im Menü unter ⭐ Level oder ausführlich mit `lernsperre level` (inkl. der letzten 7 Tage und aller Erfolge).

**Neu anfangen:** „Fortschritt zurücksetzen …“ im Menü unter ⭐ Level (mit Bestätigungsdialog) oder `lernsperre level reset` (fragt nach, ohne Rückfrage: `--ja`). XP, Level, Serien und Erfolge stehen danach auf null, Restzeit und Sperre bleiben unberührt. Der alte Stand wird als `game_backup_<Zeit>` in `state.db` gesichert.

| Einstellung | Standard | Bedeutung |
| --- | --- | --- |
| `gamification` | `true` | an/aus |
| `daily_goal_minutes` | `30` | Tagesziel in Minuten (0 = kein Tagesziel) |
| `gamification_popups` | `true` | Pop-ups zeigen |
| `show_level` | `true` | `⭐7` oben im Panel |
| `saber_idle_seconds` | `60` | so lange nach der letzten Eingabe zählt Saber noch |
| `saber_app_ids` | `["com.adilhanney.saber", "saber"]` | woran Saber erkannt wird |

---

## 6. Einstellungen

Menü → **Einstellungen** öffnet `~/.config/lernsperre/config.toml` im Texteditor (oder im Terminal: `lernsperre edit`). **Nach dem Speichern werden die Änderungen automatisch übernommen**, ein Neustart ist nicht nötig. Ist die Datei fehlerhaft, gibt es eine Benachrichtigung, und die alten Einstellungen bleiben aktiv.

| Einstellung | Standard | Bedeutung |
| --- | --- | --- |
| `allowed_minutes` | `20` | erlaubte Zeit auf Zielen bis zur Sperre |
| `warn_seconds` | `60` | Warnung so viele Sekunden vorher (`0` = aus) |
| `learn_minutes` | `5` | Lernzeit zum Entsperren (auskommentieren = zählt nicht, siehe oben) |
| `min_cards` | auskommentiert | Mindestanzahl Karten zum Entsperren (aktiv = zählt) |
| `idle_seconds` | `60` | Lernzeit wartet, wenn so lange keine Karte beantwortet wurde |
| `pause_media_on_lock` | `true` | Wiedergabe bei der Sperre pausieren |
| `pause_minutes` | `[15, 30, 60]` | Auswahl im Menü „Pausieren“ |
| `bonus_cards` | `10` | so viele Karten bringen Bonuszeit (wenn der Schalter an ist) |
| `bonus_minutes` | `5` | so viele Minuten Bonuszeit |
| `app_bonus_minutes` | `10` | so viele aktive Minuten in Lern-Apps (`[[bonus_apps]]`) ... |
| `app_bonus_reward` | `4` | ... bringen so viele Minuten Bonuszeit (0 = aus) |
| `app_bonus_idle_seconds` | `60` | so lange nach der letzten Eingabe zählt eine Lern-App noch |
| `icon_free` | `"⏳"` | Panel-Emoji normal |
| `icon_locked` | `"🔒"` | Panel-Emoji bei Sperre |
| `icon_paused` | `"☕"` | Panel-Emoji bei Pause |
| `icon_learning` | `"▶"` | Lernzeit läuft |
| `icon_learning_paused` | `"⏸"` | Lernzeit wartet |
| `show_time` | `true` | Zeit neben dem Emoji anzeigen |
| `editor` | `""` | Programm für „Einstellungen“, z. B. `"gedit"`. Leer = Standard-Texteditor |
| `anki_app_ids` | `["net.ankiweb.Anki", "anki"]` | woran das Anki-Fenster erkannt wird |
| `anki_launch` | `""` | welches Anki gestartet wird: Befehl, Programm oder Ordner (siehe unten). Leer = über `anki_desktop_id` |
| `anki_desktop_id` | `"net.ankiweb.Anki.desktop"` | Desktop-Datei zum Starten, wenn `anki_launch` leer ist |
| `anki_collection` | `""` | Pfad zu `collection.anki2`, leer = automatisch (neuestes Profil) |

### Einstellungen zurücksetzen oder aufräumen

Nach ein paar Updates kann die Datei unübersichtlich werden, weil neue Optionen unten angehängt werden.

```bash
lernsperre reset-config --behalten   # neu und übersichtlich, deine Werte und Ziele bleiben
lernsperre reset-config              # alles auf Standard
```

Die alte Datei wird vorher als `~/.config/lernsperre/config.toml.bak-<Datum>` gesichert. Kommentare, die du selbst geschrieben hast, übernimmt `--behalten` nicht, die stehen aber im Backup.

### Welches Anki?

Hast du mehrere Anki-Installationen (z. B. Flatpak und den Installer von ankiweb.net), kann LernSperre das falsche starten. So stellst du das richtige ein:

```bash
lernsperre detect-ankis     # listet alle gefundenen Installationen mit Nummer
lernsperre use-anki 2       # Nummer 2 benutzen
```

`detect-ankis` sucht Flatpak, Snap, deb-Pakete, den Installer bzw. Launcher von ankiweb.net (`/usr/local/bin/anki`, `~/.local/share/AnkiProgramFiles`), `/opt/anki*`, pip/uv (`~/.local/bin/anki`) und AppImages in `~/Applications`, `~/Downloads` und `~`. Zu jeder Installation zeigt es den Datenordner und die Profile.

`use-anki` trägt `anki_launch` und `anki_collection` (zuletzt benutztes Profil) in deine Einstellungen ein. Von Hand geht es auch:

```toml
anki_launch = "flatpak run net.ankiweb.Anki"   # ein Befehl
anki_launch = "/usr/local/bin/anki"            # ein Programm
anki_launch = "~/Programme/anki-25.02"         # ein Ordner, in dem Anki liegt
```

### Ziele bearbeiten

Jedes Ziel ist ein `[[targets]]`-Block. Ein Ziel passt, wenn

- der **Fenstertitel** einen Eintrag aus `titles` enthält (Groß/klein egal; mit `re:` davor ein regulärer Ausdruck),
- die **App-ID oder WM_CLASS** einen Eintrag aus `apps` enthält (für native Apps), oder
- die **Adresse** zu `urls` passt (für eine spätere Browser-Erweiterung und Player, die ihre Adresse melden).

Beispiele:

```toml
[[targets]]
name = "Twitch"
titles = ["Twitch"]
urls = ["twitch.tv"]

[[targets]]
name = "Spotify"
apps = ["spotify"]
```

Ein Ziel entfernen: den ganzen Block löschen.

Titel, App-ID und WM_CLASS des Fensters, das gerade vorne ist, zeigt `lernsperre status` (Zeile „Vorderes Fenster“).

---

## 7. Befehle im Terminal

Tipp: `lernsperre ` tippen und zweimal **Tab** drücken, dann werden alle Befehle vorgeschlagen.

```text
lernsperre                 Zustand anzeigen
lernsperre status          verbleibende Zeit, was gerade zählt, Sperre
lernsperre lock            Sperre jetzt aktivieren
lernsperre pause [MIN]     MIN Minuten pausieren (Standard 30, nicht während einer Sperre)
lernsperre resume          Pause beenden
lernsperre bonus an|aus    Bonuszeit durch freiwilliges Lernen an- oder ausschalten
lernsperre level           Gamification: Level, XP, Tagesziel, Serie, Erfolge, letzte 7 Tage
lernsperre level demo      die Pop-ups einmal zeigen
lernsperre level reset     XP, Level, Serien und Erfolge auf null setzen (mit Sicherheitsabfrage)
lernsperre gamification an|aus
                           Gamification an- oder ausschalten
lernsperre reset           Zähler zurücksetzen bzw. Sperre aufheben (Notfall)
lernsperre edit            Einstellungen im Texteditor öffnen
lernsperre detect-ankis    alle Anki-Installationen suchen
lernsperre use-anki N      Installation Nr. N aus detect-ankis einstellen
lernsperre config          Pfad der Einstellungsdatei ausgeben
lernsperre reset-config    Einstellungen auf Standard zurücksetzen (Backup als config.toml.bak-…)
lernsperre reset-config --behalten
                           Datei neu und übersichtlich schreiben, deine Werte und Ziele bleiben
lernsperre reload          Einstellungen sofort neu laden (passiert sonst automatisch)
lernsperre quit            LernSperre beenden (bis zur nächsten Anmeldung)
lernsperre start           LernSperre wieder starten
lernsperre json            Zustand als JSON (zur Fehlersuche)
lernsperre run             im Vordergrund starten (zum Testen, vorher `lernsperre quit`)
lernsperre hilfe           Übersicht aller Befehle
```

Weitere nützliche Befehle:

```bash
journalctl --user -u lernsperre -f                          # Protokoll des Dienstes
systemctl --user status lernsperre                          # läuft der Dienst?
gnome-extensions info lernsperre@janiktest.github.io        # ist die Erweiterung an?
gnome-extensions enable lernsperre@janiktest.github.io      # Erweiterung einschalten
```

---

## 8. Wo liegt was?

| Pfad | Inhalt |
| --- | --- |
| `~/.config/lernsperre/config.toml` | deine Einstellungen |
| `~/.local/share/lernsperre/state.db` | Zähler, Ereignisse und dein Gamification-Stand (SQLite) |
| `/usr/lib/lernsperre/` | Programm |
| `/usr/share/gnome-shell/extensions/lernsperre@janiktest.github.io/` | GNOME-Erweiterung |
| `/usr/lib/systemd/user/lernsperre.service` | Autostart beim Anmelden |

---

## 9. Probleme

| Problem | Lösung |
| --- | --- |
| Kein Symbol oben rechts | einmal ab- und wieder anmelden; dann `gnome-extensions enable lernsperre@janiktest.github.io` |
| Symbol zeigt `LS –` | Menü → „LernSperre starten“ oder `lernsperre start` |
| Falsches Anki wird geöffnet | `lernsperre detect-ankis`, dann `lernsperre use-anki N` |
| Lernzeit läuft nicht, obwohl ich lerne | Anki muss vorne sein. `lernsperre status` zeigt, ob die Anki-Sammlung gefunden wurde; sonst in den Einstellungen `anki_collection` setzen |
| Eine Seite wird nicht erkannt | als Ziel mit einem Wort aus dem Fenstertitel eintragen |
| Etwas wird fälschlich gezählt | `lernsperre status` zeigt, welches Ziel zählt; den passenden Eintrag in `titles` genauer machen |

---

## Ehrlich gesagt

LernSperre ist eine **Selbstdisziplin-Sperre**, keine Kindersicherung. Wer die Erweiterung abschaltet, LernSperre beendet oder den Notausgang nimmt, kommt drum herum.
