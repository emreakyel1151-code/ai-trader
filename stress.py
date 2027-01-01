"""Ağsız, sabit tohumlu muhasebe ve risk yük testi. Hiçbir dosyayı değiştirmez."""

import random, math, json, argparse
from datetime import timedelta
from collections import Counter
import trader as tr


def stress(paths=100, steps=1000, seed=731):
    rng = random.Random(seed)
    counts = Counter()
    max_error = 0
    for path in range(paths):
        t = tr.parse("2027-01-01T12:00:00+03:00")
        d = tr.fresh(t)
        prices = {
            a: 100.0 for a in ("BTC", "ETH", "SOL", "GUMUS", "ALTIN", "USD", "THYAO")
        }
        realized = 0.0
        fees = 0.0
        costs = 0.0
        for step in range(steps):
            before = len(d["islemler"])
            seconds = rng.choice([300, 7200, 10800, 28800, 86400])
            t += timedelta(seconds=seconds)
            opened = t.weekday() < 5 and 10 <= t.hour < 18
            quotes = {}
            for a, p in prices.items():
                if a == "THYAO" and not opened:
                    continue
                if rng.random() < 0.07:
                    counts["eksik_fiyat"] += 1
                    continue
                change = (
                    rng.uniform(-0.035, 0.035)
                    if rng.random() > 0.04
                    else rng.uniform(-0.5, 0.7)
                )
                z = prices[a] = min(1e7, max(0.1, p * (1 + change)))
                quotes[a] = (
                    z,
                    min(z, p) * rng.uniform(0.975, 1),
                    max(z, p) * rng.uniform(1, 1.025),
                )
            costs += sum(
                i["teminat"] * i["kaldirac"] * 0.0003 * seconds / 86400
                for i in d["pozisyonlar"]
                if i["kaldirac"] > 1
            )
            old = {i["id"]: i.get("stop") for i in d["pozisyonlar"]}
            locked = tr.manage(d, quotes, t, opened)
            a = rng.choice(list(prices))
            i = next((x for x in d["pozisyonlar"] if x["varlik"] == a), None)
            if i:
                k = i["kaldirac"]
                action = rng.choice(
                    ["EKLE", "AZALT", "SAT" if i["yon"] == "SPOT" else "KAPAT"]
                )
                m = i["teminat"] * (0.5 if action in ("AZALT", "EKLE") else 1)
            else:
                action = rng.choice(["LONG_AC", "SHORT_AC", "AL"])
                k = rng.randint(1, 5) if action != "AL" else 1
                m = max(0.01, round(tr.total(d) * rng.uniform(0.01, 0.35), 2))
            tr.order(
                d,
                dict(
                    varlik=a, islem=action, miktar_tl=m, kaldirac=k, gerekce="Yük testi"
                ),
                quotes,
                t,
                opened,
                gate="Risk" if a in locked else "",
            )
            d["guncelleme"] = t.isoformat()
            for e in d["islemler"][before:]:
                if e["durum"] == "reddedildi":
                    counts["ret"] += 1
                    continue
                counts[e["islem"]] += 1
                if e.get("kaynak") == "Risk":
                    counts[e["gerekce"]] += 1
                realized += e["kar_zarar"] or 0
                fees += e["komisyon"]
            unrealized = 0
            positions = set()
            for i in d["pozisyonlar"]:
                assert (
                    i["varlik"] not in positions and i["adet"] > 0 and i["teminat"] > 0
                )
                positions.add(i["varlik"])
                assert math.isclose(
                    i["adet"] * i["giris_fiyati"],
                    i["teminat"] * i["kaldirac"],
                    rel_tol=1e-8,
                    abs_tol=1e-7,
                )
                sign = -1 if i["yon"] == "SHORT" else 1
                unrealized += sign * (i["guncel_fiyat"] - i["giris_fiyati"]) * i["adet"]
                if i["id"] in old:
                    assert (i["stop"] - old[i["id"]]) * sign >= -1e-9
            expected = 10000 + realized + unrealized - costs - fees
            got = tr.total(d)
            max_error = max(max_error, abs(expected - got))
            assert math.isclose(expected, got, rel_tol=1e-9, abs_tol=1e-6), (
                path,
                step,
                expected,
                got,
            )
            assert math.isclose(costs, d["portfoy"]["toplam_finansman"], abs_tol=1e-6)
            assert math.isclose(fees, d["portfoy"]["toplam_komisyon"], abs_tol=1e-6)
        json.dumps(d, allow_nan=False)
    return dict(
        tohum=seed,
        senaryo=paths,
        tur=paths * steps,
        azami_mutlak_fark_tl=max_error,
        sayac=counts,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paths", type=int, default=100)
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=731)
    print(json.dumps(stress(**vars(parser.parse_args())), ensure_ascii=False, indent=2))
