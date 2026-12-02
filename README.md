# Scraping Arena — aynı sayfayı 4 farklı yöntemle çekmek

"Web Scraping Using AI Agents (i.e. Scrapling)" sunumunun canlı demosu. Aynı web sayfasından aynı veri (**ilk 10 film — sidebar'dan 25 ya da 50 de seçilebilir: `rank`, `title`, `worldwide_gross`, `year`**) dört yöntemle, tek ekranda, yan yana çekilir:

| Sütun | Yöntem | Nasıl buluyor? |
|---|---|---|
| **Classic** | `requests` + `BeautifulSoup` | Elle yazılmış katı CSS selector'ları |
| **Scrapling** | `scrapling` 0.5 `Fetcher` | Aynı tür selector, ama *adaptive* (kendini onaran) |
| **ScrapeGraphAI** | `SmartScraperGraph` + LLM | Selector yok, doğal dil prompt'u |
| **Firecrawl** | `firecrawl-py` v4 bulut API | Selector yok, JSON şeması + prompt |

Demonun asıl anı: Sayfanın **yeniden tasarlanmış** halinde (Snapshot v2) Classic **bozulur**, Scrapling elementi parmak iziyle **yeniden bulur**, LLM tabanlı yöntemler de **çalışmaya devam eder**. Hiçbir sonuç hardcode edilmez; her sayı o anda çekilir. Replay modu yalnızca önceki gerçek çalıştırmaların kaydını gösterir ve ekranda **REPLAY** etiketi görünür.

---

## İçindekiler
1. [Hedef sayfa ve neden bu sayfa](#1-hedef-sayfa-ve-neden-bu-sayfa)
2. [Kurulum (macOS ve Windows)](#2-kurulum)
3. [API anahtarları ve `.env`](#3-api-anahtarları-ve-env)
4. [Çalıştırma](#4-çalıştırma)
5. [GitHub Pages kurulumu (snapshot sayfaları)](#5-github-pages-kurulumu)
6. [Snapshot v2'de neler değişti?](#6-snapshot-v2de-neler-değişti)
7. [Scrapling hafızası: nerede, nasıl sıfırlanır, nasıl öğretilir](#7-scrapling-hafızası)
8. [Kendi klasik kodunuzu nasıl eklersiniz](#8-kendi-klasik-kodunuzu-nasıl-eklersiniz)
9. [Replay modu (sahne yedeği)](#9-replay-modu)
10. [Any URL modu (herhangi bir sayfa, sadece LLM yöntemleri)](#10-any-url-modu)
11. [Wikipedia kuralları ve lisans](#11-wikipedia-kuralları-ve-lisans)
12. [Bonus: Scrapling MCP sunucusunu Claude Desktop'a eklemek](#12-bonus-scrapling-mcp-sunucusu)
13. [Sorun giderme](#13-sorun-giderme)
14. [Proje yapısı](#14-proje-yapısı)

---

## 1. Hedef sayfa ve neden bu sayfa

**Hedef:** İngilizce Wikipedia — [List of highest-grossing films](https://en.wikipedia.org/wiki/List_of_highest-grossing_films)

Sayfayı inceledim ve varsayılan hedefte kaldım, çünkü:

- Ana sıralama tablosu sayfadaki **ilk** `table.wikitable`. Satırlar düz: `td` Rank, `td` Peak, `th[scope=row]` Title, `td` Worldwide gross, `td` Year, `td` Ref. İç içe tablo ya da birleştirilmiş hücre yok.
- Herkesin tanıdığı bir sayfa ve robots.txt bu sayfaya izin veriyor (kontrol edildi).
- Demoyu ilginç kılan gerçek zorluklar da var:
  - Sayfa yaklaşık **2,2 MB HTML** ve **89 tablo** içeriyor. LLM yöntemleri için bu gerçek bir "samanlıkta iğne" problemi.
  - Hemen altında aynı türden ikinci bir tablo var ("adjusted for inflation"). İçinde de Avatar, Titanic ve Avengers geçiyor.
  - Gross hücrelerinde dipnot işaretleri var (`T$2,257,906,828`, `NZ$…`, `SM$…`), bazı başlıklarda `†` bulunuyor. Uygulama bunları her yöntem için aynı şekilde normalize ediyor (`scrapers/common.py → normalize_rows`).

Snapshot'lar `data/snapshot_source.json` içindeki **2026-12-01** tarihli gerçek veriden üretilir (tablonun tamamı, yani 50 film + enflasyon tablosundan 5 satır + gerçek dipnot metinleri; rank, peak ve gross hücrelerindeki dipnot işaretleri de korunur). `data/ground_truth.json` (50 satır; uygulama seçilen ilk N satırla karşılaştırır) aynı dosyadan türetilir. v1, v2 ve ground truth bu sayede birbirinden kopamaz:

```bash
python tools/build_snapshots.py   # docs/v1, docs/v2, docs/index.html, data/ground_truth.json
```

> Live modda ground truth karşılaştırması yapılmaz ("n/a"), çünkü Wikipedia'daki rakamlar değişebilir.

---

## 2. Kurulum

Gereken: **Python 3.10–3.12** (3.12 ile test edildi). Python 3.13/3.14 ile `scrapegraphai`/langchain bağımlılıkları sorun çıkarabilir.

### macOS

```bash
cd scraping-arena
python3.12 -m venv .venv            # python3.12 yoksa: brew install python@3.12
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # sonra .env'i doldurun (bölüm 3)
```

> `uv` kullanıyorsanız: `uv venv --python 3.12 .venv && uv pip install -r requirements.txt`

### Windows (PowerShell)

```powershell
cd scraping-arena
py -3.12 -m venv .venv               # Python 3.12'yi python.org'dan kurun ("Add to PATH" işaretli)
.\.venv\Scripts\Activate.ps1         # hata verirse: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
copy .env.example .env
```

### Playwright gerekiyor mu?

**Hayır.** Dört yöntemin hiçbiri tarayıcı açmıyor:
- Scrapling'in basit `Fetcher`'ı (curl_cffi) Wikipedia için yeterli.
- ScrapeGraphAI'a HTML'i biz veriyoruz (bkz. bölüm 11).
- Firecrawl tarayıcıyı kendi sunucularında çalıştırıyor.

Yalnızca isteğe bağlı olarak Scrapling'in tarayıcılı fetcher'larını (`StealthyFetcher`) ya da MCP sunucusunun tarayıcı araçlarını denemek isterseniz şunu çalıştırın:

```bash
scrapling install          # Scrapling'in tarayıcı bağımlılıkları (playwright chromium dahil)
```

---

## 3. API anahtarları ve `.env`

`.env` git'e **girmez** (`.gitignore`'da). Uygulama anahtarları asla göstermez; sidebar'da sadece ✓/✗ görünür.

| Değişken | Ne için | Yoksa |
|---|---|---|
| `OPENAI_API_KEY` | ScrapeGraphAI (varsayılan model `openai/gpt-4o-mini`) | ScrapeGraphAI sütunu "⚠ Skipped" |
| `SCRAPEGRAPH_MODEL` | Model seçimi. Alternatif: `ollama/llama3.2` | Varsayılan `openai/gpt-4o-mini` |
| `OLLAMA_BASE_URL` | Ollama adresi | `http://localhost:11434` |
| `FIRECRAWL_API_KEY` | Firecrawl ([firecrawl.dev](https://www.firecrawl.dev) → API Keys) | Firecrawl sütunu "⚠ Skipped" |
| `SNAPSHOT_BASE_URL` | GitHub Pages adresi, örn. `https://furkangncr.github.io/scraping-arena` (sonda `/` yok) | Yerel sunucu `http://127.0.0.1:8765` kullanılır; Firecrawl "public URL gerekli" der |

**Ollama alternatifi:** `ollama serve`, ardından `ollama pull llama3.2`, ardından `.env` içine `SCRAPEGRAPH_MODEL=ollama/llama3.2`. Küçük yerel modeller 2 MB'lık live sayfada çok yavaş kalır ve daha sık hata yapar; snapshot modlarında daha anlamlıdır. *(Bu makinede Ollama kurulu olmadığı için bu yol test edilmedi.)*

---

## 4. Çalıştırma

```bash
source .venv/bin/activate              # Windows: .\.venv\Scripts\Activate.ps1
streamlit run app.py                   # http://localhost:8501
```

Arayüzde:

- **Sidebar:**
  - Mod (Live / Snapshot v1 / Snapshot v2)
  - Hedef URL (moda göre otomatik dolar, düzenlenebilir)
  - **Films to scrape: 10 / 25 / 50** (varsayılan 10; `.env` içinde `TOP_N=50` ile değiştirilebilir)
  - Prompt (seçilen sayıya göre otomatik güncellenir: "List the top 50 films…")
  - Anahtar durumları
  - **Reset Scrapling memory**
  - **Replay mode**
- **▶ Run all** dört yöntemi paralel çalıştırır. Her sütun kendi işi bitince dolar, böylece hız farkı canlı görünür. Her sütunun ayrıca kendi **Run** butonu var.
- Her sütunda şunlar var:
  - Büyük durum rozeti (✓ Success / ✗ Failed / ⚠ Skipped, metin + renk)
  - Süre, satır sayısı, maliyet (token/$ veya Firecrawl kredisi)
  - Snapshot modlarında **"x/N correct"** (N = seçilen film sayısı) ve kırmızıyla işaretlenmiş yanlış hücreler
  - Sonuç tablosu
  - **Show code**: o yöntemin gerçek kaynak kodu (`inspect.getsource` ile, kopya değil)

> **Tablo notu:** Sonuç tablosu `st.dataframe` yerine `st.table` ile çiziliyor. `st.dataframe` hücre içeriğini sarmadığı için dörtlü sütun düzeninde, projeksiyon genişliğinde gross ve yıl sütunlarını kesiyordu. `st.table` uzun başlıkları satır kaydırarak sığdırıyor ve Styler ile yanlış hücreleri vurgulayabiliyor.

### Prompt neyi değiştirir?

Prompt'u **yalnızca ScrapeGraphAI ve Firecrawl** okur. Classic ve Scrapling sabit selector'larla çalıştığı için her zaman ilk N satırı döndürür; prompt değiştiğinde sütunlarında "Prompt not used" notu görünür. Örneğin "1,5 milyar üzeri filmler" sorusunun doğru cevabı 17 filmdir.

Ölçülen sonuçlar (2026-12-01):

| Prompt | Sayfa | ScrapeGraphAI | Firecrawl |
|---|---|---|---|
| "Fiyatı 1.5B üzeri olan filmleri sırasıyla listele" | v1 snapshot | 17 ✓ | — |
| aynı | live (2,2 MB, 89 tablo) | **60** (tekrarlı, başka tablolardan karışık) | **25** (8 yanlış) |
| "From the main 'Highest-grossing films' ranking table only, list the films whose worldwide gross is above $1,500,000,000, in rank order…" | live | 17 ✓ | 17 ✓ |

Ders: Büyük sayfada LLM'e **hangi tabloyu ve hangi sütunu** kastettiğinizi söyleyin. ScrapeGraphAI sayfayı parçalara bölüp her parçaya ayrı soruyor ve cevapları birleştiriyor; tablo belirtilmezse başka tablolardaki filmler de listeye giriyor. Uygulama, LLM çıktısında tekrarlanan film adı görürse sütunda uyarı gösterir. Özel prompt'ta ground truth karşılaştırması yapılmaz.

### 10 yerine 50 film

Sidebar → **Films to scrape: 50**. Ölçümler (2026-12-01, `python check_all.py --top 50`):

| Yöntem | live | v1 | v2 | Not |
|---|---|---|---|---|
| Classic | 50 satır · ~1 sn | 50/50 | ✗ (beklenen) | |
| Scrapling | 50 satır · <1 sn | 50/50 | 50/50 (adaptive) | |
| ScrapeGraphAI | 50 satır · ~67 sn | 50/50 · ~35 sn | 50/50 · ~37 sn | live ≈ 141k token ≈ $0.01–0.02 |
| Firecrawl | 50 satır · ~36 sn | — | — | 5 kredi; v1/v2 50'lik testte ölçülmedi (10'lukta 10/10) |

Live modda dört yöntem 50/50 aynı satırları döndürdü. Maliyeti çıkan film sayısı değil, sayfanın uzunluğu belirlediği için 10 ile 50 arasında maliyet neredeyse aynı. LLM'ler ise 50 satır yazmak zorunda olduğu için belirgin şekilde yavaşlıyor. Projeksiyonda 50 satırlık tablolar uzun bir kaydırma gerektirdiğinden sahnede 10 önerilir; 50'yi "ölçeklenince ne oluyor" sorusuna cevap olarak gösterebilirsiniz.

50'ye çıkarken bulunan bir hata: Wikipedia'da 43. sıradaki *The Dark Knight Rises*'ın **rank** hücresinde bir dipnot var (`43 JP`). Scrapling'in "satır bir sayıyla mı başlıyor" filtresi önce bunu atlıyordu (49 satır). Filtre düzeltildi ve bu dipnot artık snapshot'larda da var.

### Doğrulama scripti

```bash
python check_all.py                   # Scrapling hafızasını sıfırlar → v1'de öğretir → v2'de test eder
python check_all.py --keep-memory     # hafızayı sıfırlamadan (demo öncesi)
python check_all.py --only classic scrapling --modes v1 v2
python check_all.py --top 50          # 10 yerine 50 film
```

Çıktısı **yöntem × mod** tablosudur: sonuç, satır sayısı, doğruluk, süre ve beklentiyle uyum (PASS / MISMATCH / SKIP). Beklenen sonuç:

- Classic: live ✓, v1 ✓, **v2 ✗**
- Scrapling: üç modda ✓ (v2'de adaptive ile)
- ScrapeGraphAI ve Firecrawl: üç modda ✓ (anahtar yoksa SKIP)

`check_all.py` her sonucu `cache/replay/`'e de yazar, yani **replay yedeğini de doldurur**.

---

## 5. GitHub Pages kurulumu

Firecrawl bulutta çalıştığı için `localhost`'a erişemez. Bu yüzden v1/v2 sayfaları herkese açık bir URL'de olmalı. Sayfalar `docs/` altında hazır: `docs/index.html`, `docs/v1/index.html`, `docs/v2/index.html`, `docs/.nojekyll`.

**Durum (2026-12-03): yayında.** https://furkangncr.github.io/scraping-arena/ — [v1](https://furkangncr.github.io/scraping-arena/v1/) · [v2](https://furkangncr.github.io/scraping-arena/v2/). Bu adreslerle `python check_all.py` sonucu 12/12 beklendiği gibi: Firecrawl v1 ve v2'de 10/10 (her biri 5 kredi), Scrapling v2'de adaptive ile 10/10.

Yeniden kurmak gerekirse (repo `FurkanGncr/scraping-arena` public; Pages'i repo sahibi açar):

1. GitHub → repo → **Settings → Pages**
2. **Source:** *Deploy from a branch* → Branch: `main`, klasör: `/docs` → **Save**
3. 1–2 dakika sonra adres görünür: `https://furkangncr.github.io/scraping-arena/`
   (Kontrol için `…/v1/` ve `…/v2/` adreslerini tarayıcıda açın.)
4. `.env` içine yazın:
   ```
   SNAPSHOT_BASE_URL=https://furkangncr.github.io/scraping-arena
   ```
5. Uygulamayı yeniden başlatın. Sidebar'da "Snapshots: https://…" görünmeli ve sarı uyarı kaybolmalı.

**Neden aynı alan adı önemli?** Scrapling parmak izlerini alan adına göre saklar. v1 ve v2 aynı Pages alan adında olduğu için v1'de öğrenilen bilgi v2'de bulunur (bkz. bölüm 7).

Snapshot'ları değiştirirseniz `python tools/build_snapshots.py` çalıştırın, commit edin ve push edin.

---

## 6. Snapshot v2'de neler değişti?

v2, v1 ile **aynı veriyi** taşıyan, "tasarımı yenilenmiş" bir sayfadır:

| # | Değişiklik | v1 | v2 |
|---|---|---|---|
| 1 | Tablo class'ı | `wikitable sortable plainrowheaders` | `data-grid ranking-table` (+ `id="top-grossing"`) |
| 2 | Ekstra wrapper | `div.mw-parser-output > table` | `section.panel > div.panel-body > div.scroll-x > table` |
| 3 | Başlık satırı | `tbody` içinde | `thead` içinde |
| 4 | Film adı hücresi | `<th scope="row"><i><a title=…>` | `<td class="col-title"><a>` (`title` attribute'u yok) |
| 5 | Sayfa iskeleti | `#mw-content-text`, `.mw-parser-output` | `.app-shell`, `main.article-body`, `.hero` |
| 6 | Sütun etiketi | "Worldwide gross" | "Worldwide box office" |
| 7 | İkinci (tuzak) tablo | `table.wikitable` | `table.data-grid.compact`, sayfanın hiçbir yerinde `wikitable` kalmadı |
| 8 | Görsel stil | Wikipedia (Vector) benzeri | Koyu üst bar, kartlar, sistem fontu, `†` yerine yeşil rozet |

**Değişmeyenler:** Sütun sırası (Rank, Peak, Title, Gross, Year, Source) ve film linklerinin `href`'leri. Gerçek redesign'larda da genelde içerik ve linkler aynı kalır, değişen class ve iskelettir.

**Sonuç (test edildi, `check_all.py`):**
- **Classic** `table.wikitable` bulamaz: `AttributeError: 'NoneType' object has no attribute 'select'`. Uygulama bunu sütunda okunur bir hata olarak gösterir, uygulama çökmez.
- **Scrapling** `table.wikitable th[scope=row] a` artık hiçbir şeye uymaz. Adaptive mod sayfadaki her elementi v1'de saklanan parmak iziyle puanlar ve "Avengers: Endgame" linkini **%64,3** skorla bulur (ikinci aday %51,9). Oradan tabloya çıkıp 10/10 doğru satırı okur.

### Ayarlama sırasında ne öğrendik (dürüst not)

İlk denemede Scrapling'e **tablonun kendisini** hatırlattık. v2'de Scrapling **yanlış tabloyu**, yani tuzak "adjusted for inflation" tablosunu seçti (skor 55,4 vs gerçek tablo 54,3). Sebebi: Scrapling'in parmak izi elementin tag, attribute, DOM yolu, ebeveyn ve kardeşlerini karşılaştırır; tablonun **içeriğine bakmaz**. İki tablo yapısal olarak neredeyse aynı olduğu için ayırt edilemedi.

Çözüm olarak v2'yi yumuşatmadık; **daha ayırt edici bir çapa** seçtik. Scrapling artık #1 filmin başlık linkini hatırlıyor (metin + `href` + yol), tabloyu oradan buluyor. Bu, sunumda anlatılabilecek iyi bir ders: *adaptive selector'lar sihir değil, neyi hatırlattığınız önemli.*

İkinci tuzak: Adaptive açıkken Scrapling virgüllü selector'ları (`"td, th"`) parçalayıp ayrı ayrı çalıştırıyor, bu da hücre sırasını bozuyor. Bu yüzden hücreler `tr.children` ile okunuyor.

---

## 7. Scrapling hafızası

- **Nerede?** `cache/scrapling_memory.db` (SQLite, `.gitignore`'da). Scrapling'in varsayılanı paket klasörünün içindeki `elements_storage.db`'dir. Biz `storage_args` ile proje içine aldık ki görünür ve kolay silinebilir olsun.
- **Anahtar:** `(alan adı, identifier)`. Identifier selector'ın kendisidir. Alan adı `tld` ile çıkarılır:

  | URL | Saklama anahtarı |
  |---|---|
  | `https://furkangncr.github.io/scraping-arena/v1/` | `furkangncr.github.io` |
  | `http://127.0.0.1:8765/v1/` | `default` |
  | Wikipedia | `wikipedia.org` (live modda hafıza kullanılmaz) |

  Yani **yerel sunucuyla öğretilen bilgi GitHub Pages'te geçerli değildir** (ve tersi). Demoda kullanacağınız adresle öğretin.
- **Akış:**
  - v1: `page.css(SELECTOR, auto_save=True)` ile eşleşen **ilk** elementin parmak izi kaydedilir.
  - v2: `page.css(SELECTOR, adaptive=True)` çalışır. Selector bir şey bulamazsa kayıtlı parmak izine en çok benzeyen element döner.
  - v2 parmak izini **güncellemez** (`auto_save=False`), yani v2 her çalıştırmada v1'den öğrenileni kullanır.
- **Sıfırlama:** Sidebar → **Reset Scrapling memory**, ya da `python check_all.py` (otomatik sıfırlar), ya da uygulama kapalıyken `cache/scrapling_memory.db` dosyasını silmek.
- **Önceden öğretme (demodan önce):** Uygulamada **Snapshot v1 → Run** (Scrapling sütunu yeterli) ya da:
  ```bash
  python check_all.py --only scrapling --modes v1 v2     # sıfırla, v1'de öğret, v2'de doğrula
  ```
  Sidebar'da "1 saved fingerprint(s)" görünmelidir.
- **Öğretilmeden v2 çalıştırılırsa** Scrapling dürüstçe başarısız olur: *"selector matched nothing and no saved fingerprint — run Snapshot v1 first"*. Bu da sunumda gösterilebilecek bir an.

---

## 8. Kendi klasik kodunuzu nasıl eklersiniz

Kendi `requests`/`BeautifulSoup` scraper'ınızı taşımak için yalnızca **`scrapers/classic.py` içindeki `extract_rows(html)`** fonksiyonunu değiştirin:

1. Eski koddaki **parse** kısmını (soup oluşturma, `select`/`find` çağrıları) `extract_rows` içine yapıştırın.
2. Sonuç olarak şu anahtarlara sahip **dict listesi** döndürün. Tablonun **tüm** satırlarını döndürün; uygulama seçilen ilk N'i (10/25/50) kendisi alır:
   ```python
   {"rank": ..., "title": ..., "worldwide_gross": ..., "year": ...}
   ```
   Değerler string olabilir. `$`, virgül, `†` ve dipnot işaretleri uygulama tarafından temizlenir.
3. Eski kod `requests.get(...)` da yapıyorsa o kısmı silin, sayfayı `fetch_html(url)` zaten indiriyor (nazik User-Agent, robots.txt kontrolü ve hız sınırı dahil).
4. **`try/except` ile hataları yutmayın.** v2'de kodun çökmesi demonun parçası; uygulama hatayı sütunda okunur biçimde gösterir.
5. Test edin:
   ```bash
   python check_all.py --only classic            # ve: --top 50
   ```
   Beklenen: live ✓, v1 ✓ 10/10, v2 ✗.

"Show code" expander'ı `fetch_html` ve `extract_rows`'u otomatik gösterir. Kodu değiştirince ekrandaki kod da değişir.

---

## 9. Replay modu

- Her gerçek çalıştırma `cache/replay/<mod>__<yöntem>__top<N>.json` dosyasına kaydedilir.
  - Başarılı sonuç her zaman kaydedilir.
  - Başarısız sonuç yalnızca o mod/yöntem için henüz başarılı bir kayıt yoksa kaydedilir. Böylece "Classic v2'de bozulur" anı da replay'de gösterilebilir, ama bir ağ kesintisi iyi bir kaydın üzerine yazamaz.
- Sidebar → **Replay mode** açıkken ağa çıkılmaz, son kayıtlar gösterilir.
  - Başlığın yanında sarı **REPLAY** etiketi görünür.
  - Her sütunda "REPLAY · recorded <tarih>" yazar.
- Replay'i doldurmak için tüm modları en az bir kez **gerçek URL'lerle** (Pages ayarlıyken) çalıştırın ya da `python check_all.py --keep-memory` kullanın.

---

## 10. Any URL modu

Film karşılaştırması dört yöntemi **aynı görevde** ölçer, bu yüzden LLM yöntemleri sabit bir film şemasına bağlıdır. LLM'lerin asıl gücü olan esnekliği göstermek için sidebar'da dördüncü bir mod var: **Any URL — LLM only**.

- **URL:** herhangi bir herkese açık sayfa. `https://` yazmazsanız eklenir.
- **Prompt:** ne istediğinizi ve hangi alanları istediğinizi yazın, ör. *"List every book on this page with title, price and star rating"*. Tablonun sütunları prompt'tan oluşur; şema yoktur.
- **Classic ve Scrapling:** "Not applicable" gösterir. Sabit selector'lar sadece film tablosuna uyar; yeni bir site, yeni selector (yeni kod) demektir. Demodaki mesaj da tam olarak bu.
- Bu modun sonuçları **replay'e kaydedilmez** ve doğruluk puanı gösterilmez. Film demosunun yedekleri ve puanları etkilenmez.

Hazır örnekler:

| URL | Prompt |
|---|---|
| `https://en.wikipedia.org/wiki/List_of_tallest_buildings` (varsayılan) | List the 10 tallest buildings with name, city, country and height in metres |
| `https://books.toscrape.com` (scraping pratiği için yapılmış site) | List every book on this page with title, price and star rating |

**Sayfa nasıl çekilir?**
- **ScrapeGraphAI:** önce normal HTTP isteği (robots.txt kontrolü, kendini tanıtan User-Agent, saniyede en fazla bir istek). Sayfa JavaScript olmadan boş geliyorsa ya da sunucu düz isteği reddediyorsa (403/406/429/503) aynı sayfa **gerçek bir tarayıcıda** (Scrapling `StealthyFetcher`) açılır. Önce Scrapling'in kendi Chromium'u denenir (`scrapling install`), yoksa bilgisayarda kurulu **Google Chrome** kullanılır. Bot doğrulamaları bilerek **çözülmez** (`solve_cloudflare=False`).
- **Firecrawl:** sayfayı kendi bulut sunucularında açar (JavaScript dahil). Sadece herkese açık URL'lerde çalışır. robots.txt yine bizim tarafımızda kontrol edilir.

**Hangi sayfalarda çalışmaz?** Hiçbir araç her sayfada çalışmaz. Bu durumlarda uygulama çökmez, sütunda nedenini yazar:

| Durum | Mesaj |
|---|---|
| robots.txt sayfayı yasaklıyor | "robots.txt disallows … → we respect this and do not scrape the page" |
| Giriş gerektiren sayfa (401) | "HTTP 401 → this page requires a login" |
| Sayfa yok (404) | "HTTP 404 → page not found — check the URL" |
| PDF, resim vb. | "Not a web page (content-type: …)" |
| Ağır bot koruması | "HTTP 403 even in a real browser → the site blocks automated access" |
| JavaScript sayfası ama tarayıcı yok | "Install Google Chrome, or run `scrapling install` …" |
| LLM prompt'a uyan veri bulamadı | "found nothing matching the prompt … Name the data more precisely" |

İpucu: Büyük sayfalarda hangi tabloyu ya da bölümü istediğinizi prompt'ta adıyla söyleyin. Çok büyük sayfalarda Firecrawl girdiyi kırpabilir (sütunda "Firecrawl warning" görünür).

---

## 11. Wikipedia kuralları ve lisans

- **User-Agent:** `ScrapingArenaDemo/1.0 (university course demo; python-requests)`. Classic, Scrapling (`stealthy_headers=False, impersonate=None`) ve ScrapeGraphAI'ın indirmesi bu UA ile yapılır. Scrapling'in varsayılan "tarayıcı taklidi" başlıklarını bilerek kapattık.
- **robots.txt** her istekten önce kontrol edilir (`urllib.robotparser`). Aynı host'a istekler arasında en az 1 sn beklenir. "Run all" live modda Wikipedia'ya bizden yalnızca 3 istek gönderir.
- **ScrapeGraphAI:** URL verilirse kendi gizlenmiş (stealth) Playwright tarayıcısını açıyor ve özel UA belirlemeye izin vermiyor. Bu yüzden HTML'i biz nazikçe indiriyoruz ve `source=html` olarak veriyoruz. Çıkarımı yine tamamen ScrapeGraphAI yapıyor.
- **Firecrawl** sayfayı kendi altyapısından, kendi UA'sıyla çeker. `max_age=0` ile önbellek kullanılmaz, her çalıştırma tazedir.
- **Lisans:** Wikipedia metni ve verisi [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Snapshot sayfalarının altında kaynak URL, erişim tarihi, lisans ve "Wikipedia/Wikimedia ile bağlantılı değildir" notu var. Sayfalar resmi siteyle karıştırılmasın diye "static copy / demo copy" olarak etiketlendi.

---

## 12. Bonus: Scrapling MCP sunucusu

Scrapling'in yerleşik bir MCP sunucusu var (`scrapling mcp`, varsayılan stdio). Claude Desktop'a eklemek için:

1. Kurulum (proje venv'inde ya da ayrı bir venv'de):
   ```bash
   pip install "scrapling[ai]"
   scrapling install            # tarayıcılı araçlar için
   ```
2. `scrapling` komutunun tam yolunu bulun:
   - macOS: `which scrapling` → örn. `/Users/<siz>/…/scraping-arena/.venv/bin/scrapling`
   - Windows: `where scrapling` → örn. `C:\…\scraping-arena\.venv\Scripts\scrapling.exe`
3. Claude Desktop → **Settings → Developer → Edit Config**. Açılan dosya:
   - macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
   - Windows: `%APPDATA%\Claude\claude_desktop_config.json`

   İçine şunu ekleyin:
   ```json
   {
     "mcpServers": {
       "scrapling": {
         "command": "/TAM/YOL/.venv/bin/scrapling",
         "args": ["mcp"]
       }
     }
   }
   ```
4. Claude Desktop'ı yeniden başlatın. Araçlar menüsünde Scrapling araçları görünür.

*(Bu adım bu makinede çalıştırılmadı.)*

---

## 13. Sorun giderme

| Belirti | Çözüm |
|---|---|
| Firecrawl: "Public URL required" | `SNAPSHOT_BASE_URL` ayarlı değil ya da localhost. Bölüm 5'i uygulayın, uygulamayı yeniden başlatın. |
| Scrapling v2: "no saved fingerprint" | Önce v1'i çalıştırın (aynı alan adında). Yerel ↔ Pages hafızaları ayrıdır. |
| Scrapling v2 yanlış satırlar | Hafızayı sıfırlayın, v1'de yeniden öğretin. `docs/` değiştiyse `tools/build_snapshots.py` + push. |
| "Port 8765 is busy" | `.env` içine `LOCAL_SNAPSHOT_PORT=8777` yazın ya da porttaki süreci kapatın. |
| ScrapeGraphAI çok yavaş / pahalı (live) | Live sayfa yaklaşık 2 MB, LLM'e parça parça gider. Snapshot modları çok daha hızlıdır. `gpt-4o-mini` ile maliyet sütunda görünür. |
| `pip install` hata veriyor (Windows) | Python 3.12 kullanın. `lxml` için en güncel pip: `python -m pip install -U pip`. |
| Uygulama açılmıyor / beyaz ekran | Terminalde hata var mı bakın. `streamlit run app.py --server.port 8502` ile başka port deneyin. |
| Sahnede internet yok | Sidebar → **Replay mode**. Önceden `check_all.py` ile cache'i doldurun. |
| Any URL: "needs a real browser" | Sayfa JavaScript ile yükleniyor. Google Chrome kurun ya da bir kez `scrapling install` çalıştırın. |
| Any URL: tablo boş / yanlış alanlar | Prompt'ta istediğiniz bölümü ve alanları açıkça yazın (ör. "the main table of …, with name and price"). |
| Anahtar ✗ görünüyor ama `.env`'e yazdım | Dosyayı kaydettiğinizden emin olun, uygulamayı yeniden başlatın. Satır `OPENAI_API_KEY=sk-...` biçiminde olmalı (tırnaksız, boşluksuz). |

---

## 14. Proje yapısı

```
scraping-arena/
├── app.py                         Streamlit arayüzü (tek sayfa)
├── check_all.py                   Yöntem × mod doğrulama tablosu (+ replay cache doldurur)
├── scrapers/
│   ├── common.py                  ScrapeResult, nazik HTTP, robots, normalize, ground truth, replay
│   ├── classic.py                 requests + BeautifulSoup   ← kendi kodunuz buraya
│   ├── scrapling_scraper.py       Scrapling Fetcher + adaptive
│   ├── scrapegraph_scraper.py     ScrapeGraphAI SmartScraperGraph
│   └── firecrawl_scraper.py       firecrawl-py v4 JSON extraction
├── docs/                          GitHub Pages (v1/, v2/, index.html, .nojekyll)
├── data/
│   ├── snapshot_source.json       Donmuş gerçek veri (2026-12-01)
│   └── ground_truth.json          İlk 10 (build_snapshots.py üretir)
├── tools/build_snapshots.py       docs/ + ground_truth.json üretici
├── cache/                         Replay JSON'ları + Scrapling hafızası (.gitignore)
├── .streamlit/config.toml         Tema / büyük font
├── requirements.txt
├── .env.example                   (.env .gitignore'da)
├── README.md
└── DEMO_SCRIPT.md                 Sahne akışı (~10 dk)
```

Ortak arayüz (her scraper):

```python
def scrape(url: str, mode: str, prompt: str | None = None) -> ScrapeResult
# ScrapeResult: rows, duration_s, ok, error, cost_note, raw_preview  (+ skipped, info)
```
