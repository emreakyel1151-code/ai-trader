"""2.0 regresyon testleri. Dış bağlantı ve kullanıcı dosyasına yazma yok."""

import json
import math
import unittest
from io import BytesIO
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

import analiz
import market
import trader as tr
import strateji as st
from stress import stress

T = tr.parse("2026-12-21T13:00:00+03:00")
TS = int(T.timestamp())


def cmd(a="BTC", action="LONG_AC", m=1000, k=2):
    return dict(varlik=a, islem=action, miktar_tl=m, kaldirac=k, gerekce="Sınama")


def reply(*orders):
    return dict(
        emirler=list(orders),
        genel_not="Kontrol",
        gerekceler={a: a + " için bekle" for a in tr.ASSETS},
    )


def fake_response(text):
    return BytesIO(
        json.dumps(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"thought": True, "text": "ignore"},
                                {"text": text},
                            ]
                        }
                    }
                ]
            }
        ).encode()
    )


class Risk(unittest.TestCase):
    def setUp(self):
        self.d = tr.fresh(T)
        self.t = T

    def trade(self, o, price=100):
        return tr.order(self.d, o, {o["varlik"]: (price,) * 3}, self.t, True)

    def mark(self, price, lo=None, hi=None, a="BTC", opened=True):
        self.t += timedelta(hours=1)
        locked = tr.manage(
            self.d, {a: (price, lo or price, hi or price)}, self.t, opened
        )
        self.d["guncelleme"] = self.t.isoformat()
        return locked

    def pos(self):
        return self.d["pozisyonlar"][0]

    def test_staged_profit_exact_boundaries_and_idempotence(self):
        self.trade(cmd())
        self.mark(107.5)
        self.assertEqual(self.pos()["teminat"], 750)
        self.assertAlmostEqual(self.d["islemler"][-1]["kar_zarar"], 37.5)
        self.mark(115)
        self.assertEqual(self.pos()["teminat"], 375)
        self.assertEqual(self.pos()["kademe"], 2)
        self.mark(125)
        self.assertEqual(self.pos()["teminat"], 375)
        self.assertFalse(self.trade(cmd(action="EKLE", m=50), 125))
        self.assertEqual(tr.left(self.d, self.t), 2)

    def test_same_timestamp_no_second_stage(self):
        self.trade(cmd())
        self.mark(130)
        tr.manage(self.d, {"BTC": (130,) * 3}, self.t, True)
        self.assertEqual(self.pos()["kademe"], 1)

    def test_trailing_stop_gap(self):
        self.trade(cmd())
        self.mark(106)
        self.assertAlmostEqual(self.pos()["stop"], 102)
        self.mark(104)
        self.assertAlmostEqual(self.pos()["stop"], 102)
        self.mark(98)
        self.assertEqual(self.d["islemler"][-1]["fiyat"], 98)
        self.assertEqual(self.d["islemler"][-1]["gerekce"], "İz süren stop")

    def test_short_profit_and_reversal(self):
        self.trade(cmd(action="SHORT_AC"))
        self.mark(90)
        self.assertAlmostEqual(self.pos()["stop"], 94)
        self.mark(93, 90, 96)
        self.assertFalse(self.d["pozisyonlar"])
        self.assertAlmostEqual(self.d["islemler"][-1]["kar_zarar"], 90)

    def test_intrabar_stop_before_gain(self):
        self.trade(cmd())
        self.mark(121, 93, 123)
        self.assertEqual(self.d["islemler"][-1]["islem"], "KAPAT")
        self.assertAlmostEqual(self.d["islemler"][-1]["fiyat"], 94)

    def test_liquidation_has_priority(self):
        self.trade(cmd())
        self.mark(115, 45, 125)
        self.assertEqual(self.d["islemler"][-1]["islem"], "LIKIDASYON")
        self.assertEqual(self.d["portfoy"]["likidasyon_sayisi"], 1)

    def test_no_backdated_stop_from_new_peak(self):
        self.trade(cmd())
        self.mark(106, 96, 110)
        self.assertTrue(self.pos()["takip"])

    def test_risk_works_after_daily_limit(self):
        for a in ("BTC", "ETH", "SOL"):
            self.assertTrue(self.trade(cmd(a)))
        self.assertEqual(tr.left(self.d, T), 0)
        self.assertEqual(self.mark(93), {"BTC"})
        self.assertEqual(len(self.d["pozisyonlar"]), 2)

    def test_fx_stale_skip(self):
        self.trade(cmd("USD", "AL", 100, 1))
        tr.manage(self.d, {"USD": (70,) * 3}, T, True, {"USD"})
        self.assertEqual(self.pos()["teminat"], 100)
        self.assertEqual(self.pos()["guncel_fiyat"], 100)

    def test_closed_stock(self):
        self.trade(cmd("BIMAS", "AL", 500, 1))
        self.mark(75, a="BIMAS", opened=False)
        self.assertEqual(self.pos()["teminat"], 500)
        self.mark(70, a="BIMAS")
        self.assertFalse(self.d["pozisyonlar"])

    def test_deposit_has_no_stop(self):
        self.trade(cmd("MEVDUAT", "AL", 1000, 1))
        self.mark(140, a="MEVDUAT")
        self.assertNotIn("stop", self.pos())
        self.assertEqual(self.pos()["teminat"], 1000)

    def test_spot_reduction(self):
        self.trade(cmd("GUMUS", "AL", 1000, 1))
        self.mark(110, a="GUMUS")
        self.assertTrue(self.trade(cmd("GUMUS", "AZALT", 400, 1), 110))
        self.assertAlmostEqual(self.pos()["adet"], 6)
        self.assertAlmostEqual(self.pos()["anlik_kar_zarar"], 60)
        self.assertAlmostEqual(tr.total(self.d), 10000 + 100 - 2 - 0.88)

    def test_add_average_and_full_close(self):
        self.trade(cmd())
        self.mark(105)
        stop = self.pos()["stop"]
        self.assertTrue(self.trade(cmd(action="EKLE", m=1050), 105))
        self.assertEqual(self.pos()["adet"], 40)
        self.assertEqual(self.pos()["giris_fiyati"], 102.5)
        self.assertGreaterEqual(self.pos()["stop"], stop)
        self.assertTrue(self.trade(cmd(action="KAPAT", m=2050), 105))
        self.assertAlmostEqual(tr.total(self.d), 10000 + 100 - 4.1 - 4.2 - 0.025)

    def test_wrong_side_leverage_and_dust(self):
        self.trade(cmd())
        for action, m, k in [
            ("AZALT", 1000, 2),
            ("AZALT", 999.999, 2),
            ("SAT", 1000, 2),
            ("EKLE", 10, 3),
            ("AZALT", 1, 1),
            ("KAPAT", 100, 2),
            ("EKLE", 2000, 2),
        ]:
            self.assertFalse(self.trade(cmd(action=action, m=m, k=k)))
        self.assertEqual(self.pos()["teminat"], 1000)
        self.assertEqual(self.d["portfoy"]["toplam_komisyon"], 2)

    def test_gross_cap(self):
        self.trade(cmd(m=2900, k=5))
        self.assertFalse(self.trade(cmd("ETH", m=1200, k=5)))
        self.assertIn("Brüt", self.d["islemler"][-1]["red_nedeni"])

    def test_minimum_cash(self):
        for a in ("BTC", "ETH", "SOL"):
            self.trade(cmd(a, "AL", 2900, 1))
        self.t += timedelta(days=1)
        self.assertFalse(self.trade(cmd("GUMUS", "AL", 900, 1)))
        self.assertIn("tampon", self.d["islemler"][-1]["red_nedeni"])

    def test_legacy_position_migrates_without_sale(self):
        self.trade(cmd())
        for k in ["stop", "zirve", "kademe", "takip"]:
            self.pos().pop(k)
        self.mark(111)
        self.assertTrue(self.pos()["takip"])
        self.assertEqual(self.pos()["teminat"], 1000)
        self.assertEqual(len(self.d["islemler"]), 1)

    def test_generated_stress(self):
        self.assertLess(stress(4, 150, 42)["azami_mutlak_fark_tl"], 1e-6)


class Market(unittest.TestCase):
    def test_gold_and_silver_grams_backup(self):
        def yf(code, since):
            if code in market.METALS.values():
                raise TimeoutError()
            return [(TS, 50, 50, 50)]

        def data(url, *args):
            gold = "GC%3DF" in url
            price = 3110.35 if gold else 31.1035
            block = dict(
                meta=dict(symbol="GC=F" if gold else "SI=F", regularMarketTime=TS),
                timestamp=[TS],
                indicators=dict(quote=[dict(low=[price], high=[price], close=[price])]),
            )
            return dict(chart=dict(result=[block]))

        with patch.object(market, "yahoo", side_effect=yf), patch.object(
            market, "get", side_effect=data
        ), patch.object(market, "COINS", {}):
            q = market.prices([], T, {}, set())
            self.assertAlmostEqual(q["ALTIN"][0], 5000)
            self.assertAlmostEqual(q["GUMUS"][0], 50)
            self.assertIn("15 dk", market.metadata["GUMUS"]["kaynak"])

    def test_spot_is_never_tradable(self):
        def yf(code, since):
            if code in market.METALS.values():
                raise ValueError()
            return [(TS, 50, 50, 50)]

        with patch.object(market, "yahoo", side_effect=yf), patch.object(
            market, "backup", side_effect=TimeoutError
        ), patch.object(market, "COINS", {}), patch.object(
            market, "spot_reference", return_value={"fiyat": 75}
        ):
            q = market.prices([], T, {}, set())
            for a in market.METALS:
                self.assertNotIn(a, q)
                self.assertEqual(market.metadata[a]["referans"]["fiyat"], 75)

    def test_bad_spot_symbol_time_and_price(self):
        for symbol, age, price in [
            ("XAG", 0, 100),
            ("XAU", 1900, 100),
            ("XAU", -120, 100),
            ("XAU", 0, float("nan")),
        ]:
            with patch.object(
                market,
                "get",
                return_value=dict(
                    symbol=symbol,
                    price=price,
                    updatedAt=(T - timedelta(seconds=age)).isoformat(),
                ),
            ):
                with self.assertRaises(ValueError):
                    market.spot_reference("ALTIN", T, 50)

    def test_missing_fx(self):
        with patch.object(market, "yahoo", side_effect=TimeoutError), patch.object(
            market, "backup", side_effect=TimeoutError
        ), patch.object(market, "kraken", side_effect=AssertionError):
            self.assertFalse(market.prices([], T, {}, set()))

    def test_partial_candle_before_entry(self):
        self.assertEqual(
            market.quote([(0, 1, 999, 100), (300, 95, 105, 104)], 100), (104, 95, 105)
        )

    def test_ohlc_holes(self):
        for start in [0, 300, 400]:
            with self.assertRaises(ValueError):
                market.quote([(0, 1, 2, 2), (900, 1, 2, 2)], start, 300, True)

    def test_long_gap_backup(self):
        def bars(n, dt, value):
            return [(TS - i * dt, value, value, value) for i in range(n, -1, -1)]

        with patch.object(
            market, "yahoo", return_value=bars(120, 3600, 50)
        ), patch.object(
            market, "kraken", return_value=bars(100, 300, 100)
        ), patch.object(
            market, "gecko", side_effect=TimeoutError
        ), patch.object(
            market, "backup", return_value=bars(120, 3600, 110)
        ):
            q = market.prices(
                [], T, {"BTC": (T - timedelta(days=4)).isoformat()}, {"BTC"}
            )
            self.assertEqual(q["BTC"][0], 5500)
            self.assertTrue(market.metadata["BTC"]["kaynak"].startswith("Yahoo"))

    def test_score(self):
        self.assertIsNone(st.score("BTC", None, None)[0])
        for step in (0.1, -0.1, 0):
            tech = analiz.indicators([100 + i * step for i in range(70)])
            score = st.score("BTC", tech, dict(degisim_24s_yuzde=step * 80))[0]
            self.assertTrue(0 <= score <= 100)
            self.assertEqual((score > 50) - (score < 50), (step > 0) - (step < 0))


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.time = T
        self.q = {a: (100,) * 3 for a in tr.ASSETS}
        self.enterContext(patch.object(tr, "now", side_effect=lambda: self.time))
        self.enterContext(
            patch.object(tr.news, "collect", return_value=tr.news.empty(T))
        )
        self.enterContext(
            patch.object(tr, "prices", side_effect=lambda *args: deepcopy(self.q))
        )
        self.enterContext(patch.object(tr, "bist_open", return_value=True))
        self.enterContext(patch.object(tr, "reserve", return_value=True))
        self.enterContext(patch.dict(tr.os.environ, GEMINI_API_KEY="test"))

    def cycle(self, ans=None, use_ai=True):
        self.time += timedelta(hours=1)
        with patch.object(
            tr, "urlopen", return_value=fake_response(json.dumps(ans or reply()))
        ) as api:
            tr.run(self.root, use_ai=use_ai)
            self.assertEqual(api.call_count, int(use_ai))
            if use_ai:
                body = json.loads(api.call_args.args[0].data)
                self.ctx = json.loads(body["contents"][0]["parts"][0]["text"])
                self.assertEqual(set(self.ctx["tarama"]), set(tr.ASSETS))
                self.assertIn("responseJsonSchema", body["generationConfig"])
        return tr.read(self.root / "data.json", {})

    def test_multi_asset_and_no_reentry(self):
        d = self.cycle(reply(cmd()))
        d = self.cycle(reply(cmd("ASELS", "AL", 500, 1), cmd("GUMUS", "AL", 100, 1)))
        self.assertEqual(
            {x["varlik"] for x in d["pozisyonlar"]}, {"BTC", "GUMUS", "ASELS"}
        )
        self.time += timedelta(days=1)
        self.q["BTC"] = (93,) * 3
        d = self.cycle(reply(cmd()))
        self.assertEqual(d["islemler"][-1]["red_nedeni"], "Risk çıkışı")
        self.assertEqual(d["gunluk"][-1]["satirlar"]["BTC"]["karar"], "KAPAT")

    def test_risk_only_even_without_model(self):
        self.cycle(reply(cmd()))
        self.q["BTC"] = (112,) * 3
        d = self.cycle(use_ai=False)
        self.assertEqual(d["pozisyonlar"][0]["teminat"], 750)
        self.assertEqual(d["gunluk"][-1]["mod"], "Risk kontrolü")

    def test_missing_held_asset_freezes_new_risk(self):
        self.cycle(reply(cmd()))
        self.q["BTC"] = (float("nan"), 100, 110)
        d = self.cycle(reply(cmd("ETH")))
        self.assertEqual(len(d["pozisyonlar"]), 1)
        self.assertIn("eksik", d["islemler"][-1]["red_nedeni"])
        self.assertEqual(self.ctx["tarama"]["ETH"]["ek_teminat_tavani"], {})

    def test_repeated_hold_reconsidered(self):
        for _ in range(3):
            self.cycle()
        self.cycle(use_ai=False)
        d = self.cycle()
        self.assertIn("ALTIN", self.ctx["itiraz"])
        self.assertEqual(self.ctx["onceki_gerekceler"]["ALTIN"], "ALTIN için bekle")
        self.assertEqual(d["gunluk"][-1]["satirlar"]["ALTIN"]["bekleme"], 4)

    def test_rejection_history_and_no_unintended_fills(self):
        d = self.cycle(reply(cmd("BTC", m=5000)))
        self.assertEqual(d["gunluk"][-1]["satirlar"]["BTC"]["karar"], "Ret")
        self.assertEqual(d["portfoy"]["nakit"], 10000)

    def test_invalid_responses(self):
        for bad in [
            reply(cmd(), cmd()),
            reply(cmd(m=True)),
            reply(cmd(m=math.inf)),
            reply(cmd(k=True)),
            reply(cmd("FAKE")),
            reply(cmd(action="SELL")),
            reply(dict(cmd(), fiyat=4)),
            dict(reply(), gerekceler={}),
            dict(reply(), genel_not="a" * 1601),
        ]:
            with self.assertRaises(ValueError):
                tr.validate(bad)
        with patch.object(
            tr,
            "urlopen",
            return_value=fake_response('{"genel_not":"x","genel_not":"y"}'),
        ):
            with self.assertRaises(ValueError):
                tr.gemini({}, "test")

    def test_model_fails_but_risk_executes(self):
        self.cycle(reply(cmd()))
        self.q["BTC"] = (93,) * 3
        with patch.object(
            tr, "urlopen", side_effect=HTTPError("", 503, "", None, None)
        ) as api:
            tr.run(self.root)
            self.assertEqual(api.call_count, 1)
        d = tr.read(self.root / "data.json", {})
        self.assertFalse(d["pozisyonlar"])
        self.assertIn("503", d["ai_notlari"][-1]["not"])

    def test_inconsistent_state(self):
        d = self.cycle()
        r = tr.read(self.root / "runtime.json", {})
        r["kayit"] = T.isoformat()
        tr.save(self.root / "runtime.json", r)
        with self.assertRaises(RuntimeError):
            tr.run(self.root)
        self.assertEqual(d, tr.read(self.root / "data.json", {}))

    def test_models_disabled_if_no_prices(self):
        self.q.clear()
        with patch.object(tr, "ask", side_effect=AssertionError):
            tr.run(self.root)
        self.assertFalse(tr.read(self.root / "data.json", {})["islemler"])

    def test_journal_limit(self):
        with patch.object(st, "MAX_JOURNAL", 3):
            for _ in range(5):
                d = self.cycle()
        self.assertEqual(len(d["gunluk"]), 3)
        self.assertEqual(len(d["ai_notlari"]), 5)

    def test_quota_write_error_does_not_trigger_request(self):
        with patch.object(tr, "reserve", side_effect=OSError), patch.object(
            tr, "gemini", side_effect=AssertionError
        ):
            tr.run(self.root)
        d = tr.read(self.root / "data.json", {})
        self.assertIn("Kota", d["ai_notlari"][-1]["not"])

    def test_bad_model_no_retry(self):
        with patch.object(tr, "urlopen", return_value=fake_response("not JSON")) as api:
            tr.run(self.root)
            api.assert_called_once()
        d = tr.read(self.root / "data.json", {})
        self.assertFalse(d["islemler"])
        self.assertIn("şemaya", d["ai_notlari"][-1]["not"])

    def test_stop_and_same_run_bist_closed(self):
        self.cycle(reply(cmd()))
        self.q["BTC"] = (92,) * 3
        with patch.object(tr, "bist_open", return_value=False):
            d = self.cycle(
                reply(cmd("THYAO", "AL", 400, 1), cmd("GUMUS", "AL", 600, 1))
            )
        self.assertEqual([i["varlik"] for i in d["pozisyonlar"]], ["GUMUS"])
        self.assertEqual(d["gunluk"][-1]["satirlar"]["THYAO"]["karar"], "Ret")

    def test_end_of_day_delay(self):
        with patch.object(
            tr, "now", side_effect=[T, T, T, T + timedelta(minutes=16), T, T, T]
        ):
            d = self.cycle_delayed()
        self.assertFalse(d["pozisyonlar"])
        self.assertIn("süresi", d["islemler"][-1]["red_nedeni"])

    def cycle_delayed(self):
        with patch.object(
            tr, "urlopen", return_value=fake_response(json.dumps(reply(cmd())))
        ):
            tr.run(self.root)
        return tr.read(self.root / "data.json", {})
