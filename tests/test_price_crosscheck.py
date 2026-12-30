"""Task 002. Made-up prices only, no internet."""
import inspect
import json
import lzma
import struct
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

HOME = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HOME / "src"), str(HOME / "track2" / "src")]
import data as track2_data
import price_crosscheck as x

DAY = pd.Timestamp("2015-03-06")


def bi5(rows):
    return lzma.compress(b"".join(struct.pack(">IIIff", *r) for r in rows), format=lzma.FORMAT_ALONE)


def two_feeds(day=DAY, seed=0, shift=0, gap=0., noise=0.):
    """The same random walk seen by both feeds. HistData can be late, off in price, or noisy."""
    rng = np.random.default_rng([seed, day.year, day.month])
    t = pd.date_range(day + pd.Timedelta(hours=8), periods=180, freq="min")
    p = pd.Series(1200 + rng.normal(0, .5, 180).cumsum(), index=t)
    h = p.shift(shift).dropna() + gap
    return h + rng.normal(0, noise, len(h)) if noise else h, p


def test_mornings_are_the_ones_we_have_prices_for():
    assert len(x.MORNINGS) == 25 and "2009-03-06" not in x.MORNINGS     # HistData starts on 2009-03-15
    assert {pd.Timestamp(d).month for d in x.MORNINGS} == {3, 9}
    assert {pd.Timestamp(d).year for d in x.MORNINGS} == set(range(2009, 2022))


def test_hours_follow_new_york_daylight_saving():
    assert [h.hour for h in x.hours_utc("2015-03-06")] == [13, 14, 15]
    assert [h.hour for h in x.hours_utc("2015-09-04")] == [12, 13, 14]


def test_url_month_starts_at_zero():
    assert x.url(pd.Timestamp("2015-03-06 13:00")).endswith("/XAUUSD/2015/02/06/13h_ticks.bi5")


def test_decode_gives_new_york_time_and_dollars_with_ask_and_bid_the_right_way_round():
    t = x.decode(bi5([(61_500, 1200900, 1200400, 1., 1.)]), pd.Timestamp("2015-03-06 13:00"))
    assert t.index[0] == pd.Timestamp("2015-03-06 08:01:01.500")
    assert t.ask.iloc[0] == 1200.9 and t.bid.iloc[0] == 1200.4


def test_an_empty_hour_is_no_ticks_and_not_an_error():
    assert len(x.decode(b"", pd.Timestamp("2015-03-06 13:00"))) == 0


def test_minute_close_is_the_last_bid_and_empty_minutes_stay_empty():
    i = pd.DatetimeIndex(["2015-03-06 08:00:01", "2015-03-06 08:00:59", "2015-03-06 08:02:00"])
    m = x.minute_bids(pd.DataFrame({"ask": [2., 3., 4.], "bid": [1., 2., 3.]}, index=i))
    assert m.index.min() == pd.Timestamp("2015-03-06 08:00") and m.iloc[0] == 2 and m.iloc[2] == 3
    assert np.isnan(m.iloc[1])


def pairs(**k):
    return [two_feeds(pd.Timestamp(d), **k) for d in ("2015-03-06", "2015-09-04")]


def test_same_prices_pass():
    r = x.compare(pairs())
    assert r["best_shift"] == 0 and r["corr"] > .99 and r["gap"] < .01 and r["PASS"] is True


@pytest.mark.parametrize("problem,shift", [(dict(shift=60), 60), (dict(shift=1), 1), (dict(shift=-60), -60),
                                           (dict(gap=.6), 0), (dict(noise=.5), 0)])
def test_each_planted_problem_fails(problem, shift):
    r = x.compare(pairs(**problem))
    assert r["best_shift"] == shift and r["PASS"] is False


def test_one_shifted_morning_is_not_hidden_by_the_other():
    r = x.compare([two_feeds(DAY), two_feeds(pd.Timestamp("2015-09-04"), shift=60)])
    assert r["PASS"] is False


def test_too_little_overlap_is_a_fail_not_a_pass():
    h, d = two_feeds()
    assert x.compare([(h[:20], d)])["PASS"] is False
    assert x.compare([(h[:0], d)])["PASS"] is False


def test_moves_never_jump_across_a_missing_minute():
    h, d = two_feeds()
    h = h.drop(h.index[50])
    assert len(x.moves(h)) == 177


def test_spread_is_read_inside_the_minute_asked_for():
    i = pd.DatetimeIndex(["2015-03-06 08:29:10", "2015-03-06 08:30:00", "2015-03-06 08:30:30"])
    s = x.spreads(pd.DataFrame({"ask": [10.3, 12., 14.], "bid": [10., 10., 10.]}, index=i))
    assert s["08:29"].tolist() == pytest.approx([.3]) and s["08:30"].tolist() == [2., 4.] and len(s["09:30"]) == 0


# ---------- downloading politely ----------
class Site:
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), 0

    def __call__(self, url):
        self.calls += 1
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(a, Exception):
            raise a
        return a


H = pd.Timestamp("2015-03-06 13:00")


def test_429_stops_everything_without_a_second_request(tmp_path):
    site = Site((429, b""))
    with pytest.raises(x.TooFast):
        x.get_hour(H, tmp_path, fetch=site, sleep=lambda s: None)
    assert site.calls == 1 and not list(tmp_path.iterdir())


def test_a_saved_hour_is_never_asked_for_again(tmp_path):
    site, waits = Site((200, bi5([(0, 2, 1, 1., 1.)]))), []
    a = x.get_hour(H, tmp_path, fetch=site, sleep=waits.append)
    assert x.get_hour(H, tmp_path, fetch=site, sleep=waits.append) == a and site.calls == 1 and min(waits) >= 1


def test_a_hiccup_is_tried_again_but_not_for_ever(tmp_path):
    good = bi5([(0, 2, 1, 1., 1.)])
    assert x.get_hour(H, tmp_path / "a", fetch=Site((503, b""), OSError("slow"), (200, good)), sleep=lambda s: None) == good
    site = Site((503, b""))
    with pytest.raises(RuntimeError):
        x.get_hour(H, tmp_path / "b", fetch=site, sleep=lambda s: None)
    assert site.calls == 4


def test_a_broken_file_is_not_saved(tmp_path):
    with pytest.raises(RuntimeError):
        x.get_hour(H, tmp_path, fetch=Site((200, b"<html>busy</html>")), sleep=lambda s: None)
    assert not list(tmp_path.iterdir())


# ---------- the whole thing, and the copy that goes to Colab ----------
def test_run_reports_every_year_and_fails_the_bad_one(tmp_path):
    hist = {}
    for d in x.MORNINGS:
        day = pd.Timestamp(d)
        h, p = two_feeds(day, shift=60 if day.year == 2012 else 0)
        hist.setdefault(day.year, []).append(h)
        for hour in x.hours_utc(d):
            ny = hour.tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
            part = p[ny:ny + pd.Timedelta(minutes=59)]
            rows = [(int((t - ny).total_seconds() * 1000), round((v + .4) * 1000), round(v * 1000), 1., 1.) for t, v in part.items()]
            (tmp_path / x.file_name(hour)).write_bytes(bi5(rows))
    table, spread = x.run(lambda year: pd.concat(hist[year]), tmp_path, fetch=None, log=lambda *a: None)
    assert list(table.index) == list(range(2009, 2022)) and list(table.index[~table.PASS]) == [2012]
    assert spread.loc[2015, "08:30"] == pytest.approx(.4)


def test_clock_fix_is_the_same_as_track2():
    assert inspect.getsource(x.fix_clock) == inspect.getsource(track2_data.fix_clock)


def test_notebook_carries_exactly_this_code():
    nb = json.loads((HOME / "notebooks" / "xauusd_price_crosscheck.ipynb").read_text())
    cells = ["".join(c["source"]) for c in nb["cells"]]
    assert (HOME / "src" / "price_crosscheck.py").read_text().strip() in cells
