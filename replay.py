"""Yalnız tek BTC LONG içeren eski Vektör kaydını, fiyat örnekleriyle tekrar oynatır."""

import json
from pathlib import Path
from math import isclose
import trader as tr


def replay(data, runtime):
    trades = [x for x in data["islemler"] if x["durum"] == "uygulandi"]
    if (
        len(trades) != 1
        or trades[0]["varlik"] != "BTC"
        or trades[0]["islem"] != "LONG_AC"
        or len(data["pozisyonlar"]) != 1
    ):
        raise ValueError(
            "Bu karşılaştırma yalnız ilk tek BTC LONG deneyi için tasarlandı."
        )
    position = data["pozisyonlar"][0]
    base = runtime["base"]["BTC"]
    prices = data["kiyas"]["btc"]
    times = [x["zaman"] for x in prices]
    if (
        not times
        or times != sorted(set(times))
        or times[0] != trades[0]["zaman"]
        or times[-1] != data["guncelleme"]
    ):
        raise ValueError("Başlangıç, bitiş veya zaman sırası doğrulanamadı")

    def price(x):
        return x["deger"] * base["price"] / data["baslangic_nakit"]

    if not isclose(price(prices[0]), position["giris_fiyati"]) or not isclose(
        price(prices[-1]), position["guncel_fiyat"]
    ):
        raise ValueError("Kıyas serisi ve BTC kaydı uyuşmuyor")

    def simulate(risk):
        t = tr.parse(times[0])
        d = tr.fresh(t)
        d["portfoy"]["nakit"] = d["baslangic_nakit"] = data["baslangic_nakit"]
        if not tr.order(d, trades[0], {"BTC": (price(prices[0]),) * 3}, t, False):
            raise ValueError("İlk işlem kurallarla uyuşmuyor")
        peak = d["baslangic_nakit"]
        worst = 0
        for x in prices[1:]:
            t = tr.parse(x["zaman"])
            q = {"BTC": (price(x),) * 3}
            if risk:
                tr.manage(d, q, t, False)
            else:
                tr.mark(d, q, t)
            d["guncelleme"] = x["zaman"]
            peak = max(peak, tr.total(d))
            worst = max(worst, 1 - tr.total(d) / peak)
        return dict(
            son_tl=round(tr.total(d), 2),
            azami_gerileme_yuzde=round(100 * worst, 3),
            kalan_teminat=sum(i["teminat"] for i in d["pozisyonlar"]),
            cikislar=[
                dict(zaman=x["zaman"], neden=x["gerekce"], teminat=x["miktar_tl"])
                for x in d["islemler"][1:]
            ],
        )

    hold = simulate(False)
    if abs(hold["son_tl"] - data["portfoy"]["toplam_deger"]) > 0.01:
        raise ValueError("Kontrol portföyü ile asıl toplam uyuşmuyor")
    return dict(
        ornek=len(prices),
        baslangic=times[0],
        bitis=times[-1],
        mevcut=hold,
        risk_deneyi=simulate(True),
    )


if __name__ == "__main__":
    import sys

    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    print(
        json.dumps(
            replay(
                tr.read(folder / "data.json", {}), tr.read(folder / "runtime.json", {})
            ),
            ensure_ascii=False,
            indent=2,
        )
    )
