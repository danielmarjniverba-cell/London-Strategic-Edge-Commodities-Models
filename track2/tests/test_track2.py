import json
import numpy as np
import pandas as pd
import pytest
import data
import judge
import rules
import run
from fake import flat_day, market

A = dict(id="A", kind="breakout", start_min=5, stop_R=1.0, exit_min=60, min_surprise=0, families=["NFP", "CPI", "PCE"], why="x", approved="t")
B = dict(id="B", kind="fade", start_min=15, exit_min=60, min_surprise=0, families=["NFP", "CPI", "PCE"], why="x", approved="t")
Cc = {**B, "id": "C", "kind": "follow", "min_surprise": 1.0}
ts = pd.Timestamp
NFP = pd.Series({"2010-01": -20., "2009-12": -85.})


# ---------- clock ----------
@pytest.mark.parametrize("raw,true", [
    ("2019-11-01 07:30", "2019-11-01 08:30"), ("2021-11-05 07:30", "2021-11-05 08:30"), ("2020-03-11 07:30", "2020-03-11 08:30"),
    ("2009-03-20 07:30", "2009-03-20 08:30"), ("2018-11-02 08:30", "2018-11-02 08:30"), ("2009-10-30 08:30", "2009-10-30 08:30"),
    ("2019-11-08 08:30", "2019-11-08 08:30"), ("2019-07-05 08:30", "2019-07-05 08:30")])
def test_clock_fix_only_moves_the_bad_weeks(raw, true):
    assert data.fix_clock([ts(raw)])[0] == ts(true)


def test_sealed_years_are_refused(tmp_path):
    (tmp_path / "xau_m1_2022_p1of1.csv").write_text("2022.01.03,08:30,1,1,1,1,0\n")
    with pytest.raises(AssertionError, match="sealed"):
        data.load_prices(tmp_path)


# ---------- prices ----------
def test_prices_at_the_right_minutes():
    b = flat_day(range(1000, 1066))[None]               # minute -5 opens at 1000
    assert data.last_before(b, 0)[0] == 1005              # close of 08:29
    assert data.before_news(b)[0] == 1004                 # close of 08:28
    assert data.price_at(b, 15)[0] == 1020 and data.price_at(b, 60)[0] == 1065


def test_jump_inside_first_tick_counts_as_news():
    d = flat_day([1000] * 5 + [1010] * 61)
    d[4] = [1000, 1000, 1000, 1000]                     # 08:29 closed at 1000, 08:30 opened at 1010
    d[20:, :] = 1009                                    # slips back 1, still far above the pre-news price
    d[60:, :] = 1012
    assert rules.follow(d[None], np.array([3.]), Cc)[0] == 3    # long, because news pushed gold UP


def test_jump_that_starts_seconds_early_still_counts_as_news():   # the file's clock ran early on some days
    d = flat_day([1000] * 5 + [1009] * 61)
    d[4] = [1000, 1010, 1000, 1010]                     # the jump is stamped 08:29, then it slips back 1
    d[65] = 1012
    assert rules.follow(d[None], np.array([3.]), Cc)[0] == 1012 - 1009  # long: the news pushed gold UP


def test_side_is_decided_before_the_fill_price_is_seen():
    d = flat_day([1000] * 5 + [1002] * 61)              # up 2 on the news, still up at 08:44
    d[4] = 1000
    d[20:] = 999                                        # the 08:45 fill itself is below the pre-news price
    d[65] = 1005
    assert rules.follow(d[None], np.array([3.]), Cc)[0] == 1005 - 999   # still long: 08:45 was not known yet


def test_missing_minutes_use_the_past_never_the_future():
    b = flat_day(range(1000, 1066))[None].copy()
    b[0, 20] = np.nan
    assert data.price_at(b, 15)[0] == b[0, 19, data.C]
    b[0, 18:21] = np.nan
    assert np.isnan(data.price_at(b, 15)[0])


# ---------- rules ----------
def brk(opens, stop=3.):
    d = flat_day(opens)
    return rules.one_breakout(d, stop, d[65, 0], A, slip=0)


def test_breakout_trend_none_stop_gap():
    assert brk([1000] * 5 + [1000 + k for k in range(61)]) == 1060 - 1005
    assert np.isnan(brk([1000] * 66))
    assert brk([1000] * 5 + [1000, 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1006, 1004, 1002, 1000] + [1000] * 49) == -3
    d = flat_day([1000] * 5 + [1000, 1001, 1002, 1003, 1004, 1005] + [1007] * 55)
    d[20:] = 990                                        # opens far below the stop: loses more than the stop
    assert rules.one_breakout(d, 3., 990., A, slip=0) < -3


def test_stop_touched_in_the_entry_minute_is_a_loss():   # bug found in version 1
    d = flat_day([1000] * 5 + [1000, 1004, 1000, 1004, 1000] + [1002] * 56)
    d[12] = [1002, 1006, 1000.5, 1005]                  # breaks 1004, also trades 2 below entry+stop, closes high
    d[13:] = 1010
    assert rules.one_breakout(d, 2., 1010., A, slip=0) == -2


def test_both_sides_broken_in_one_minute_is_a_loss():
    d = flat_day([1000] * 5 + [1000, 1004, 1000, 1004, 1000] + [1002] * 56)
    d[12] = [1002, 1006, 998, 1005]
    assert rules.one_breakout(d, 2., 1010., A, slip=0) == -2
    assert rules.one_breakout(d, 20., 1010., A, slip=0) == -20  # even when the stop itself was not reached


def test_when_the_order_is_known_it_is_used():           # opened above the range, so we were long first
    d = flat_day([1000] * 5 + [1000, 1004, 1000, 1004, 1000] + [1006] * 56)
    d[9] = 1000
    d[10] = [1006, 1007, 999, 1005]                     # then dipped below the range low, stop (986) never touched
    assert rules.one_breakout(d, 20., 1010., A, slip=0) == 1010 - 1006
    down = flat_day([1000] * 5 + [1000, 1004, 1000, 1004, 1000] + [998] * 56)
    down[9] = 1000
    down[10] = [998, 1005, 997, 1000]
    assert rules.one_breakout(down, 20., 990., A, slip=0) == 998 - 990
    assert rules.one_breakout(d, 5., 1010., A, slip=0) == -5        # same day, tight stop: long at 1006, then stopped


def test_a_gap_through_the_range_fills_at_the_worse_price():
    d = flat_day([1000] * 5 + [1000, 1004, 1000, 1004, 1000] + [1007] * 56)
    d[9] = [1000, 1000, 1000, 1000]                     # range top is 1004, next minute opens at 1007
    assert rules.one_breakout(d, 3., 1010., A, slip=0) == 1010 - 1007


def test_stop_orders_pay_slippage():
    up = flat_day([1000] * 5 + [1000 + k for k in range(61)])
    assert rules.one_breakout(up, 3., 1060., A) == pytest.approx(55 - .1)       # one stop order: the entry
    d = flat_day([1000] * 5 + [1000, 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1006, 1004, 1002, 1000] + [1000] * 49)
    assert rules.one_breakout(d, 3., 1000., A) == pytest.approx(-3 - .2)        # two: entry and stop


def test_no_first_move_means_no_trade():
    assert np.isnan(rules.follow(flat_day([1000] * 66)[None], np.array([3.]), Cc)[0])


def test_fade_is_the_mirror_of_follow():
    days, bars = market(seed=3)
    f, g = rules.follow(bars, days.R.values, B), rules.fade(bars, days.R.values, B)
    assert np.allclose(f, -g, equal_nan=True)


# ---------- leaks: change the future, the decision must not change ----------
def scramble_after(bars, minute, seed=9):
    out, rng = bars.copy(), np.random.default_rng(seed)
    out[:, data.PRE + minute:] += rng.normal(0, 20, (len(bars), 1, 1))
    return out


def test_follow_side_ignores_everything_after_entry():
    days, bars = market(200, 0, seed=1)
    side = np.sign(data.last_before(bars, 15) - data.before_news(bars))
    b2 = scramble_after(bars, 15)                       # everything from the fill onward is new
    assert np.allclose(rules.follow(b2, days.R.values, Cc), side * (data.price_at(b2, 60) - data.price_at(b2, 15)))


def test_breakout_result_ignores_prices_after_a_stop_or_the_exit():
    r = {**A, "exit_min": 30}
    _, bars = market(300, 0, seed=2)
    x = rules.breakout(bars, np.full(300, 3.), r)
    assert np.allclose(x, rules.breakout(scramble_after(bars, 31), np.full(300, 3.), r), equal_nan=True)
    tight = rules.breakout(bars, np.full(300, .4), A)
    for i in np.where(np.isclose(tight, -.6))[0][:40]:  # stopped out: cut the day right after, still the same loss
        k = next(m for m in range(6, 61) if np.isclose(rules.one_breakout(np.where(np.arange(66)[:, None] < 5 + m, bars[i], np.nan), .4, 1300., A), -.6))
        assert rules.one_breakout(scramble_after(bars[i:i + 1], k)[0], .4, 5000., A) == pytest.approx(-.6)


def fake_calendar(n=30):
    t = pd.date_range("2010-01-08 08:30", periods=n, freq="28D").tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
    c = pd.DataFrame({"t": t, "ind": "Consumer Price Index (YoY)", "period": "Nov 2009", "impact": "HIGH", "cons": "0K",
                      "actual": [f"{v}K" for v in np.random.default_rng(0).integers(-90, 90, n)]})
    c["ny"] = c.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    return c


def test_surprise_uses_only_past_releases():
    c = fake_calendar()
    z = data.build_events(c, NFP).z_CPI
    assert z.isna().sum() == 12
    c2 = c.copy()
    c2.loc[20:, "actual"] = "9999K"
    assert np.allclose(data.build_events(c2, NFP).z_CPI.iloc[12:20], z.iloc[12:20])


def test_freak_months_do_not_hide_later_surprises():      # found in review: a 712K jobs miss scored as normal
    s = pd.Series(np.r_[np.random.default_rng(1).normal(0, 60, 40), 10_000, 9_000, np.random.default_rng(2).normal(0, 60, 5), -700])
    usual = data.normal_surprise(s)
    assert usual.iloc[:12].isna().all() and usual.iloc[12] == pytest.approx(s.iloc[:12].std())
    assert usual.iloc[40] < 80 and usual.iloc[-1] < 110      # plain standard deviation would say about 1,900
    assert abs(s.iloc[-1] / usual.iloc[-1]) > 6
    s2 = s.copy()
    s2.iloc[30:] = 1e6
    assert np.allclose(data.normal_surprise(s2).iloc[:31], usual.iloc[:31], equal_nan=True)     # past only


def test_jobs_number_goes_by_release_date_not_by_the_label():   # one label in the calendar says the wrong year
    q = one("Jul 2012", "2010-02-05 08:30", "Nonfarm Payrolls", "104K")
    assert data.first_published(q, "NFP", NFP).iloc[0] == -20e3


def test_R_ignores_today_and_the_future():
    idx = pd.date_range("2009-03-16", "2009-08-01", freq="min")
    w = np.random.default_rng(0).normal(0, .3, len(idx)).cumsum() + 900
    px = pd.DataFrame({"o": w, "h": w + .1, "l": w - .1, "c": w}, index=idx)
    day = ts("2009-06-10 08:30")
    c = fake_calendar(2)
    before = data.build_days(px, c, NFP)[0].R[day]
    px2 = px.copy()
    px2.loc[day:] *= 1.5
    assert data.build_days(px2, c, NFP)[0].R[day] == before
    d = data.build_days(px, c, NFP)[0]
    prev = d.index[d.index < day][-20:]
    assert before == pytest.approx(np.mean([abs(px.o[p + pd.Timedelta("60min")] - px.c[p - pd.Timedelta("2min")]) for p in prev]))


# ---------- whole pipeline on made-up markets ----------
def test_no_edge_in_means_no_edge_out():
    for r in (A, B, {**Cc, "min_surprise": 0}):
        days, bars = market(8000, 0, seed=5)
        x = judge.trades(days, bars, r, "event").gross
        assert abs(x.mean()) < 3.5 * x.std() / len(x) ** .5, r["id"]


def test_planted_edge_is_found_and_its_mirror_is_not():
    days, bars = market(seed=6, follow_edge=.8)
    C0 = {**Cc, "min_surprise": 0}
    x = judge.trades(days, bars, C0, "event").gross.mean()
    assert .6 < x < 1.0
    assert judge.judge(days, bars, C0, .3, 3)["SURVIVES"] and not judge.judge(days, bars, B, .3, 3)["SURVIVES"]


def test_cost_is_charged_once_per_trade():
    days, bars = market(seed=6)
    a, b = judge.judge(days, bars, B, 0., 3), judge.judge(days, bars, B, .6, 3)
    assert a["net"] - b["net"] == pytest.approx(.6 / 3) and a["gross"] == b["gross"]


def test_a_higher_try_count_raises_the_bar():
    x = np.random.default_rng(0).normal(.1, 1, 400)
    assert judge.bound(x, .05 / 12, 1) < judge.bound(x, .05 / 3, 1)


def test_luck_check_is_honest_when_big_losses_are_rare(monkeypatch):
    monkeypatch.setattr(judge, "BOOTSTRAPS", 2000)
    rng, fooled = np.random.default_rng(0), 0
    for i in range(400):                                # true average is exactly zero
        x = np.where(rng.random(121) < .06, -5., .35) + (.06 * 5 - .94 * .35) + rng.normal(0, .3, 121)
        fooled += judge.bound(x, .05 / 3, i) > 0
    assert fooled <= 8                                  # promise: 1.67%, so about 7. The simple bootstrap gives about 16


def test_judge_uses_the_try_count():
    days, bars = market(seed=6)
    assert judge.judge(days, bars, B, .3, 12)["lower_bound"] < judge.judge(days, bars, B, .3, 1)["lower_bound"]


def test_event_days_and_ordinary_days_never_mix():
    days, bars = market(100, 300, seed=1)
    ev, od = (judge.trades(days, bars, B, k) for k in ("event", "ordinary"))
    assert set(ev.index) == set(days.index[days.kind == "event"]) and set(od.index) == set(days.index[days.kind == "ordinary"])


def test_family_filter():
    days, bars = market(100, 0, seed=1)
    days.iloc[:40, days.columns.get_loc("fam")] = "NFP+PCE"
    assert len(judge.trades(days, bars, {**B, "families": ["PCE"]}, "event")) == 40


def test_missing_surprise_is_never_a_big_surprise():
    days, bars = market(seed=1)
    days["z_CPI"] = np.nan
    assert len(judge.trades(days, bars, Cc, "event")) == 0


# ---------- the try counter ----------
def log(chosen, path, code="code"):
    if not path.exists():
        path.write_text(",".join(run.FIELDS) + "\n")
    return run.log_tries(chosen, .6, path, code, "data")


def test_tries_are_counted_by_settings_not_by_name(tmp_path):
    p = tmp_path / "t.csv"
    assert log([A, B, Cc], p) == 3
    assert log([A], p) == 3                                             # same rule again is not a new try
    assert log([{**A, "id": "A9", "why": "other words"}], p) == 3       # renaming is not a new try
    assert log([{**A, "id": "A2", "stop_R": 2}], p) == 4
    assert len(run.read_log(p)) == 6


def test_changed_code_or_data_is_a_new_try(tmp_path):
    p = tmp_path / "t.csv"
    assert [log([A], p), log([A], p, "new code"), run.log_tries([A], .6, p, "new code", "new data")] == [1, 2, 3]


def test_a_missing_or_older_log_stops_everything(tmp_path):
    p = tmp_path / "trials.csv"
    with pytest.raises(AssertionError, match="missing"):
        run.log_tries([A], .6, p, "code", "data")
    log([A], p)
    (tmp_path / "result_A_B_try6_x.csv").write_text("x")
    with pytest.raises(AssertionError, match="older"):
        log([A], p)


def test_cost_cannot_be_set_below_the_agreed_one(monkeypatch, tmp_path):
    cfg = json.loads((run.HOME / "rules.json").read_text())
    (tmp_path / "rules.json").write_text(json.dumps({**cfg, "cost_usd": .3}))
    monkeypatch.setattr(run, "HOME", tmp_path)
    with pytest.raises(AssertionError, match="cost"):
        run.load_rules()


def test_the_limit_is_twelve(tmp_path):
    many = [{**A, "id": f"A{k}", "stop_R": 1 + k / 10} for k in range(13)]
    assert log(many[:12], tmp_path / "t.csv") == 12
    with pytest.raises(AssertionError, match="limit"):
        log(many[12:], tmp_path / "t.csv")


def test_tries_are_logged_before_any_result(monkeypatch, tmp_path):
    days, bars = market(80, 80)
    (tmp_path / "trials.csv").write_text(",".join(run.FIELDS) + "\n")
    monkeypatch.setattr(run, "LOG", tmp_path / "trials.csv")
    monkeypatch.setattr(run, "load_all", lambda: (None, days, bars))
    monkeypatch.setattr(run, "audit", lambda *a: None)
    monkeypatch.setattr(run, "load_rules", lambda: {"cost_usd": .6, "rules": [B]})
    monkeypatch.setattr(run.subprocess, "run", lambda *a, **k: type("ok", (), {"returncode": 0}))
    monkeypatch.setattr(run.sys, "argv", ["run.py", "run", "B", "--real"])

    def crash(*a):
        raise RuntimeError("boom")
    monkeypatch.setattr(run.judge, "judge", crash)
    with pytest.raises(RuntimeError):
        run.main()
    assert len(run.read_log(tmp_path / "trials.csv")) == 1


def test_counter_refuses_edits_and_unapproved(tmp_path):
    p = tmp_path / "t.csv"
    log([A], p)
    with pytest.raises(AssertionError, match="changed after"):
        log([{**A, "stop_R": 2}], p)
    with pytest.raises(AssertionError, match="not approved"):
        log([{**B, "approved": " "}], p)
    assert len(run.read_log(p)) == 1


@pytest.mark.parametrize("bad", [{"exit_min": 5}, {"exit_min": 90}, {"why": ""}, {"families": []}, {"kind": "magic"}, {"stop": 1}, {"start_min": 7.5}, {"start_min": 4}, {"families": ["CPI", "CPI"]}])
def test_bad_rules_are_refused(bad):
    with pytest.raises(AssertionError):
        rules.check_rule({**A, **bad})


def test_the_real_rules_file_is_valid():
    assert {r["id"] for r in run.load_rules()["rules"]} >= {"A1", "B1", "C1"}


# ---------- calendar and day filters ----------
def cal(*rows):
    c = pd.DataFrame(rows, columns=["t", "ind", "period", "impact", "actual", "cons"])
    c["t"] = pd.to_datetime(c.t)
    c["ny"] = c.t.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    return c


def test_units():
    assert [data.to_number(x) for x in ("-659K", "1.2M", "-41.58B$", "0.30%", "+0.10%", "1,000")] == [-659e3, 1.2e6, -41.58e9, .3, .1, 1000]
    assert np.isnan(data.to_number("–"))


def test_calendar_time_becomes_new_york_time(tmp_path):
    f = tmp_path / "c.csv"
    f.write_text("t,ind,impact\n2015-01-09 13:30:00,x,HIGH\n2015-07-02 12:30:00,x,HIGH\n")
    assert data.load_calendar(f).ny.dt.strftime("%H:%M").tolist() == ["08:30", "08:30"]
    f.write_text("t,ind,impact\n2022-01-07 13:30:00,x,HIGH\n")
    with pytest.raises(AssertionError, match="sealed"):
        data.load_calendar(f)


def one(period, ny, ind, actual="0.10%"):
    q = cal((ts(ny) + pd.Timedelta(hours=5), ind, period, "HIGH", actual, "0.1%"))
    q["month"] = pd.to_datetime(q.period, format="%b %Y")
    return q


def test_only_first_published_numbers_are_used():         # leak found in review: the calendar held later revisions
    f = data.first_published
    assert f(one("Dec 2009", "2010-01-08 08:30", "Nonfarm Payrolls", "-150K"), "NFP", NFP).iloc[0] == -85e3
    core = "Core Personal Consumption Expenditures - Price Index (MoM)"
    assert np.isnan(f(one("Dec 2011", "2012-01-30 08:30", core), "PCE", NFP).iloc[0])
    assert f(one("Dec 2015", "2016-02-01 08:30", core), "PCE", NFP).iloc[0] == .1
    assert np.isnan(f(one("Dec 2010", "2011-01-14 08:30", "Consumer Price Index (MoM)"), "CPI", NFP).iloc[0])
    assert f(one("Dec 2010", "2011-01-14 08:30", "Consumer Price Index (YoY)"), "CPI", NFP).iloc[0] == .1


def test_the_bls_file():
    n = data.load_nfp_first(run.HOME / "reference" / "nfp_first_estimates.csv")
    assert list(n.index) == [str(m) for m in pd.period_range("2008-12", "2021-12", freq="M")]
    assert n["2009-12"] == -85 and n["2020-03"] == -701 and n["2020-04"] == -20537


def test_newest_month_wins_when_two_are_released_together():
    base = fake_calendar(13)[["t", "ind", "period", "impact", "actual", "cons"]].values.tolist()
    t = pd.Timestamp("2011-06-15 12:30")
    c = cal(*base, (t, "Consumer Price Index (YoY)", "May 2011", "HIGH", "50K", "0K"), (t, "Consumer Price Index (YoY)", "Apr 2011", "HIGH", "0K", "0K"))
    assert data.build_events(c, NFP).z_CPI.iloc[-1] > 0


def test_a_rule_only_reacts_to_surprises_in_its_own_families():
    days, bars = market(50, 0)
    days["fam"], days["z_CPI"], days["z_NFP"] = "CPI+NFP", 3., .1
    assert len(judge.trades(days, bars, {**Cc, "families": ["NFP"]}, "event")) == 0
    assert len(judge.trades(days, bars, {**Cc, "families": ["CPI"]}, "event")) == 50
    days["z_CPI"] = .99
    assert len(judge.trades(days, bars, {**Cc, "families": ["CPI"]}, "event")) == 0


def test_day_filters():
    idx = pd.date_range("2015-01-01", "2015-03-31", freq="min")
    w = np.random.default_rng(0).normal(0, .3, len(idx)).cumsum() + 1200
    px = pd.DataFrame({"o": w, "h": w + .1, "l": w - .1, "c": w}, index=idx)
    px = px.drop(px.loc["2015-03-03 08:40":"2015-03-03 08:45"].index)            # 6 of 66 minutes gone
    ind = "Consumer Price Index (YoY)"
    c = cal(("2015-03-02 13:30", ind, "Jan 2015", "HIGH", "1%", "1%"), ("2015-03-03 13:30", ind, "Feb 2015", "HIGH", "1%", "1%"),
            ("2015-03-04 13:30", ind, "Feb 2015", "HIGH", "1%", "1%"), ("2015-03-04 14:00", "Chair speaks", "–", "HIGH", "–", "–"),
            ("2015-03-06 13:15", "Small thing", "–", "LOW", "–", "–"), ("2015-03-02 15:00", "ISM", "–", "HIGH", "–", "–"),
            ("2015-03-10 12:30", ind, "Feb 2015", "HIGH", "1%", "1%"), ("2015-03-10 13:30", "President speaks", "–", "HIGH", "–", "–"),
            ("2015-03-11 13:30", "President speaks", "–", "HIGH", "–", "–"), ("2015-03-13 13:29", "Small thing", "–", "LOW", "–", "–"))
    k = data.build_days(px, c, NFP)[0].kind
    assert k["2015-03-02 08:30"] == "event"         # the 10:00 release is after our exit
    assert k["2015-03-03 08:30"] == "skip"          # price gap
    assert k["2015-03-04 08:30"] == "skip"          # other big news at 09:00
    assert k["2015-03-05 08:30"] == "skip"          # Thursday
    assert k["2015-03-06 08:30"] == "skip"          # not a quiet day
    assert k["2015-03-09 08:30"] == "ordinary"
    assert k["2015-03-10 08:30"] == "event" and k["2015-03-11 08:30"] == "ordinary"     # news at 09:30 sharp: we are out
    assert k["2015-03-13 08:30"] == "skip"


# ---------- each of the five checks can fail a rule on its own ----------
def verdict(monkeypatch, gross, hold=0., ordinary=0., R=1., cost=.1, n=400):
    idx = pd.date_range("2010-01-01", "2021-01-01", periods=n)
    noise = np.tile([-.5, .5], n // 2)
    make = {"event": pd.DataFrame({"gross": np.asarray(gross) + noise, "hold": hold, "R": R}, index=idx),
            "ordinary": pd.DataFrame({"gross": ordinary + noise, "hold": 0., "R": R}, index=idx)}
    monkeypatch.setattr(judge, "trades", lambda d, b, r, kind: make[kind])
    out = judge.judge(None, None, B, cost, 3)
    return out["SURVIVES"], [k[0] for k, v in out.items() if k[0].isdigit() and not v]


def test_five_checks(monkeypatch):
    n, late = 400, pd.date_range("2010-01-01", "2021-01-01", periods=400) >= judge.SPLIT
    assert verdict(monkeypatch, np.full(n, .5)) == (True, [])
    assert verdict(monkeypatch, np.full(n, .5), cost=.6) == (False, ["1", "2"])
    assert verdict(monkeypatch, np.where(late, 1.5, 0.)) == (False, ["2"])
    assert verdict(monkeypatch, np.full(n, .5), ordinary=.6) == (False, ["4"])
    assert verdict(monkeypatch, np.full(n, .5), hold=.6) == (False, ["5"])
    assert verdict(monkeypatch, np.full(n, .03), cost=.01) == (False, ["3"])
    assert verdict(monkeypatch, np.full(50, .5), n=50)[0] is False      # fewer than 30 trades in a half


def test_verdict_words(monkeypatch):
    def word(*a, **k):
        verdict(monkeypatch, *a, **k)
        return judge.judge(None, None, B, k.get("cost", .1), 3)["verdict"]
    n = 400
    assert word(np.full(n, .5)) == "STRONG PASS"                    # clear profit even after cost
    assert word(np.full(n, .12)) == "WEAK PASS"                     # real effect, but not proven to beat the cost
    assert word(np.full(n, .02), cost=.01) == "NOT PROVEN"
    assert word(np.full(n, 0.)) == "NOT PROVEN" or word(np.full(n, 0.)) == "RULED OUT"
    assert word(np.full(n, -.1)) == "RULED OUT"                     # loses after cost even in a lucky draw
    assert word(np.full(50, .5), n=50) == "NOT JUDGED"


def test_running_rules_one_by_one_does_not_lower_the_bar():
    assert judge.level(1) == judge.level(3) == .05 / 3 and judge.level(12) == .05 / 12


# ---------- the plan's first question, asked before any rule ----------
def news_market(at_once, later, n=400, seed=3):
    """at_once / later: how strongly a higher-than-expected number moves gold, in R, before and after 08:45."""
    days, bars = market(n, 50, seed=seed)
    z = np.random.default_rng(seed).normal(size=len(days))
    days["z_CPI"] = np.nan
    days["z_NFP"], days["fam"] = z, np.where(days.kind == "event", "NFP", None)
    push = np.zeros((len(days), 66))
    push[:, data.PRE:data.PRE + 15] = (at_once * z * 3 / 15)[:, None]
    push[:, data.PRE + 15:data.PRE + 60] = (later * z * 3 / 45)[:, None]
    after = push.cumsum(axis=1)
    bars[:, :, data.O] += after - push
    bars[:, :, data.C] += after
    return days, bars


def test_health_check_sees_a_real_news_reaction_and_no_fake_one():
    q = judge.first_question(*news_market(-.8, 0.))
    assert q.loc["NFP", "at_once"] < -.3 and q.loc["NFP", "at_once_p"] < .01
    assert abs(q.loc["ALL", "later"]) < .12 and q.loc["ALL", "later_p"] > .02
    assert judge.first_question(*news_market(0., 0.)).loc["NFP", "at_once_p"] > .02


def test_first_question_finds_a_planted_later_move():
    q = judge.first_question(*news_market(0., .8))
    assert q.loc["ALL", "later"] > .2 and q.loc["ALL", "later_p"] < .01


def test_first_question_ignores_ordinary_days_and_missing_surprises():
    days, bars = news_market(-.8, 0.)
    days.iloc[:100, days.columns.get_loc("z_NFP")] = np.nan
    assert judge.first_question(days, bars).loc["ALL", "n"] == 300


def test_too_few_releases_gives_no_answer_instead_of_a_wild_one():
    days, bars = news_market(-.8, 0., n=20)
    q = judge.first_question(days, bars)
    assert q.loc["NFP", "n"] == 20 and "later" not in q.columns


def test_one_monster_surprise_does_not_decide_the_answer():
    days, bars = news_market(-.8, 0.)
    q = judge.first_question(days, bars).loc["NFP", "at_once"]
    days.iloc[0, days.columns.get_loc("z_NFP")] = 68.
    assert abs(judge.first_question(days, bars).loc["NFP", "at_once"] - q) < .02


def test_break_even_cost_is_where_profit_is_zero():
    days, bars = market(seed=6, follow_edge=.8)
    days["R"] = np.random.default_rng(0).uniform(2, 5, len(days))
    C0 = {**Cc, "min_surprise": 0}
    room = judge.judge(days, bars, C0, .6, 3)["break_even_cost_usd"]
    assert room > .6 and judge.judge(days, bars, C0, room, 3)["net"] == pytest.approx(0, abs=1e-9)


def test_the_range_around_net_is_centred_and_shrinks_with_more_trades():
    small, big = (judge.judge(*market(n, 200, seed=8), {**Cc, "min_surprise": 0}, .6, 3) for n in (200, 3000))
    for x in (small, big):
        assert x["net_low"] < x["net"] < x["net_high"]
    assert big["net_high"] - big["net_low"] < .5 * (small["net_high"] - small["net_low"])


def test_python_dash_O_cannot_switch_the_guards_off():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-O", str(run.HOME / "src" / "run.py"), "list"], capture_output=True, text=True)
    assert r.returncode != 0 and "-O" in r.stderr
