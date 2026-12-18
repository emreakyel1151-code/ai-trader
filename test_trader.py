import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import timedelta
from contextlib import chdir
from urllib.error import HTTPError
import trader as tr
import market


class Engine(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.multiple(
                tr,
                BASLANGIC=10000,
                MAX_KALDIRAC=5,
                TEK_POZISYON=0.3,
                GUNLUK_ISLEM=3,
                FINANSMAN=0.0003,
                KOMISYON=0.002,
                KRIPTO_KOMISYON=0.001,
                AI_LIMIT=12,
                BIST=["THYAO"],
            )
        )
        self.enterContext(
            patch.object(
                tr,
                "ASSETS",
                ["THYAO", "ALTIN", "USD", "EUR", "MEVDUAT", "BTC", "ETH", "SOL"],
            )
        )
        self.t = tr.parse("2026-12-18T15:00:00+03:00")
        self.d = tr.fresh(self.t)

    def trade(self, a="BTC", op="LONG_AC", m=1000, k=5, price=100, opened=True):
        o = dict(varlik=a, islem=op, miktar_tl=m, kaldirac=k, gerekce="Test")
        return tr.order(self.d, o, {a: (price,) * 3}, self.t, opened)

    def test_long_touch(self):
        self.assertEqual(tr.liquidation(100, 5, "LONG"), 80)
        self.trade()
        tr.mark(self.d, {"BTC": (103, 80, 106)}, self.t)
        self.assertEqual(self.d["portfoy"]["nakit"], 8995)
        self.assertEqual(self.d["islemler"][-1]["islem"], "LIKIDASYON")
        self.assertEqual(self.d["portfoy"]["likidasyon_sayisi"], 1)

    def test_short_touch(self):
        self.assertEqual(tr.liquidation(100, 5, "SHORT"), 120)
        self.trade(op="SHORT_AC")
        tr.mark(self.d, {"BTC": (91, 90, 120)}, self.t)
        self.assertFalse(self.d["pozisyonlar"])
        self.assertEqual(tr.total(self.d), 8995)

    def test_funding(self):
        self.assertAlmostEqual(tr.funding(2000, 3, 7200), 0.15)
        self.assertEqual(tr.funding(1000, 1, 86400), 0)

    def test_commission(self):
        for a, c in [
            ("BTC", 1),
            ("USD", 2),
            ("THYAO", 2),
            ("ALTIN", 2),
            ("MEVDUAT", 0),
        ]:
            self.assertEqual(tr.fee(a, 1000), c)

    def test_limit(self):
        self.assertFalse(self.trade(m=3001))
        self.assertTrue(self.trade(m=3000))
        self.assertFalse(self.trade(m=1))
        self.assertEqual(tr.left(self.d, self.t), 2)

    def test_daily(self):
        for a in ["BTC", "ETH", "SOL"]:
            self.assertTrue(self.trade(a))
        self.assertFalse(self.trade("ALTIN"))
        self.assertIn("Günlük", self.d["islemler"][-1]["red_nedeni"])
        self.assertEqual(tr.left(self.d, self.t + timedelta(days=1)), 3)

    def test_calendar(self):
        self.assertTrue(tr.bist_open(self.t))
        self.assertFalse(tr.bist_open(self.t + timedelta(days=1)))
        self.assertFalse(tr.bist_open(tr.parse("2026-10-28T14:00:00+03:00")))
        self.assertFalse(tr.bist_open(tr.parse("2026-10-29T11:00:00+03:00")))

    def test_gate(self):
        self.assertFalse(self.trade("THYAO", opened=False))
        self.assertTrue(self.trade("SOL", opened=False))
        self.assertFalse(self.trade("USD", price=float("nan")))
        self.assertFalse(self.trade("USD", k=6))
        self.assertFalse(self.trade("USD", m=-50))
        self.assertFalse(self.trade("USD", m=20000))

    def test_close_short(self):
        self.trade(op="SHORT_AC")
        tr.mark(self.d, {"BTC": (90, 88, 101)}, self.t + timedelta(hours=12))
        self.assertTrue(self.trade(op="KAPAT", price=90))
        self.assertAlmostEqual(tr.total(self.d), 10000 - 5 + 500 - 4.5 - 0.75)

    def test_chart_compact(self):
        rows = [
            dict(zaman=(self.t - timedelta(days=40, minutes=i)).isoformat())
            for i in (10, 5, 0)
        ]
        self.assertEqual(tr.compact(rows, self.t), [rows[-1]])

    def test_no_fake_price(self):
        with self.assertRaises(ValueError):
            tr.validate(
                dict(
                    genel_not="",
                    emirler=[
                        dict(
                            varlik="BTC",
                            islem="AL",
                            fiyat=1,
                            miktar_tl=10,
                            kaldirac=1,
                            gerekce="x",
                        )
                    ],
                )
            )

    def test_window(self):
        self.assertEqual(
            market.quote([(0, 1, 200, 30), (300, 20, 50, 33), (600, 27, 40, 35)], 300),
            (35, 20, 50),
        )
        self.assertEqual(
            market.convert([(0, 10, 11, 10)], [(0, 30, 30, 30)])[0], (0, 300, 330, 300)
        )

    def test_retry(self):
        ok = dict(emirler=[], genel_not="bekle")
        with (
            patch.dict(tr.os.environ, GEMINI_API_KEY="test"),
            patch.object(tr, "reserve", return_value=True),
            patch.object(tr, "now", return_value=self.t),
            patch.object(tr.time, "sleep"),
            patch.object(
                tr,
                "gemini",
                side_effect=[HTTPError("", 429, "", None, None), ValueError(), ok],
            ) as api,
        ):
            self.assertEqual(tr.ask({}, self.t, False), ok)
            self.assertEqual(api.call_count, 3)

    def test_quota(self):
        with TemporaryDirectory() as root, chdir(root):
            self.assertEqual(sum(tr.reserve(self.t, False) for _ in range(16)), 12)
            self.assertTrue(tr.reserve(self.t + timedelta(days=1), False))

    def test_dry(self):
        with (
            TemporaryDirectory() as root,
            patch.object(tr, "gemini", side_effect=AssertionError),
            patch.object(tr, "prices", side_effect=AssertionError),
        ):
            tr.run(Path(root), True)
            d = tr.read(Path(root) / "data.json", {})
            self.assertEqual(d["portfoy"]["toplam_deger"], 9991)
            self.assertTrue(all(x[0]["deger"] == 10000 for x in d["kiyas"].values()))

    def test_gecko(self):
        with (
            patch.object(
                market, "yahoo", return_value=[(int(self.t.timestamp()), 30, 30, 30)]
            ),
            patch.object(market, "kraken", side_effect=TimeoutError),
            patch.object(
                market, "gecko", return_value=[(int(self.t.timestamp()), 50, 50, 50)]
            ),
        ):
            self.assertEqual(market.prices([], self.t, {}, set())["BTC"][0], 1500)


if __name__ == "__main__":
    unittest.main()
