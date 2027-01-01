# Vektör 2.0

10.000 TL ile başlayan sanal yatırım deneyi. Gerçek borsa hesabı, cüzdan veya para transferi bağlantısı yoktur. Tüm saatler İstanbul saatidir. Uygulama zamanlanmadığı sürece yalnız elle başlatılan turlarda çalışır.

## Kullanım

GitHub'da **Actions → Sanal Trader → Run workflow** yolundan bir mod seçin. Ana dal `main` olmalıdır.

| Mod | Yapılan iş | Gemini çağrısı |
| --- | --- | --- |
| panel | Testler ve son kaydın Pages üzerinden yayını. Portföy değişmez. | 0 |
| risk | Fiyatlar, haberler, finansman, teknik göstergeler, likidasyon, stop ve kâr kademeleri. Sanal pozisyon azaltabilir veya kapatabilir. | 0 |
| gemini | Risk kontrolleri ve 14 varlık için ortak karar. Sanal emirler kurallara göre işlenir. | En çok 1 |

İlk geçişte önce **panel**, ardından **risk** seçilebilir. Eski portföydeki açık pozisyonların koruma düzeyleri ilk geçerli kontrolde kurulur. Geçmişe dönük kâr satışı yazılmaz. Likidasyon denetimi sürer. **Bir sonraki geçerli turda** seviyeler aşılmışsa kısmi veya tam kapanış olabilir. Gemini turunda model ilk turda da çıkış önerebilir. Hiçbir tur yokken stoplar çalışmaz.

Panelde **Yenile** son yayınlanmış veriyi okur. Beş dakikalık otomatik ekran yenilemesi de aynı işi yapar. API çağırmaz, analiz başlatmaz. Haberler ayrı gezinme bölümünde yer alır. İnternet kesilirse daha önce önbelleğe alınmış son panel gösterilebilir. Kayıt zamanı her zaman kontrol edilmelidir.

## Karar ve sermaye yönetimi

- BTC, ETH, SOL, THYAO, ASELS, KCHOL, TUPRS, GARAN, BIMAS, altın, gümüş, USD, EUR ve varsayımsal mevduat ayrı değerlendirilir. XU100 yalnız kıyastır.
- Her uygun varlıkta teknik yön puanı 0 ile 100 arasındadır. 50 nötrdür. Düşük puan aşağı yönü, yüksek puan yukarı yönü ifade eder. Bu deneysel puan başarı olasılığı değildir.
- `strateji.py` içinde SMA20 ve SMA50 farkı en çok 18, MACD histogramı 10, RSI 7, 24 saatlik değişim 10, haftalık hareket 5 puan etkiler. Eksik dönem verisi yön eklemez. Aşırı RSI ve geniş Bollinger bantları etkiyi azaltır. Teknik seri yetersizse puan boş kalır. Kapalı BIST için varsa son seans puanı gösterilir, emir engellenir.
- Model her varlık için bir gerekçe döndürür. Art arda üç uygun beklemeden sonra önceki gerekçe yeni verilerle tekrar sorgulanır. Teknik engeller ve model arızası bekleme sayısını artırmaz. Yalnızca güncel turdaki emirler işlenir. İşlem sayısını yükseltmek için otomatik alım yapılmaz.
- Tarama bölümünde varlığa dokunarak veri kaynağına, bekleme sayısına, karar nedenine, 24 saat, 7 gün ve 30 gün değişimine, haftalık aralığa ve başlangıçtaki ek teminat tavanına ulaşılır. Dönem listesi son 90 ayrıntılı taramayı tutar. Önceki AI notları ve işlem geçmişi korunur.
- Tek varlık için bir pozisyon açılır. EKLE, aynı yön ve kaldıraçla teminatı ve adedi büyütür. Ortalama giriş ve likidasyon fiyatı güncellenir. AZALT, teminatın bir kısmını ve orantılı kâr veya zararı nakde geçirir. SAT spotu, KAPAT long veya short pozisyonu tamamen kapatır. Miktar TL teminatıdır. Emir başına komisyon işlenir.
- Her emir öncesinde gerçek defter tekrar kontrol edilir. Tek pozisyonun toplam teminatı özkaynağın %30'unu, toplam brüt pozisyon büyüklüğü işlem sonrası özkaynağın iki katını aşamaz. Açılış ve artırımlarda en az %5 nakit tamponu bırakılır. Kaldıraç üst sınırı 5×, günlük model işlem hakkı 3'tür. Limitler giriş ve eklemeye uygulanır, fiyat hareketi sonrası zorunlu dengeleme yapılmaz.
- Modelin önerdiği aynı varlıktaki birden fazla emir, eksik gerekçe, sahte fiyat alanı veya bozuk JSON bütün model yanıtını geçersiz kılar. Diğer işlem kuralları her emir için ayrı uygulanır. Reddedilen emir günlüğe yazılır. Model hatasında risk kontrolleri korunur. Günlük çağrı rezervasyonu en fazla 12'dir. Aynı turda otomatik yeniden deneme yoktur.

## Bağımsız risk kuralları

Bunlar simülasyon için seçilmiş değiştirilebilir başlangıç değerleridir. `strateji.py` içindeki STOP, TRAIL_START, TRAIL_GAP, STEPS, MAX_GROSS ve RESERVE ayarlarına bakın. Yüzdeler komisyon ve finansmandan önceki teminat getirisi üzerinden hesaplanır.

| Koşul | Varsayılan davranış |
| --- | --- |
| −%12 | Başlangıç stopu. Örneğin 2× long için yaklaşık %6 fiyat düşüşüne karşılık gelir. |
| +%10 | İz süren stop etkinleşir. En iyi gözlenen getiri düzeyinin 8 yüzde puan gerisinden izler. |
| +%15 | Kalan teminatın %25'i kapanır. |
| +%30 | Kalan teminatın %50'si kapanır. |
| Eksik açık pozisyon fiyatı | Son değer taşınır, yeni risk kabul edilmez. Finansman hesabı sürer. |

Bir turda en fazla bir kâr kademesi uygulanır. Kademeden sonra aynı pozisyona ekleme kapatılır. Risk kaynaklı çıkışlar günlük üç model işlemi hakkından düşmez. Otomatik çıkış yapılan varlıkta aynı turda yeni emir işlenmez. Varsayımsal mevduatta stop veya kâr kademesi yoktur.

Örnek olarak 3.000 TL teminatlı eski BTC pozisyonu ilk risk turunda hâlâ %20 getirideyse iz süren stop kurulur. Sonraki turda stopa değmemiş ve getirisi en az %15 ise 750 TL teminata karşılık gelen miktar kapatılır. Bu, 750 TL kâr anlamına gelmez.

## Veri ve model sınırları

- Risk kontrolleri sürekli çalışmaz. Önce aralıkta likidasyon, ardından daha önce kurulan stop, sonra son fiyatla yeni takip düzeyi ve kâr kademesi denetlenir. Aynı aralıkta hem likidasyon hem stop görüldüğünde ihtiyatlı olarak likidasyon kullanılır. Stop fiyatı ile son fiyattan pozisyon için daha kötü olan değerde çıkış modellenir. Emir derinliği ve gerçek borsa sırası bilinmez.
- Takip zirvesi yalnız tur sonlarında gözlenen fiyatlardan oluşur. İlk kesişen mumdaki eski uçlar pozisyon öncesine ait olabileceği için o mumun kapanışı kullanılır. Bu yaklaşım iki kontrol arasında kaçırılan hareketlere neden olabilir. Kur ve varlığın mum uçları farklı anlarda oluşabilir. Çok uzun veri boşluğunda güvenilir aralık kurulamıyorsa son değer taşınır. Kaydı elle ileri almak geçmiş risk olaylarını atlar.
- Yahoo verisinden BIST, döviz, altın GC=F ve gümüş SI=F izlenir. Metaller ons başına vadeli fiyatın USD/TL ile çarpılıp 31,1035'e bölünmesiyle modellenir. Bunlar banka veya kuyumcu alış satış fiyatları değildir. Ana 5 dakikalık akış kesilirse aynı sembol 15 dakikalık farklı bir sorguyla denenir. Her iki yol da Yahoo'ya bağlıdır. Gold API spot verisi varsa ayrı gösterilir, vadeli seriye karıştırılmaz ve emir üretmez.
- Kriptoda Kraken, CoinGecko ve uygun durumda saatlik Yahoo yedeği kullanılır. Tatillerde son kabul edilen kur kripto değerini etkileyebilir. Seans takvimi okunamazsa BIST emirleri kapalı kalır. Son fiyat alınamazsa yeni kıyas noktası yazılmaz. Grafikteki yıldız o an için önceki kıyas kaydını gösterir.
- Mevduat günlük %0,08 varsayımsal bileşik artıştır. 1× üzerindeki kaldıraç için günlük başlangıç nominalinin %0,03'ü süreyle orantılı finansman gideridir. Kripto komisyonu binde 1, mevduat sıfır, diğerleri binde 2'dir. Portföy toplamı net, açık pozisyon getirisi brüttür.
- Anahtarları yalnız GitHub Actions Secrets içinde tutun. `GEMINI_API_KEY` yalnız tam tur için, `COINGECKO_API_KEY` yedek sağlayıcı için kullanılır. Gemini modu fiyat, pozisyon, geçmiş işlemler, kısa notlar ve haberleri model sağlayıcısına iletir. Ücret ve kullanım sınırlarını kendi hesap ayarınız belirler. Pages yayınına portföy, kararlar ve haberler dahildir.

## Yerel deneme

Python 3.12 ile proje dizininde çalıştırın. Windows için sanal ortamı etkinleştirmek yerine komutlardaki python yerine .venv içindeki Python yürütülebilir dosyasını kullanabilirsiniz.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python stress.py
python trader.py --dry-run
python -m http.server 8000 --bind 127.0.0.1 --directory dry
```

[Yerel deneme panelini açın](http://127.0.0.1:8000/). İlk kuru turda iki örnek pozisyon ve 9.991 TL toplam değer beklenir. Sonraki denemeler dry dizininde devam eder. Temiz deneme için bu dizini yeniden adlandırın. Kuru tur ve testler Gemini kullanmaz. 429, 503 ve zaman aşımı uyarıları arıza testlerinde beklenir.

`python replay.py ../Yedek` komutu paketteki ilk deneyi yeniden oynatır. Sadece tek BTC LONG içeren arşive özeldir. Kullanıcı verisini değiştirmez. `python stress.py --paths 100 --steps 1000 --seed 731` ile yük testi tekrarlanır.
