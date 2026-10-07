import datetime
import xml.etree.ElementTree as ET

import pytest
import pytz

from hdhomerun_epg import xmltv
from hdhomerun_epg.config import Settings
from hdhomerun_epg.xmltv import XMLTVGenerator

CHICAGO = pytz.timezone("America/Chicago")
SPORTS_IMG = "https://img.hdhomerun.com/titles/C191277EN186U.jpg"
MOVIE_IMG = "https://img.hdhomerun.com/titles/MV010471070000.jpg"


@pytest.fixture(autouse=True)
def chicago(monkeypatch):
    monkeypatch.setattr(xmltv, "LOCAL_TZ", CHICAGO)


def ts(year, month, day, hour, minute):
    """Epoch seconds for a Chicago wall-clock time."""
    return int(
        CHICAGO.localize(datetime.datetime(year, month, day, hour, minute)).timestamp()
    )


def airing(channel="9.1", title="NFL Football", **extra):
    start = ts(2026, 10, 4, 15, 0)
    data = {
        "GuideNumber": channel,
        "StartTime": start,
        "EndTime": start + 10800,
        "Title": title,
        "EpisodeTitle": "Minnesota Vikings at New York Giants",
        "Filter": ["Sports"],
        "ImageURL": SPORTS_IMG,
    }
    data.update(extra)
    return data


def build(programmes, **kwargs):
    if isinstance(programmes, dict):
        programmes = [programmes]
    epg = {"channels": [], "programmes": programmes}
    return ET.fromstring(XMLTVGenerator(**kwargs).generate(epg))


def episode_nums(root):
    return [
        (e.get("system"), e.text)
        for p in root.findall("programme")
        for e in p.findall("episode-num")
    ]


def serialized(root):
    return [ET.tostring(p) for p in root.findall("programme")]


# --- the five cases from the brief ---------------------------------------


def test_sports_without_episode_number_flag_on_gets_synthesized_number():
    root = build(airing(), inject_sports_episode=True)
    assert episode_nums(root) == [("onscreen", "S2026E1004200009")]


def test_sports_with_real_episode_number_flag_on_is_byte_identical():
    prog = airing(EpisodeNumber="S02E05")
    on = build(prog, inject_sports_episode=True)
    off = build(prog, inject_sports_episode=False)
    assert serialized(on) == serialized(off)
    # And it is the existing pair: the onscreen value and the derived xmltv_ns.
    assert episode_nums(on) == [("onscreen", "S02E05"), ("xmltv_ns", "1.4.0/0")]


def test_movie_without_episode_number_flag_on_is_unchanged():
    movie = airing(
        channel="5.4",
        title="Psych: The Movie",
        Filter=["Movies", "Comedy"],
        ImageURL=MOVIE_IMG,
    )
    on = build(movie, inject_sports_episode=True)
    off = build(movie, inject_sports_episode=False)
    assert serialized(on) == serialized(off)
    assert episode_nums(on) == []


def test_non_sports_non_movie_without_episode_number_flag_off_is_unchanged():
    news = airing(
        channel="11.1",
        title="KARE 11 News Sunrise",
        Filter=["News"],
        ImageURL="https://img.hdhomerun.com/titles/EP0000000001.jpg",
    )
    assert episode_nums(build(news, inject_sports_episode=False)) == []


def test_non_sports_non_movie_without_episode_number_flag_on_stays_unchanged():
    """Open design question, decided 2026-10-07: News and every other non-Sports
    category is out of scope for this change and is left as the feed has it.
    Flag ON must not touch it."""
    news = airing(
        channel="11.1",
        title="KARE 11 News Sunrise",
        Filter=["News"],
        ImageURL="https://img.hdhomerun.com/titles/EP0000000001.jpg",
    )
    on = build(news, inject_sports_episode=True)
    off = build(news, inject_sports_episode=False)
    assert serialized(on) == serialized(off)
    assert episode_nums(on) == []


# --- scope and number format ---------------------------------------------


def test_flag_off_adds_nothing_to_sports():
    assert episode_nums(build(airing(), inject_sports_episode=False)) == []


def test_simulcast_on_9_1_and_9_9_share_one_number():
    root = build([airing("9.1"), airing("9.9")], inject_sports_episode=True)
    nums = episode_nums(root)
    assert nums == [("onscreen", "S2026E1004200009")] * 2


def test_different_major_channel_same_kickoff_stays_separate():
    root = build([airing("4.1"), airing("9.1")], inject_sports_episode=True)
    assert [t for _, t in episode_nums(root)] == [
        "S2026E1004200004",
        "S2026E1004200009",
    ]


def test_two_digit_major_channel_and_year_taken_from_utc_start():
    # 2026-12-31 23:30 Chicago is already 2027-01-01 05:30 in UTC; UTC wins.
    prog = airing(
        "19.1", StartTime=ts(2026, 12, 31, 23, 30), EndTime=ts(2027, 1, 1, 2, 0)
    )
    assert episode_nums(build(prog, inject_sports_episode=True)) == [
        ("onscreen", "S2027E0101053019")
    ]


def test_movie_signal_beats_sports_category():
    for extra in ({"Filter": ["Sports", "Movies"]}, {"ImageURL": MOVIE_IMG}):
        assert episode_nums(build(airing(**extra), inject_sports_episode=True)) == []


def test_allowlisted_title_without_sports_category():
    prog = airing(Filter=["Football"])
    assert episode_nums(build(prog, inject_sports_episode=True)) == [
        ("onscreen", "S2026E1004200009")
    ]
    other = airing(title="Some Other Show", Filter=["Football"])
    assert episode_nums(build(other, inject_sports_episode=True)) == []


def test_allowlisted_title_with_movie_signal_is_not_injected():
    prog = airing(Filter=["Movies"], ImageURL=MOVIE_IMG)
    assert episode_nums(build(prog, inject_sports_episode=True)) == []


def test_non_numeric_guide_number_is_skipped_without_error():
    root = build(airing("abc"), inject_sports_episode=True)
    assert len(root.findall("programme")) == 1
    assert episode_nums(root) == []


def test_only_airings_that_qualify_differ_between_flag_on_and_off():
    feed = [
        airing("9.1"),  # qualifies
        airing("9.9", EpisodeNumber="S02E05"),  # real number
        airing("5.4", title="Psych: The Movie", Filter=["Movies"], ImageURL=MOVIE_IMG),
        airing(
            "11.1",
            title="KARE 11 News Sunrise",
            Filter=["News"],
            ImageURL="https://img.hdhomerun.com/titles/EP0000000001.jpg",
        ),
        airing("2.1", title="The Voice", Filter=["Series"], EpisodeNumber="S30E05"),
    ]
    on = serialized(build(feed, inject_sports_episode=True))
    off = serialized(build(feed, inject_sports_episode=False))
    assert [a != b for a, b in zip(on, off)] == [True, False, False, False, False]


# --- settings --------------------------------------------------------------


def test_setting_defaults_off(monkeypatch):
    monkeypatch.delenv("HDHOMERUN_SPORTS_EPISODE_INJECT", raising=False)
    s = Settings(_env_file=None)
    assert s.sports_episode_inject is False
    assert s.sports_episode_titles == "NFL Football,College Football"


def test_setting_reads_env_with_hdhomerun_prefix(monkeypatch):
    monkeypatch.setenv("HDHOMERUN_SPORTS_EPISODE_INJECT", "true")
    assert Settings(_env_file=None).sports_episode_inject is True


def test_generator_default_follows_setting(monkeypatch):
    monkeypatch.setattr(xmltv.settings, "sports_episode_inject", False)
    assert episode_nums(build(airing())) == []
    monkeypatch.setattr(xmltv.settings, "sports_episode_inject", True)
    assert episode_nums(build(airing())) == [("onscreen", "S2026E1004200009")]


def test_number_does_not_depend_on_container_timezone(monkeypatch):
    in_chicago = episode_nums(build(airing(), inject_sports_episode=True))
    monkeypatch.setattr(xmltv, "LOCAL_TZ", pytz.UTC)
    in_utc = episode_nums(build(airing(), inject_sports_episode=True))
    assert in_chicago == in_utc == [("onscreen", "S2026E1004200009")]
