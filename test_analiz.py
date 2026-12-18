import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import trader as tr
import analiz
import market

class Analiz(unittest.TestCase):
    def setUp(self):
        analiz.series.clear()
        self.t=tr.parse("2026-12-19T02:00:00+03:00")
        self.ts=int(self.t.timestamp())
        self.bars=[(self.ts-(60-i)*300,i+1,i+1,i+1) for i in range(61)]
    def test_flat(self):
        a=analiz.indicators([100]*60)
        self.assertEqual((a['RSI14'],a['histogram'],a['bollinger20_alt']),(50,0,100))
    def test_rise(self):
        a=analiz.indicators(list(range(1,61)))
        self.assertEqual((a['RSI14'],a['MACD12_26'],a['SMA20'],a['SMA50']),(100,7,50.5,35.5))
        self.assertEqual(analiz.indicators(list(range(60,0,-1)))['RSI14'],0)
    def test_closed(self):
        analiz.capture('BTC',self.bars,300,self.t,True)
        self.assertEqual(analiz.series['BTC']['kapanis'],60)
        self.assertEqual(analiz.series['BTC']['degisim_1s_yuzde'],25)
    def test_gap(self):
        analiz.capture('BTC',self.bars[:40]+self.bars[41:],300,self.t,True)
        self.assertFalse(analiz.series)
    def test_history(self):
        d=tr.fresh(self.t)
        tr.record(d,self.t,'BTC','KAPAT',100,100,2,'test',pnl=-10)
        tr.record(d,self.t,'BTC','KAPAT',100,100,2,'test',pnl=25,error='red')
        self.assertEqual(analiz.memory(d)['brut_sonuc_tl'],-10)
    def test_two_runs(self):
        with TemporaryDirectory() as tmp, patch.object(tr,'now',return_value=self.t), patch.object(market,'yahoo',return_value=self.bars), patch.object(market,'kraken',return_value=self.bars), patch.object(tr.news,'collect',return_value=tr.news.empty(self.t)), patch.object(tr,'ask',return_value=dict(emirler=[],genel_not='Strateji: izle')) as ai:
            for _ in range(2):
                tr.run(Path(tmp))
            ctx=ai.call_args.args[0]
            self.assertEqual(ai.call_count,2)
            self.assertIn('BTC',ctx['teknik_TL'])
            self.assertIn('piyasa_haberleri',ctx)
            self.assertEqual(ctx['strateji_hafizasi']['son_notlar'][0]['not_metni'],'Strateji: izle')
            self.assertEqual(set(tr.read(Path(tmp)/'data.json',{})),set(tr.fresh(self.t)))

    def test_calendar_windows(self):
        bars=[(self.ts-i*3600,99,101,100) for i in range(1,800)]
        bars[168]=(bars[168][0],1,999,100)
        r=analiz.periods(bars+[(self.ts,2,900,120)],120,self.ts,continuous=True)
        self.assertEqual(list(r.values()),[20,20,20,99,101])

    def test_missing(self):
        self.assertTrue(all(v is None for v in analiz.periods([],100,self.ts).values()))

    def test_weekend(self):
        rows=[(self.ts-49*3600,99,101,100)]
        self.assertEqual(analiz.periods(rows,110,self.ts)['degisim_24s_yuzde'],10)
        self.assertIsNone(analiz.periods(rows,110,self.ts,continuous=True)['degisim_24s_yuzde'])

    def test_history_integration(self):
        import yfinance as yf
        end=self.ts//3600*3600
        bars=[(end-i*3600,2,2,2) for i in range(1,1100)]
        def fake(url):
            step=int(url.split('interval=')[1])*60
            return {'result':{'x':[[end//step*step-i*step,0,11,9,10] for i in range(720)]}}
        ctx=dict(fiyatlar={'BTC':22,'USD':2,'MEVDUAT':1},bist=[],gunluk_mevduat=.0008)
        with patch.object(yf,'Ticker'),patch.object(market,'clean_yahoo',return_value=bars),patch.object(market,'get',side_effect=fake):
            analiz.long_context(ctx,self.t)
        self.assertEqual(ctx['donemler_TL']['BTC']['degisim_30g_yuzde'],10)
        self.assertEqual(ctx['donemler_TL']['BTC']['dusuk_7g'],18)
