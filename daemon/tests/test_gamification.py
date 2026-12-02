from datetime import datetime, timedelta

from lernsperre.config import DEFAULT_CONFIG, add_missing_options, parse_config, set_gamification
from lernsperre.gamification import Game, GameState, level_for_xp, rank_for_level, xp_for_level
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
    assert [xp_for_level(n) for n in (1, 2, 3, 5, 10)] == [0, 10, 30, 100, 450]
    assert level_for_xp(0) == 1 and level_for_xp(9.9) == 1 and level_for_xp(10) == 2
    assert level_for_xp(100) == 5
    assert rank_for_level(1)[0] == "Neuling" and rank_for_level(5)[0] == "Notiz-Ninja"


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


def test_first_minute_and_level_up():
    g = Game(daily_goal_minutes=0)
    popups = learn(g, ts(2026, 12, 1), 10)
    assert "Erfolg: Erste Schritte" in titles(popups)
    # 10 min + 5 XP Erfolg = 15 XP -> Level 2 (schon bei 5 min + 5 XP)
    ups = [p for p in popups if p.kind == "level_up"]
    assert [p.level for p in ups] == [2]
    assert g.level == 2
    # nicht doppelt
    assert "Erfolg: Erste Schritte" not in titles(learn(g, ts(2026, 12, 1, 13), 1))


def test_rank_change_is_announced():
    g = Game(daily_goal_minutes=0)
    popups = learn(g, ts(2026, 12, 1, 9), 40)  # 40 min + Erfolge -> Level 3+
    ups = [p for p in popups if p.kind == "level_up"]
    assert any("Karteikarten-Knappe" in p.text for p in ups)


def test_daily_goal_and_streak():
    g = Game(daily_goal_minutes=10)
    p1 = learn(g, ts(2026, 12, 1, 10), 10)
    assert "daily_goal" in kinds(p1)
    assert g.state.streak == 1
    assert "daily_goal" not in kinds(learn(g, ts(2026, 12, 1, 15), 5))  # nur einmal am Tag
    learn(g, ts(2026, 12, 2, 10), 10)
    p3 = learn(g, ts(2026, 12, 3, 10), 10)
    assert g.state.streak == 3
    assert "Erfolg: Funke" in titles(p3)
    assert g.current_streak(ts(2026, 12, 4, 8)) == 3  # heute noch nicht, gestern schon
    assert g.current_streak(ts(2026, 12, 5, 8)) == 0
    # gerissen: keine Strafe, neue Serie, Rekord bleibt
    p = learn(g, ts(2026, 12, 8, 10), 10)
    assert g.state.streak == 1 and g.state.best_streak == 3
    assert "Erfolg: Comeback" in titles(p)
    assert g.xp > 0


def test_double_goal():
    g = Game(daily_goal_minutes=5)
    p = learn(g, ts(2026, 12, 1, 10), 10)
    assert "Erfolg: Doppelt hält besser" in titles(p)


def test_session_achievements_and_gap():
    g = Game(daily_goal_minutes=0)
    start = ts(2026, 12, 1, 10)
    # 20 min, 2 min Pause (unterbricht nicht), 6 min -> Pomodoro
    learn(g, start, 20)
    p = learn(g, start + 20 * 60 + 120, 6)
    assert "Erfolg: Pomodoro" in titles(p)
    # lange Pause: neue Einheit
    learn(g, start + 3 * 3600, 1)
    assert g.state.session == 60


def test_allrounder_and_night_owl():
    g = Game(daily_goal_minutes=0)
    learn(g, ts(2026, 12, 1, 23, 10), 10, "anki")
    p = learn(g, ts(2026, 12, 1, 23, 30), 10, "saber")
    t = titles(learn(g, ts(2026, 12, 1, 23, 45), 0)) + titles(p)
    assert "Erfolg: Allrounder" in t
    assert "nachteule" in g.state.achievements


def test_state_roundtrip_and_snapshot():
    g = Game(daily_goal_minutes=30)
    now = ts(2026, 12, 1, 10)
    learn(g, now, 12, "saber")
    g2 = Game(30, GameState.from_dict(g.state_dict()))
    assert g2.xp == g.xp and g2.level == g.level
    snap = g2.snapshot(now + 12 * 60)
    assert snap["today"]["saber"] == 12 and snap["today_minutes"] == 12
    assert snap["level"] == g.level and 0 <= snap["progress"] < 1
    assert len(snap["achievements"]) == 20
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
