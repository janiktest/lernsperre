from datetime import datetime, timedelta

from lernsperre.config import DEFAULT_CONFIG, add_missing_options, parse_config, set_gamification
from lernsperre.gamification import ACHIEVEMENTS, Game, GameState, level_for_xp, rank_for_level, xp_for_level
from lernsperre.matcher import Window, is_saber

CFG = parse_config(DEFAULT_CONFIG)


def ts(y, mo, d, h=12, mi=0):
    return datetime(y, mo, d, h, mi).timestamp()


def learn(game, start, minutes, app="anki"):
    popups = []
    for i in range(int(minutes * 60)):
        popups += game.tick(start + i, 1.0, app)
    return popups


def kinds(popups):
    return [p.kind for p in popups]


def titles(popups):
    return [p.title for p in popups]


def test_level_curve():
    assert [xp_for_level(n) for n in (1, 2, 5, 10, 20, 50)] == [0, 24, 240, 1080, 4560, 29400]
    assert level_for_xp(0) == 1 and level_for_xp(23.9) == 1 and level_for_xp(24) == 2
    # Langzeitprojekt: Level 50 erst nach knapp 500 Stunden
    assert level_for_xp(400 * 60) < 50 <= level_for_xp(500 * 60)
    assert rank_for_level(1)[0] == "Neuling" and rank_for_level(10)[0] == "Notiz-Ninja"
    assert rank_for_level(50)[0] == "Unaufhaltsam"


def test_only_active_time_counts():
    g = Game()
    start = ts(2026, 12, 1)
    for i in range(600):
        g.tick(start + i, 1.0, None)
    assert g.xp == 0
    learn(g, start, 1, "saber")
    assert g.state.total["saber"] == 60
    assert g.active_app == "saber"
    g.tick(start + 100, 1.0, "youtube")  # unbekannte App zählt nicht
    assert g.active_app is None and g.state.total["saber"] == 60


def test_big_jumps_do_not_count():
    g = Game()
    g.tick(ts(2026, 12, 1), 3600.0, "anki")  # Standby
    assert g.xp == 0


def test_first_hour_is_quiet():
    """In der ersten Stunde gibt es höchstens das Tagesziel und ein Level-up, keine Erfolge."""
    g = Game(daily_goal_minutes=30)
    popups = learn(g, ts(2026, 12, 1, 10), 60)
    assert "achievement" not in kinds(popups)
    assert [p.level for p in popups if p.kind == "level_up"] == [2]
    assert kinds(popups).count("daily_goal") == 1
    assert g.level == 2


def test_hours_achievement_and_rank():
    g = Game(daily_goal_minutes=0)
    g.state.total["anki"] = 10 * 3600 - 30
    g.state.level = g.level
    popups = learn(g, ts(2026, 12, 1, 10), 1)
    assert "Erfolg: Fundament" in titles(popups)
    assert "Fundament" not in " ".join(titles(learn(g, ts(2026, 12, 1, 11), 2)))  # nur einmal


def test_rank_change_is_announced():
    g = Game(daily_goal_minutes=0)
    g.state.total["anki"] = (xp_for_level(5) - 0.5) * 60
    g.state.level = 4
    popups = learn(g, ts(2026, 12, 1, 9), 1)
    ups = [p for p in popups if p.kind == "level_up"]
    assert ups and "Karteikarten-Knappe" in ups[0].text


def test_daily_goal_and_streak():
    g = Game(daily_goal_minutes=10)
    p1 = learn(g, ts(2026, 12, 1, 10), 10)
    assert "daily_goal" in kinds(p1)
    assert g.state.streak == 1
    assert "daily_goal" not in kinds(learn(g, ts(2026, 12, 1, 15), 5))  # nur einmal am Tag
    for d in range(2, 8):
        p = learn(g, ts(2026, 12, d, 10), 10)
    assert g.state.streak == 7
    assert "Erfolg: Wochenserie" in titles(p)
    assert g.current_streak(ts(2026, 12, 8, 8)) == 7  # heute noch nicht, gestern schon
    assert g.current_streak(ts(2026, 12, 9, 8)) == 0
    # gerissen: keine Strafe, neue Serie, Rekord bleibt
    p = learn(g, ts(2026, 12, 20, 10), 10)
    assert g.state.streak == 1 and g.state.best_streak == 7
    assert "Erfolg: Comeback" in titles(p)


def test_goal_days_achievement():
    g = Game(daily_goal_minutes=10)
    for d in range(1, 10):
        learn(g, ts(2026, 11, d * 2, 10), 10)  # jeden zweiten Tag, keine Serie
    p = learn(g, ts(2026, 11, 25, 10), 10)
    assert "Erfolg: Gewohnheit" in titles(p)


def test_session_achievement_and_gap():
    g = Game(daily_goal_minutes=0)
    start = ts(2026, 12, 1, 10)
    # 60 min, 2 min Pause (unterbricht nicht), 30 min -> Deep Work
    learn(g, start, 60)
    assert "deep_work" not in g.state.achievements
    learn(g, start + 60 * 60 + 120, 30)
    assert "deep_work" in g.state.achievements
    # lange Pause: neue Einheit
    learn(g, start + 5 * 3600, 1)
    assert g.state.session == 60


def test_time_of_day_and_allrounder_need_many_days():
    g = Game(daily_goal_minutes=0)
    for d in range(1, 10):
        learn(g, ts(2026, 11, d, 23, 10), 15, "anki")
        learn(g, ts(2026, 11, d, 12), 15, "saber")
    assert "nachteule" not in g.state.achievements and "allrounder" not in g.state.achievements
    learn(g, ts(2026, 11, 10, 23, 10), 15, "anki")
    learn(g, ts(2026, 11, 10, 12), 15, "saber")
    assert "nachteule" in g.state.achievements and "allrounder" in g.state.achievements


def test_progress_for_locked_achievements():
    g = Game()
    g.state.total["anki"] = 37 * 3600
    lst = {a["id"]: a for a in g.snapshot(ts(2026, 12, 1))["achievements"]}
    assert lst["std_100"]["value"] == 37 and lst["std_100"]["target"] == 100 and not lst["std_100"]["done"]
    assert lst["std_10"]["value"] == 10


def test_migration_keeps_minutes_and_rerates_achievements():
    old = {  # Stand aus 0.4.0: 50 min, leichte Erfolge, bonus_xp
        "total": {"anki": 2000.0, "saber": 1000.0},
        "days": {"2026-12-01": {"anki": 2000.0, "saber": 1000.0}},
        "bonus_xp": 30, "achievements": {"erste_minute": "2026-12-01", "pomodoro": "2026-12-01"},
        "level": 4, "streak": 1, "best_streak": 1, "last_goal_day": "2026-12-01",
        "best_session": 3000.0, "double_announced": "",
    }
    g = Game(30, GameState.from_dict(old), now=ts(2026, 12, 2))
    assert g.state.total == {"anki": 2000.0, "saber": 1000.0}
    assert g.state.achievements == {} and g.xp == 50
    assert g.level == 2 and g.state.level == 2  # kein Level-up-Pop-up nach dem Update
    assert learn(g, ts(2026, 12, 2, 10), 1) == []
    # schon verdiente schwere Erfolge bleiben erhalten
    old["total"] = {"anki": 11 * 3600.0, "saber": 0.0}
    g = Game(30, GameState.from_dict(old), now=ts(2026, 12, 2))
    assert "std_10" in g.state.achievements
    # neuer Stand wird nicht noch einmal umgestellt
    g2 = Game(30, GameState.from_dict(g.state_dict()))
    assert g2.state.achievements == g.state.achievements


def test_state_roundtrip_and_snapshot():
    g = Game(daily_goal_minutes=30)
    now = ts(2026, 12, 1, 10)
    learn(g, now, 12, "saber")
    g2 = Game(30, GameState.from_dict(g.state_dict()))
    assert g2.xp == g.xp and g2.level == g.level
    snap = g2.snapshot(now + 12 * 60)
    assert snap["today"]["saber"] == 12 and snap["today_minutes"] == 12
    assert snap["level"] == g.level and 0 <= snap["progress"] < 1
    assert snap["next_rank"]["rank"] == "Karteikarten-Knappe"
    assert len(snap["achievements"]) == len(ACHIEVEMENTS) >= 25
    week = g2.week(now)
    assert len(week) == 7 and week[-1][1] == 12


def test_week_spans_days():
    g = Game()
    learn(g, ts(2026, 11, 29, 10), 3)
    week = g.week(ts(2026, 12, 1, 10))
    day = (datetime(2026, 12, 1) - timedelta(days=2))
    assert week[4][0] == ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][day.weekday()]
    assert week[4][1] == 3


def test_config_defaults_and_saber_matcher():
    assert CFG.gamification is True and CFG.daily_goal_minutes == 30
    assert is_saber(CFG, Window(title="Notiz", app_id="com.adilhanney.saber", focused=True))
    assert not is_saber(CFG, Window(title="Saber – YouTube", app_id="firefox_firefox", focused=True))


def test_old_config_gets_gamification_options():
    old = DEFAULT_CONFIG.replace("gamification = true\n", "").replace("daily_goal_minutes = 30", "#")
    new = add_missing_options(old)
    cfg = parse_config(new)
    assert cfg.gamification is True and cfg.daily_goal_minutes == 30


def test_set_gamification(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(DEFAULT_CONFIG, encoding="utf-8")
    set_gamification(False, p)
    text = p.read_text(encoding="utf-8")
    cfg = parse_config(text)
    assert cfg.gamification is False and cfg.gamification_popups is True
    assert "# Aktive Minuten in Anki und Saber" in text  # Kommentare bleiben
    set_gamification(True, p)
    assert parse_config(p.read_text(encoding="utf-8")).gamification is True
