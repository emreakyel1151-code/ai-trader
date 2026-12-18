# Vektör • 10.000 TL sanal trader

Python 3.12, GitHub Actions ve Pages. Gerçek emir, borsa hesabı, cüzdan veya para transferi yok. Gemini yalnızca emir önerir. Başlangıç bakiyesi 10.000 TL, başlangıçta tümü nakit. Simülasyon durdurulana kadar devam eder. Herkese açık depodaki portföy, kararlar ve notlar herkes tarafından görülebilir. Kişisel veri eklemeyin.

## 1. Önce çevrimdışı deneyin

ZIP'i açın. Terminali trader.py dosyasının bulunduğu klasörde başlatın. Python 3.12 kullanın. Windows PowerShell için aşağıdaki komutları çalıştırın.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest -v
.venv\Scripts\python.exe trader.py --dry-run
.venv\Scripts\python.exe -m http.server 8000 --bind 127.0.0.1 --directory dry
```

macOS veya Linux'ta aynı işlemler şöyle yürütülür.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python trader.py --dry-run
python -m http.server 8000 --bind 127.0.0.1 --directory dry
```

[Paneli açın](http://127.0.0.1:8000/). Tarayıcıda HTML dosyasına çift tıklamak yerine bu adresi kullanın. Sunucu Ctrl+C ile durur. Testte görülen 429 ve zaman aşımı uyarıları bilinçli olarak üretilir. Kuru mod piyasa ve Gemini API'lerine bağlanmaz. Paket kurulumu ve ilk grafik yüklemesi için internet gerekir. Chart.js cdnjs üzerinden gelir.

İlk kuru çalışmada BTC için 2.000 TL teminatlı 3× long ve 1.500 TL spot altın açılır. 4.000 TL ETH emri reddedilir. 9 TL komisyon sonrası toplam 9.991 TL, nakit 6.491 TL olmalıdır. Sonraki kuru çalışmalar dry klasöründeki durumu sürdürür. Örneği sıfırlamak için yalnız dry klasörünü yeniden adlandırın. Örnek veriler yayına taşınmaz.

## 2. Herkese açık GitHub deposu oluşturun

[GitHub New](https://github.com/new) üzerinden boş bir **Public** depo oluşturun. Örnek ad ai-trader. README ekleme kutusunu boş bırakın. Varsayılan dal main olmalı. Klasörü GitHub Desktop ile yayımlayabilir veya Git yüklü terminalde KULLANICI ve depo adını değiştirerek şunları çalıştırabilirsiniz.

```bash
git init -b main
git add .
git status --short
git commit -m "Sanal trader"
git remote add origin https://github.com/KULLANICI/ai-trader.git
git push -u origin main
```

ZIP'in kendisini yüklemeyin. Depo kökünde trader.py, market.py, test_trader.py, requirements.txt, index.html, manifest.json, sw.js ve iki PNG olmalı. Gizli .github/workflows/trade.yml ve .gitignore dosyalarının da yüklendiğini kontrol edin. Hiçbir anahtar veya .env dosyası eklemeyin. Başlangıçta data.json bulunmaması normaldir.

## 3. Pages ve Actions ayarlarını yapın

- Settings → Pages → Build and deployment → Source altında **GitHub Actions** seçin.
- Actions izinlerinde GitHub'ın resmî eylemlerine izin verin. İş akışı contents: write, pages: write ve id-token: write ister. Kuruluş kuralları veya main koruması botun push işlemini engelliyorsa bu simülasyona özel boş bir kişisel depo kullanın.
- İş akışı önce veri dosyalarını commit edip push eder. Ardından yalnız panel, ikonlar ve data.json içeren Pages paketini yayımlar. Bu ikinci adım, GITHUB_TOKEN ile atılan commit'in otomatik Pages derlemesini tetiklememesi nedeniyle gereklidir.

## 4. Ücretsiz Gemini anahtarını ekleyin

1. [Google AI Studio](https://aistudio.google.com/apikey) içinde ücretsiz kota sunan ve faturalandırma bağlanmamış bir proje seçin. API anahtarı oluşturun. [Model fiyatlarını](https://ai.google.dev/gemini-api/docs/pricing) ve [kota durumunu](https://ai.google.dev/gemini-api/docs/rate-limits) kontrol edin. Kullanılabilirlik bölgeye ve projeye bağlıdır. Ücretli katmanı açmayın.
2. GitHub deposunda Settings → Secrets and variables → Actions → New repository secret seçin. Ad olarak GEMINI_API_KEY ve değer olarak anahtarı girin. Anahtarı kod, ekran görüntüsü, README, sohbet veya log içinde paylaşmayın.
3. Kraken ücretsiz ve anahtarsız ana kaynaktır. Yedek için [CoinGecko Demo](https://www.coingecko.com/en/api) ücretsiz anahtarını COINGECKO_API_KEY adıyla aynı yere eklemeniz önerilir. Anahtar yoksa genel erişim denenir, hizmet bunu reddedebilir. Binance kullanılmaz.
4. Varsayılan Gemini modeli gemini-3.1-flash-lite. Erişim yoksa trader.py başında MODEL değerini hesabınızda generateContent ve JSON yanıtını destekleyen bir ücretsiz modelle değiştirin.

## 5. İlk canlı veri çalışmasını doğrulayın

Actions → Sanal Trader → Run workflow → main → Run workflow. Bu işlem de günlük çağrı ve işlem bütçesine dahildir. Canlı mod yalnız Actions içinde gerçek piyasa verisiyle sanal işlem yapar.

- trade ve publish işleri yeşil olmalı. Son commit'te data.json ve runtime.json, API isteği ayrıldıysa quota.json görünür.
- data.json içinde guncelleme, portfoy, ai_notlari ve kiyas alanlarını kontrol edin. Gemini'nin emir vermemesi geçerlidir. AI notunda hata varsa yeşil iş akışı tek başına AI erişimini kanıtlamaz.
- Settings → Pages bağlantısını açın. Örnek adres https://KULLANICI.github.io/ai-trader/ biçimindedir. İlk değerlemede tek nokta vardır. İkinci değerlemede çizgi oluşur.
- iPhone'da Safari → Paylaş → Ana Ekrana Ekle. Panel her beş dakikada ve Yenile düğmesinde veriyi yeniden okur. Yenile yeni işlem başlatmaz. Çevrimdışı kayıt varsa uyarıyla gösterilir. Grafik kitaplığı ilk ziyarette henüz önbelleğe girmemiş olabilir.

## Zamanlama ve maliyet

İstanbul saatinde 00, 02, 04, 06, 08, 10, 12, 14, 16, 18, 20 ve 22 için planlanır. İş yükü nedeniyle gecikme veya atlanan tetikleme olabilir. Kesintisiz çalışma garantisi yoktur. Standart GitHub-hosted ubuntu-latest runner ve herkese açık Pages kullanılır. Ücretli runner, ücretli veri kaynağı ve sunucu gerekmez. Depo GitHub'ın zamanlanmış çalışma ve kullanım limitlerine tabidir. Uzun süre etkin olmayan herkese açık depolarda zamanlama durabilir.

Tek ayar ARALIK_SAAT değeridir. GitHub cron alanı Python okuyamadığı için değişiklikten sonra proje kökünde aşağıdaki üretim komutunu çalıştırıp iki dosyayı birlikte gönderin. 1, 2, 3, 4, 6, 8, 12 veya 24 seçilebilir. En fazla 12 çağrı sınırı aralıktan bağımsızdır.

```bash
python trader.py --sync-cron
git add trader.py .github/workflows/trade.yml
git commit -m "Tarama aralığını güncelle"
git push
```

Aynı gruptaki çalıştırmalar eşzamanlı ilerlemez. Her Gemini isteğinden **önce** İstanbul gününe göre quota.json sayacı commit edilip push edilir. Sayaç ayrılmazsa API çağrısı yapılmaz. 429 için 5 saniye sonra tek tekrar, bozuk JSON veya yanlış şema için bir düzeltme isteği vardır. İkisi de 12 hakkından düşer. Tekrarlar son çalışmalarda beklemeye yol açabilir. API çalışmasa da fiyat, faiz, finansman ve zorunlu likidasyon işlemleri devam eder. Sayacı silmeyin. Sınır tek depo ve korunmuş git geçmişi içindir. Aynı anahtarı kullanan başka uygulamalar bu sayaca dahil değildir.

## Muhasebe ve tercihler

- BIST listesi ve tüm risk ayarları trader.py başındadır. XU100.IS yalnız kıyastır. XIST seansı, tatiller ve yarım günler exchange_calendars ile denetlenir. Takvim okunamazsa hisseler kapalı sayılır. Özel işlem durdurmaları ve devre kesiciler simüle edilmez. Hisse dışındaki işlemler BIST saatine bağlı değildir. Hafta sonu altın ve dövizde son geçerli fiyat taşınabilir.
- AL ve SAT spot, LONG_AC ve SHORT_AC teminatlı, KAPAT teminatlı işlemden çıkıştır. Varlık başına tek pozisyon ve tam çıkış vardır. Çıkışta miktar ve kaldıraç giriştekiyle aynı olmalıdır. Kesirli adet kullanılır. AI fiyat veremez. Beklenmeyen alanlar şemayı geçemez. Şema hatası ile geçerli şemadaki reddedilen emir ayrı değerlendirilir.
- %30 kuralı açılıştan hemen önceki net portföyün yüzdesi olarak **teminatı** sınırlar. 10.000 TL ile 3.000 TL teminat ve 5× kaldıraç 15.000 TL nominal maruziyet oluşturabilir. Bu, nominal değere %30 sınırı uygulamaktan daha risklidir. Günlük üç hak açılış ve kapanışları birlikte kapsar. Reddedilen emirler ve likidasyonlar sayılmaz. Haklar bitse bile pozisyon likide olabilir.
- Komisyon giriş ve normal çıkıştaki nominal TL tutarı üzerinden kriptoda %0,1, hissede, altında ve dövizde %0,2. Mevduatta sıfır. Finansman 1× üzerinde giriş nominali × 0,0003 × geçen saniye / 86400 şeklinde nakitten düşer. Likidasyon gerçek anı bilinmediğinden tespit zamanına kadar finansman alınır. Serbest nakit masraftan eksiye düşerse yeni açılış engellenir. Net değer nakit + teminatlar + brüt gerçekleşmemiş K/Z'dir. İşlemdeki kar_zarar komisyon öncesidir. Spot mevduat endeksi günlük 0,0008 varsayımsal net bileşik oranla zamanla artar. Boşta kalan TL faiz kazanmaz.
- Long eşiği giriş × (1 − 1/k), short eşiği giriş × (1 + 1/k). Mum dibi veya tepesi eşiğe değerse tüm teminat gider. Tampon veya ek tasfiye komisyonu yoktur. SPOT likide edilmez. Veri kesintisinde son değer korunur ve varlığa emir kabul edilmez. Sonraki başarılı kontrolde o varlığın son kontrol zamanından itibaren mumlar incelenir.
- yfinance 5 dakikalık mumlar, Kraken OHLC 5 dakika, CoinGecko Demo OHLC yaklaşık 30 dakika ve ayrı son fiyat. Çapraz TL hesaplarında eşleşen USD/TL mum aralığı kullanılır. GC=F × USDTRY / 31,1035 yaklaşık gram fiyatıdır. Bu vadeli ons göstergesidir. Farklı piyasalarda tepe ve dipler aynı saniyede oluşmayabilir. Sınırdaki ilk mumun giriş öncesi kısmı da dahil olabilir. Bu yüzden likidasyon kontrolü muhafazakâr bir yaklaşımdır. Geç gelen veriler, eksik mumlar veya yedek kaynağın henüz kapanmamış mumları nedeniyle gerçek hareket kaçabilir. Çok uzun kesinti sonrası sağlayıcı geçmişi yetmiyorsa veri beklemede kalabilir.
- Portföy, pozisyonlar, işlemler, kıyaslar ve AI notları data.json içindedir. İstenen şemayı değiştirmemek için kıyas bazları, varlık bazındaki son kontrol saatleri ve mevduat endeksi runtime.json içinde saklanır. İlk çalışmada fiyat yoksa ilk geçerli fiyat o seri için baz olur. Kıyaslar komisyonsuz al-tut senaryolarıdır. 30 günden eski portföy ve kıyas noktaları İstanbul gününün son değerine indirilir. Emir ve not geçmişi saklanır.
- Gerçek alım satım yapılmaz. Makas, vergi, temettü, bölünme, emir defteri ve gerçek borsa tasfiye kuralları modellenmez. Bu deney herhangi bir getiri hedefini garanti etmez. Önceki ChatGPT göreviyle veri paylaşmaz.

## Sorun giderme

- HTTP 401 veya 403 durumunda secret adını, ücretsiz proje izinlerini ve bölgesel erişimi kontrol edin. 404 model adını, 429 kotayı kontrol etmeyi gerektirir. Anahtar olmadan emir gönderilmez.
- Pages 404 verirse kaynak olarak GitHub Actions seçildiğini ve publish işinin tamamlandığını doğrulayın. Push engellenirse contents yazma iznini kontrol edin. Git geçmişini zorla ezmeyin.
- Birlikte tutulan data.json ve runtime.json dosyalarından biri eksikse yanlış bakiye üretmemek için işlem durur. İki dosyayı aynı sağlam commit'ten geri yükleyin. Yeni deney için yedek aldıktan sonra yalnız bu ikisini birlikte kaldırın. quota.json günlük bütçeyi korumalıdır.
- Durdurma işlemi Actions → Sanal Trader → Disable workflow ile yapılır. Otomasyon süresizdir.

## Teknik başvuru

[GitHub zamanlama](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) · [Pages yayını](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [Gemini JSON](https://ai.google.dev/gemini-api/docs/structured-output) · [Kraken OHLC](https://docs.kraken.com/api/docs/rest-api/get-ohlc-data/) · [CoinGecko OHLC](https://docs.coingecko.com/reference/coins-id-ohlc)
