from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import news
import trader

T = trader.parse("2026-12-19T02:00:00+03:00")
SOURCE = ("Test", "Makro", "https://example.com/rss")

def feed(*entries):
    def item(title, link, stamp):
        return f"<item><title>{title}</title><link>{link}</link><pubDate>{stamp}</pubDate><description>Test özet</description></item>"
    return ("<rss><channel>" + "".join(item(*x) for x in entries) + "</channel></rss>").encode()

class NewsTests(TestCase):
    def test_fresh_only_duplicate_and_invalid(self):
        raw = feed(("Yeni", "https://example.com/a", "Fri, 18 Dec 2026 22:00:00 GMT"),
                   ("Yinelenen", "https://example.com/a", "Fri, 18 Dec 2026 22:00:00 GMT"),
                   ("Eski", "https://example.com/b", "Mon, 14 Dec 2026 22:00:00 GMT"),
                   ("Gelecek", "https://example.com/c", "Sun, 20 Dec 2026 22:00:00 GMT"),
                   ("Tarih yok", "https://example.com/d", ""),
                   ("Güvensiz", "javascript:alert(1)", "Fri, 18 Dec 2026 22:00:00 GMT"))
        rows = news.parse_feed(raw, SOURCE, T)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["baslik"], "Yeni")
        self.assertEqual(rows[0]["yayin_zamani"], "2026-12-19T01:00:00+03:00")

    def test_atom(self):
        raw = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>New</title><link href="https://example.com/a"/><updated>2026-12-18T22:00:00Z</updated></entry></feed>'
        self.assertEqual(len(news.parse_feed(raw, SOURCE, T)), 1)

    def test_invalid_xml(self):
        for raw in (b"<html/>", b"<!DOCTYPE rss><rss/>"):
            with self.assertRaises(ValueError):
                news.parse_feed(raw, SOURCE, T)

    def test_failure_isolated(self):
        def get(s):
            if s[0] == "Down":
                raise TimeoutError()
            return feed(("Yeni", "https://example.com/a", "Fri, 18 Dec 2026 22:00:00 GMT"))
        result = news.collect(T, fetch=get, sources=(SOURCE, ("Down", "Makro", "https://example.com")))
        self.assertEqual(len(result["haberler"]), 1)
        self.assertEqual(result["kaynaklar"][1]["durum"], "ERISIM_HATASI")
        self.assertIn("ozet", news.context(result)["haberler"][0])
        self.assertNotIn("ozet", news.public_view(result)["haberler"][0])

    def test_no_future_or_stale_timestamp(self):
        self.assertIsNone(news.timestamp("2026-12-18T22:00:00"))

    def test_original_dry_result_and_no_network(self):
        with TemporaryDirectory() as root, patch.object(trader, "now", return_value=T), patch.object(trader, "prices", side_effect=AssertionError), patch.object(trader, "ask", side_effect=AssertionError), patch.object(news, "collect", side_effect=AssertionError):
            trader.run(Path(root), dry=True)
            d = json.loads((Path(root) / "data.json").read_text())
            n = json.loads((Path(root) / "news.json").read_text())
            self.assertEqual(d["portfoy"]["toplam_deger"], 9991)
            self.assertTrue(n["test"])

    def test_live_context_with_single_ai_call_even_when_news_fails(self):
        with TemporaryDirectory() as root, patch.object(trader, "now", return_value=T), patch.object(trader, "prices", return_value={"BTC": (100, 100, 100)}), patch.object(trader, "bist_open", return_value=False), patch.object(news, "collect", side_effect=TimeoutError), patch.object(trader, "ask", return_value={"emirler": [], "genel_not": "Bekle"}) as ask:
            trader.run(Path(root))
            ask.assert_called_once()
            self.assertEqual(ask.call_args.args[0]["piyasa_haberleri"]["haberler"], [])
            self.assertEqual(trader.read(Path(root) / "data.json", {})["portfoy"]["toplam_deger"], 10000)
