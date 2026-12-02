# Scraping Arena — Demo Senaryosu (~10 dakika)

> Ekran düzeni: Tarayıcıda 1. sekme **Scraping Arena** (`http://localhost:8501`), 2. sekme **gerçek Wikipedia sayfası**, 3. sekme **Snapshot v2** (Pages adresi), 4. sekme **Claude** (Firecrawl connector açık).
> Projeksiyon 1920 px'ten darsa sidebar'ı mod seçtikten sonra `«` ile kapatın. Sütunlar genişler.

---

## Demodan bir gün önce — kontrol listesi

- [ ] `git pull`, ardından `source .venv/bin/activate`, ardından `pip install -r requirements.txt` (hata yok)
- [ ] `.env`: `OPENAI_API_KEY`, `FIRECRAWL_API_KEY`, `SNAPSHOT_BASE_URL` dolu. Sidebar'da ikisi de **✓**, "Snapshots: https://…github.io/…" görünüyor
- [ ] GitHub Pages çalışıyor: `…/v1/` ve `…/v2/` tarayıcıda açılıyor (README bölüm 5)
- [ ] Firecrawl kredisi yeterli (her JSON scrape birkaç kredi harcar; dashboard'dan bakın). OpenAI hesabında bakiye var
- [ ] `python check_all.py` → sonda **ALL AS EXPECTED**. Bu komut aynı zamanda:
  - Scrapling hafızasını sıfırlar ve **v1 ile öğretir**
  - **Replay cache'ini doldurur** (`cache/replay/` altında 12 dosya olmalı)
- [ ] Uygulamada her modu bir kez **Run all** ile çalıştırın, replay kayıtları en güncel olsun
- [ ] **Ekran kaydı alın** (QuickTime / OBS / Win+G): Live → v1 → v2 akışının tamamı + Claude kapanışı. İnternet ve replay de çökerse son yedek bu
- [ ] **Any URL** modunu bir kez deneyin (varsayılan örnek ve `https://books.toscrape.com`); iki LLM sütunu da ✓ vermeli. Classic ve Scrapling "Not applicable" der
- [ ] Claude'da Firecrawl connector'ü açık. Ana prompt'u bir kez deneyin ve çıktının ekran görüntüsünü alın
- [ ] Bilgisayar: bildirimler kapalı (Rahatsız Etmeyin), tarayıcı zoom %100–110, terminal font büyük

## Demodan beş dakika önce — kontrol listesi

- [ ] İnternet bağlantısı (mümkünse kablolu ya da telefon hotspot'u hazır)
- [ ] `streamlit run app.py` açık. Sidebar'da anahtarlar **✓**, Replay **kapalı**
- [ ] Scrapling hafızası **dolu**: sidebar'da "1 saved fingerprint(s)". 0 ise **Snapshot v1 → Scrapling → Run** (2 sn)
- [ ] Mod: **Live — Wikipedia**, ekran temiz (sayfayı yenileyin)
- [ ] Sekmeler sırada: Arena · Wikipedia · v2 · Claude
- [ ] Bu dosya ikinci ekranda ya da telefonda açık

---

## 1) Tanıtım — 0:00 → 1:00

**Tıkla:** 2. sekme (Wikipedia) → "Highest-grossing films" tablosunu göster → 1. sekmeye dön.

**Söyle:**
> "Herkesin bildiği bir sayfa: Wikipedia'nın en çok hasılat yapan filmler listesi. Amacımız basit: ilk 10 filmin sırasını, adını, dünya hasılatını ve yılını çekmek. Bunu dört farklı yöntemle, aynı anda yapacağız: klasik selector'lar, Scrapling'in kendini onaran selector'ları ve selector hiç kullanmayan iki LLM tabanlı yöntem, ScrapeGraphAI ve Firecrawl. Hiçbir sonuç önceden yazılmış değil, her şey şu anda çekiliyor."

**Ters giderse:** Wikipedia açılmıyorsa sadece arenayı göster: "Sayfayı birazdan dört yöntemle zaten göreceğiz."

---

## 2) Live modda "Run all" — 1:00 → 4:00

**Tıkla:** Mod **Live — Wikipedia** → **▶ Run all**.

**Göster ve söyle (sütunlar dolarken):**
1. Classic ve Scrapling saniyenin altında ya da 1–2 saniyede dolar:
   > "Klasik yöntem ve Scrapling neredeyse anında bitti. İkisi de HTML'de nereye bakacağını biliyor."
2. ScrapeGraphAI ve Firecrawl daha uzun sürer, maliyet satırına dikkat çek (token/$ ve Firecrawl kredisi). Prova ölçümleri (2026-12-01): Classic ~1 sn, Scrapling <1 sn, **Firecrawl ~13 sn (5 kredi)**, **ScrapeGraphAI ~45–50 sn (~139k token ≈ $0.01–0.02)**. Snapshot modlarında ScrapeGraphAI ~9 sn sürer. ScrapeGraphAI'ı beklerken 3. ve 4. maddeleri anlatın.
   > "LLM yöntemleri daha yavaş ve her çalıştırmanın bir maliyeti var. Bu sayfa 2 MB HTML ve 89 tablo içeriyor; LLM bunun içinden doğru tabloyu kendisi buldu."
3. Classic **Show code**'u aç:
   > "Klasik yöntem: `table.wikitable`, sonra satırlar, sonra hücre indeksleri. Sayfanın yapısını ezbere biliyor."
4. ScrapeGraphAI **Show code**'u aç:
   > "Burada hiç selector yok. Sadece İngilizce bir cümle ve istediğimiz alanların şeması var."
5. Gross sütununa işaret et:
   > "Wikipedia'da bazı rakamların önünde dipnot harfleri var, örneğin Titanic'te 'T'. Dört yöntemin çıktısı aynı formata normalize ediliyor ki adil karşılaştıralım."

**Not:** Live modda "Ground truth: n/a" yazar, çünkü Wikipedia'daki rakamlar her gün değişebilir. Doğruluğu snapshot'larda ölçeceğiz.

**Ters giderse:**
- Bir LLM sütunu 60 sn'den uzun sürerse: "Bulut API'leri sahnede de yavaş olabiliyor, bu da gerçek bir karşılaştırma noktası" deyip devam edin. Sonucu 3. adımda görürsünüz.
- İnternet ya da API giderse: sidebar → **Replay mode** aç → **Run all**. Başlıkta sarı **REPLAY** etiketi çıkar:
  > "Sahne interneti bizi yarı yolda bıraktı. Bu dün gece aynı uygulamayla alınmış gerçek kayıt; dürüst olmak için REPLAY etiketi görünüyor."
- Anahtar ✗ görünüyorsa: o sütun "⚠ Skipped" der, Classic ve Scrapling ile devam edin.

---

## 3) v1 → v2: Tasarım değişince ne olur? — 4:00 → 7:00

**Tıkla:** Mod **Snapshot v1 (original)** → **▶ Run all**.

**Söyle:**
> "Şimdi aynı sayfanın sabit bir kopyası, GitHub Pages'te duruyor. Verisini bildiğimiz için her yöntemin kaç satırı doğru çektiğini ölçebiliyoruz."

- Dört sütunda "**10/10 correct**" (ya da bir LLM'de 9/10 ise kırmızı hücreyi göster: "LLM'ler de hata yapar, işte canlı bir örnek").
- Sidebar'da "Scrapling memory: 1 saved fingerprint":
  > "Scrapling bu sayfada, aradığı elementin bir parmak izini sakladı: tag'i, attribute'ları, DOM'daki yolu, ebeveyni, kardeşleri."

**Tıkla:** 3. sekme (v2 sayfası) → kısaca göster:
> "Site tasarımını yeniledi. Veri aynı, ama class adları değişti, tablo yeni kutuların içine girdi, film adları artık başka tür bir hücrede. Bu her gün olan bir şey."

**Tıkla:** Arenaya dön → Mod **Snapshot v2 (redesigned)** → **▶ Run all**.

**Göster ve söyle:**
1. **Classic: ✗ Failed**, kırmızı hata kutusu:
   > "Klasik scraper kırıldı: `table.wikitable` artık yok. Gerçek hayatta bu, gece 3'te gelen bir alarm demek."
2. **Scrapling: ✓ Success, 10/10**, alt satırda "Selector matched NOTHING → element relocated by adaptive fingerprint ✨":
   > "Scrapling aynı selector'ı kullandı, selector hiçbir şey bulamadı. Ama Scrapling sayfadaki her elementi kayıtlı parmak iziyle karşılaştırdı ve doğru elementi yeniden buldu. Kodda tek satır bile değişmedi."
3. **ScrapeGraphAI ve Firecrawl: ✓**:
   > "LLM yöntemleri zaten selector kullanmıyordu, bu yüzden tasarım değişikliğinden etkilenmediler. Bedeli: daha yavaşlar, para tutuyorlar ve arada bir yanlış rakam yazabiliyorlar."
4. (Süre kalırsa) Dürüst ders:
   > "Bunu hazırlarken Scrapling'e önce tablonun kendisini hatırlattık. Yeni tasarımda yanlış tabloyu, enflasyon tablosunu seçti. Çünkü iki tablo yapısal olarak neredeyse aynıydı. Adaptive selector sihir değil, neyi hatırlattığınız önemli."

**Ters giderse:**
- Scrapling v2'de "no saved fingerprint" derse hafıza boş demektir: **Snapshot v1 → Scrapling → Run**, sonra tekrar v2. Bunu da anlatın: "Önce öğrenmesi gerekiyor, işte öğreniyor."
- Pages açılmıyorsa en hızlı çözüm **Replay mode**. Yerel sayfalara geçmek isterseniz: `.env` içinde `SNAPSHOT_BASE_URL` satırını `#` ile kapatın, uygulamayı yeniden başlatın, önce **v1 → Scrapling → Run** (yerel sunucu farklı bir alan adı olduğu için Scrapling'in yeniden öğrenmesi gerekir), sonra v2. Firecrawl "public URL gerekli" der, diğer üç yöntem çalışır.

---

## 3b) (İsteğe bağlı, ~1,5 dk) Hiç görmediğimiz bir sayfa: Any URL

**Tıkla:** Mod **Any URL — LLM only** → URL: `https://books.toscrape.com` → Prompt: `List every book on this page with title, price and star rating` → **▶ Run all**.

**Söyle:**
> "Şimdiye kadar herkes aynı film tablosunu çekti. Peki hiç hazırlık yapmadığımız bir siteye gidersek? Classic ve Scrapling için yeni selector, yani yeni kod yazmamız gerekirdi; bu yüzden 'Not applicable' diyorlar. LLM yöntemleri ise sadece cümleyi okuyor: tablonun sütunlarını bile prompt belirliyor."

**Ters giderse:** Bir sütun hata verirse mesajı okuyun; uygulama nedenini yazıyor (robots.txt, giriş gerekli, tarayıcı gerekli…). Varsayılan Wikipedia örneğine dönün.

---

## 4) Claude + Firecrawl ajan kapanışı — 7:00 → 10:00

**Tıkla:** 4. sekme (Claude, Firecrawl connector açık) → **ana prompt**'u yapıştır → gönder.

**Söyle (ajan çalışırken):**
> "Şimdiye kadar biz 'şu sayfadan şu tabloyu çek' dedik. Ajan yaklaşımında hedefi söylüyoruz, hangi sayfalara gideceğine ajan kendisi karar veriyor. Liste sayfasından filmleri buluyor, sonra her filmin kendi sayfasına gidip yönetmeni çekiyor."

İzleyiciye ajanın attığı adımları (scrape / search çağrıları) gösterin. Sonuç tablosu gelince:
> "Dört yöntemi tek sayfada karşılaştırdık; ajan ise birden fazla sayfayı kendi planlayıp gezdi. Scrapling hızlı ve ucuz ama yapıyı bilmesi gerekiyor. LLM'ler esnek ama yavaş ve pahalı. Ajanlar ise planlamayı da üstleniyor."

### Ana prompt
```
Wikipedia'daki "List of highest-grossing films" sayfasından en çok hasılat yapan ilk 5 filmi bul. Sonra her filmin kendi Wikipedia sayfasına git ve yönetmenini ve film süresini (running time) çek. Sonucu Sıra, Film, Yönetmen, Süre, Dünya hasılatı sütunlarıyla Türkçe bir tablo olarak ver ve her satıra kullandığın sayfanın linkini ekle.
```

### Yedek prompt 1 (ana prompt takılırsa ya da çok uzun sürerse)
```
Wikipedia'da en çok hasılat yapan filmler listesindeki ilk 3 filmin Wikipedia sayfalarına git ve her birinin bütçesini (budget) çek. Dünya hasılatını bütçeye bölüp "hasılat/bütçe" oranını hesapla ve Film, Bütçe, Hasılat, Oran sütunlarıyla bir tablo yap. Hangi sayfalardan veri aldığını da yaz.
```

### Yedek prompt 2 (farklı bir sayfa zinciri)
```
Wikipedia'daki "List of highest-grossing films" sayfasında "Timeline of the highest-grossing film record" bölümünü bul. Rekoru en son elinde tutan 4 filmi listele, her birinin kendi Wikipedia sayfasından yönetmenini ve ilk vizyon yılını çek ve kronolojik bir tablo yap.
```

**Ters giderse:**
- Connector hata verirse ya da 2 dakikayı geçerse: yedek prompt 1'i yeni bir sohbette deneyin (daha az sayfa gerektirir).
- Hiçbiri olmazsa: bir gün önce alınan ekran görüntüsünü ya da ekran kaydını gösterin. "Bu dün gece aynı prompt'la alınmış çıktı" deyin.
- Kapanış cümlesi her durumda aynı: dört yöntemin artı/eksi özeti (yukarıdaki son alıntı).

---

## (İsteğe bağlı) Soru gelirse: "50 film olsa?"

Sidebar → **Films to scrape: 50** → **Run all**. Classic ve Scrapling yine 1 saniyenin altında 50/50 verir. ScrapeGraphAI live'da ~67 sn, Firecrawl ~36 sn sürer; maliyet neredeyse aynı kalır, çünkü maliyeti çıktı değil sayfanın uzunluğu belirler. Bitince tekrar **10**'a dönün; 10'luk sonuçlar ayrı saklandığı için hemen geri gelir.

## Hızlı başvuru

| Durum | Hamle |
|---|---|
| İnternet/API gitti | Sidebar → **Replay mode** (REPLAY etiketi görünür) |
| Scrapling v2 başarısız | v1 → Scrapling → Run, sonra v2 |
| Firecrawl "public URL required" | `.env` → `SNAPSHOT_BASE_URL`, uygulamayı yeniden başlat |
| Ekran dar, tablolar sıkışık | Sidebar'ı kapat (`«`) ya da tarayıcı zoom %90 |
| Any URL'de sütun hata verdi | Mesajı okuyun; varsayılan örneğe (tallest buildings) dönün |
| Uygulama dondu | Terminalde `Ctrl+C`, `streamlit run app.py`; sonuçlar cache'te, Replay ile geri gelir |
