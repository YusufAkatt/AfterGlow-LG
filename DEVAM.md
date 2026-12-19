# AfterGlow LG (NetCast) · devir notu

## 2026-12-19 09:55 · Gerçek LG 42LA640S + Android 13 canlı test geçti
- Fiziksel Android telefon (`M2101K7BG`, Android 13) ADB ile bağlandı, `AfterGlow-Kumanda.apk` v1.1 kuruldu.
- Telefondan gönderimde YouTube'un oturumsuz `yt-dlp` bot doğrulaması (`Sign in to confirm you're not a bot`) yakalandı. `hub/hub.py` içine `cookies.txt` + tarayıcı çerezi desteği eklendi; kullanıcının dışa aktardığı `hub/cookies.txt` (git dışı) ile doğrulandı.
- Gerçek LG 42LA640S testinde iki kritik NetCast 2013 WebKit 534 davranışı bulundu ve çözüldü:
  1. `v.currentTime = t` ataması büyüyen HLS akışını `0.0` konumunda donduruyordu → Astra ile tampon içi sarmalar sunucuda dilimlenmiş `.m3u8` listesine geçirildi (`v.currentTime =` tamamen kaldırıldı).
  2. `#EXT-X-MEDIA-SEQUENCE > 0` veya ilk istekte çok parça içeren `#EXT-X-ENDLIST`siz listeleri NetCast canlı yayın sanıp sona zıplıyordu → `sliced_playlist` içine `#EXT-X-MEDIA-SEQUENCE:0` ve aşamalı parça açma (ilk 2 sn en çok 2 parça, sonra `+30 sn` önden) eklendi.
- **Gerçek LG 42LA640S ölçümleri (1080p, `39YESbZhQZE`):**
  - 1080p açılış: ilk parça `5.38 sn`
  - `+10 sn` (tampon içi dilimlenmiş HLS, ffmpeg yeniden başlamadan): **`2.13 sn`** (`27.5` → `36.7`)
  - `+5 dk` (`stage_seek`): **`8.25 sn`** (`336.7` → `349.3`)
  - Geri dönüş (park edilmiş oturum): **`3.20 sn`** (`36.7` → `42.4`)
- Güncel `android-hub/AfterGlow-Android.sh` hem PC `Downloads` hem telefon `/sdcard/Download/` klasörüne kopyalandı.
- **Kumanda v1.2 (`versionCode 3`) derlendi ve imzalandı (`394031` bayt):**
  - Custom Tabs üst çubuk sabitlendi (`setUrlBarHidingEnabled(false)`) ve alta sabit "TV'de Aç (AfterGlow)" çubuğu (`cast_bar.xml`, `setSecondaryToolbarViews`) eklendi.
  - `SendVideo` → `Main` geçişine `FLAG_ACTIVITY_CLEAR_TOP | FLAG_ACTIVITY_SINGLE_TOP` + `onNewIntent` eklendi; TV'ye gönderince YouTube sekmesi kapanıyor, video telefonda duruyor ve doğrudan Kumanda ekranına dönülüyor.
  - Otomatik güncelleme eklendi: önce PC Hub (`/api/apk` + `/apk/AfterGlow-Kumanda.apk`), yoksa GitHub Releases (`YusufAkatt/AfterGlow-LG`) kontrolü, `FileProvider` ile uygulama içi kurulum.
  - Hub'a `/api/apk` ve `/apk/AfterGlow-Kumanda.apk` eklendi (TV'de aktif oynatma sürdüğü için `8787` hub henüz yeniden başlatılmadı; boşta yenilenince aktif olur).
- **Kalanlar:** TV boştayken `8787` hub'ı yenileyip telefondan `http://192.168.1.127:8787/apk/AfterGlow-Kumanda.apk` (veya USB) ile v1.2'yi kurma; istenirse GitHub deposu oluşturma ve Termux testi.

## 19 Aralık · TV oynatma konumu
hub/web/tv.html aynı akışı hata sonrası yeniden yüklerken göreli konumu saklıyor. Yeni oturum başlayana kadar eski videonun süresini bildirmiyor. Node simülasyonu ve yerel android-hub/AfterGlow-Android.sh içerik kontrolü geçti. Downloads kopyası güncellenmedi. 8787 yeniden başlatılmadı. LG’de sayfayı yeniden açıp +5 dk, geri dönüş ve hata sonrası konum testini yap. Fiziksel test bekliyor.

## 2026-12-19 09:06 · Neon için güncel durum
Neon devri · “Afterglow’a devam et” / “afterglow a devam et” = AfterGlow LG NetCast 42LA640S. Yusuf’un Android telefonu yanında. İlk adım fiziksel cihazı adb devices -l ile yeniden kontrol etmek. Son kontrolde cihaz görünmedi, TV çevrimdışıydı. 19 Aralık 08:39 Windows otomatik başlangıcı ve 192.168.1.127:8787 üzerinde güncel hub (longPoll=true) doğrulandı.

Yalnız lg-netcast içinde çalış. USB yükleyici TV’de kalabilir. Telefon görünürse APK kurulumu için önce Yusuf’un onayını al. Downloads/AfterGlow-Kumanda.apk v1.1 emülatörde hesapsız video oynattı. Gerçek telefonda YouTube tarayıcı sekmesinde Google girişini Yusuf yapacak. TV simgesiyle gönderimi, 1080p, +10 sn, +5 dk ve geri dönüşü ölç. Hız ve kesintisiz oynatma öncelikli. Aktif yayını kesme. Ardından android-hub/README.md ile Downloads/AfterGlow-Android.sh Termux paketini PC hub kapalıyken dene. Fiziksel telefon ve LG testleri henüz yapılmadı.

Önceki kayıtlar aşağıda. Güncel durum yukarıdaki gibidir.

İlk devir: 18 Aralık 2026. Bu dosyayı güncel tut. Kullanıcı "afterglow'a devam et" derse önce bunu oku.

## Kurallar
- Kullanıcıyla Türkçe, kısa ve sade konuş.
- `web/tv.html` yalnız ES5 olmalı: let/const, ok fonksiyonu, Promise ve fetch kullanma. TV tarayıcısı WebKit ~534.
- TvCast'e ve ana Afterglow Android TV uygulamasına (`app/`, Vestel) dokunma. Bu iş yalnız `lg-netcast/` içinde.
- TV'de video oynarken ana hub'ı yeniden başlatma, oynatma kesilir. Önce `/api/state` içindeki `tv.screen` değerine bak. Denemeleri ayrı bir hub kopyasında yap: AG_PORT=8788, TMP ayrı klasör, dosyalar kopyalanmış.

## Amaç
Eski LG 42LA640S (NetCast, 2013) TV'de YouTube ve benzeri videoları oynatmak. Ağır iş PC'de yapılır, TV yalnız HLS oynatır.

## Mimari
- PC hub: `lg-netcast/hub/hub.py`, port 8787. PC'nin ağ adresi 192.168.1.127 (Wi-Fi ağı Özel profilde, python.exe'ye güvenlik duvarı izni var).
- Gerekenler: Python 3.13, ffmpeg 9.1 (winget Gyan.FFmpeg), `yt-dlp[default]` (pip), Node.js. yt-dlp, YouTube'un JS doğrulaması için `js_runtimes: deno, node` kullanıyor.
- Akış: yt-dlp linki çözer → ffmpeg 720p H.264 + AAC HLS üretir (video yeniden kodlanmaz) → `%TEMP%\afterglow-hub\<sid>\` → TV `/hls/<sid>/index.m3u8` adresini oynatır.
- Türkçe altyazı: hub VTT'yi indirip `/api/subs` ile verir, TV kendi çizer. İndirme arka planda yapılır; YouTube 429 verirse yeniden dener.
- Sayfalar:
  - `/tv` → `web/tv.html` (TV arayüzü, her saniye `/api/poll` ister).
  - `/` → `web/phone.html` (telefon kumandası: arama, geçmiş, sarma, altyazı). Android ve iPhone yardım bölümlerini cihaza göre açar.
- API:
  - `POST /api/play {url}` ile video açılır. iPhone Kestirmeler bunu kullanır.
  - `GET /open?url=<link>` Android HTTP Shortcuts içindir. Kısayolun adresi `http://192.168.1.127:8787/open?url={link}`, değişkeni Pano İçeriği ya da Paylaş. Kullanıcı bunu kurdu, çalışıyor.
  - Diğerleri: `/api/cmd` (seek, seekto, pause, resume, toggle, stop, subs, home), `/api/state`, `/api/search?q=`, `/api/history`.
- Kalıcı veri: `hub/data.json` (geçmiş, kaldığı yer).
- Başlatma: `hub/baslat.bat`. İlk kurulum `hub/kurulum.bat`. Kayıt dosyası: `%TEMP%\afterglow-hub.log` (Claude gizli pencerede başlattıysa).

## LG paketleme (koordinatörün notu, Claude doğrulamadı)
- developer.lge.com → App Test, Yusuf'un LG hesabıyla.
- `index.html` ve simgeyi zip yükle, DRM'li paketi indir (`Downloads\<tarih>_<no>.zip`). Numaralı klasörü USB'de `E:\lgapps\installed\<no>\` altına kopyala.
- Uygulamalar: 1359916 test, 1359940 yükleyici (18 Aralık'ta USB'ye kopyalandı ve doğrulandı). USB TV'de takılı kalmalı.
- Paketler ~3 ay geçerli, ~2027-03-18'den önce yeniden kaydet.
- Yükleyici hub'ı bulup `http://IP:8787/tv` açıyor. Arayüz değişiklikleri için yeniden paketleme gerekmez.

## Yapılanlar (18 Aralık)
- Hub kuruldu ve test edildi.
- Codex ve Antigravity incelemelerinden gelen düzeltmeler:
  - Kilitlenme (yarış durumu) düzeltildi, komut kuyruğu artık bütün okunuyor.
  - Parçalı (DASH) ve DRM'li biçimler eleniyor.
  - Eski oturum klasörleri siliniyor, `/web` ve `/hls` için izin listesi var.
  - İstek boyutu sınırlı, HEAD istekleri durumu değiştirmiyor.
  - tv.html: `screen` değişkeni `view` oldu, elle XHR zaman aşımı ve önbellek kırıcı eklendi, poll döngüsü korumalı, play/currentTime çağrıları güvenli.
- 403 hatası düzeldi. YouTube `available_at` süresi kadar bekleyip ffmpeg'i öyle başlatıyor. Yine 403 gelirse link bir kez tazeleniyor.
- `/open` eklendi (url= unutulsa da sorgunun tamamından link buluyor. Bu son değişiklik ana hub yeniden başlatılınca devreye girer).

## Yapılacaklar (sırayla)
- [ ] (a) Gecikme. Ölçüm şöyle: link çözme ~4 sn. Şu an seçilen biçim (https 136+140) için YouTube 3–14 sn bekletiyor. YouTube'un HLS biçimleri (m3u8_native, ör. video 232/311 avc1 720p + ses 233/234) için bekleme yok, ilk 2 parça 2–3,5 sn'de hazır. Yapılacaklar:
  - `pick()` içinde önce m3u8 avc1 ≤720 video + m3u8 ses seç (copy). Ses kodek bilgisi None gelebilir, `vcodec == 'none'` ile seç. Olmazsa mevcut https yoluna dön.
  - tv.html'de oynatmayı 1 parça hazır olunca başlat (ES5).
  - `/api/state`'e aşama bilgisi ekle (çözülüyor / bekleniyor N sn / hazırlanıyor), TV'de göster.
  - 45 sn içinde hazır olmazsa bir kez başka biçimle dene, sonra açık bir hata göster.
  - Önce test hub'ında (8788) 3–5 videoyla ölç, sonra TV boşta iken ana hub'ı yeniden başlat.
- [ ] (b) Android uygulaması "AfterGlow Kumanda":
  - Paket `com.yusuf.afterglow.remote`, klasör `lg-netcast/phoneapp`. JDK 17, Gradle 8.9 (`%USERPROFILE%\tools\gradle-8.9\bin\gradle.bat`), SDK 34.
  - Paylaş menüsünde text/plain alır, `GET http://HUB/open?url=...` gönderir, "TV'de açılıyor" bildirimi gösterip kapanır.
  - Ana ekran `http://HUB:8787/` WebView'i.
  - Ayarlarda hub adresi seçilir (varsayılan 192.168.1.127), /24 ağında `/api/ping` taramasıyla otomatik bulunur.
  - Yerel ağda düz HTTP'ye izin verilir (cleartext network security config). Arayüz Türkçe, simge koyu zemin üstünde turuncu güneş.
  - Kendi keystore'uyla imzala (git'e koyma). APK: `lg-netcast/phoneapp/AfterGlow-Kumanda.apk`, bir kopyası `Downloads`'a.
  - Telefon adb ile bağlıysa sormadan kurma.
- [ ] Sonra (istenirse): hub'a erişim anahtarı (token) eklenmesi; otomatik çevrilmiş altyazıda 429 sorunu.

## Bilinen sorunlar
- YouTube'un otomatik çevrilmiş Türkçe altyazısı sık sık 429 veriyor.
- Hub'da kimlik doğrulama yok: aynı Wi-Fi'deki herkes kumandayı kullanabilir.
- `lg-netcast/` git'te takip edilmiyor, commit yapılmadı.

## 18 Aralık 22:59 · LG gecikme güncellemesi
(a) Kod hub/hub.py ve hub/web/tv.html içinde. HLS önceliği zaten vardı. İlk parçada başlama, phase, 45 sn içinde ilk parça çıkmazsa tek tekrar (HLS → doğrudan, doğrudan ise bağlantıyı yenile), ilk komut düzeltmesi eklendi. 8788 ayrı kopyada jNQXAC9IVRw 4,67 sn, aqz-KE-bpKQ 5,75 sn, M7lc1UVf-VE 6,81 sn (istekten ilk parçaya). Zaman aşımı ve stop simülasyonu geçti. 429 sürüyor.
8787 yeniden başlatılmadı (player, done=false, parça sayısı artıyor). Boştayken yeniden başlatıp /tv sayfasını yenile ve gerçek LG açılışını doğrula. Ardından (b).

## 18 Aralık · 1080p ve Android kumanda
- (a) hub/hub.py ve hub/web/tv.html güncellendi. AG_MAXH varsayılan 1080, 720 üstünde en fazla 30 fps bilgisine sahip akışlar tercih edilir. HLS parça süreleri ölçülür ve önbelleğe alınır. Hazır aralık dışına sarmada yeni oturum arka planda hazırlanır. TV hata veya oynarken 4 saniyelik bekleme bildirirse 1080p → 720p denenir. Eski hub çalışırken yeni TV sayfasını açmak yerine önce hub’ı boşta yeniden başlat.
- 8788 yerel testinde L_LUpnjgPso FFprobe H.264 1080 + AAC, 300. saniyeye atlama 4,93–5,73 sn, 720p komutu denendi. LG paneli Full HD https://www.lg.com/tr/tv-soundbar/smart-tv/42la640s/ . NetCast gerçek cihaz testi gerekli. 8787 bağlantıları sürdüğü için yeniden başlatılmadı.
- (b) phoneapp/AfterGlow-Kumanda.apk imzalı, Downloads kopyası var. Yeniden derleme phoneapp/README.md. Fiziksel telefon testi yapılmadı.
- Yusuf’un önceliği akıcı sarma ve oynatma. PC kapalı kullanım için sürekli çalışan Linux mini PC veya Raspberry Pi üzerinde hub denenebilir. Alternatif HDMI Google TV ile doğrudan YouTube. Android APK yalnızca kumanda.

## 18 Aralık · Windows ve Android hub
Windows HKCU Run içindeki AfterGlow LG, kullanıcı girişinde pythonw.exe ile hub/autostart.pyw çalıştırır. 8787 doluysa ikinci kopya açmaz. Port 8788 testinde temiz açılış doğrulandı. Kayıt %TEMP%/afterglow-startup.log. Eski hub oturumuna dokunulmadı.
Android Termux için android-hub/README.md ve AfterGlow-Android.sh hazır. package.py paketi yeniler. Mobil profil PC’de 1080p, 300 sn sarma, 720p testi geçti. Telefon yoktu. Sabah fiziksel Android ile LG testini yap. TV kumandası artık bekleyen HTTP isteği üzerinden komut alıyor, telefon ekranı arka planda sorguları azaltıyor. PC Ethernet 100 Mbps. GTX 1050 Ti ve FFmpeg NVENC API 13.0/13.1 uyuşmazlığı nedeniyle GPU kodlama etkinleştirilmedi.

## 18 Aralık · Kumanda 1.1
Yusuf YouTube hesabının gerçek ana sayfasını istiyor. APK 1.1 tarayıcı özel sekmesinde m.youtube.com açar. Oturum tarayıcıda, TV simgesi ve menü komutu açık video kimliğinden standart bağlantı üretir. Paylaş yedeği mevcut. Fiziksel cihazda giriş, TV simgesi, geri dönüş ve kumanda testi gerekiyor.
Hub arama önbelleği 5 dk, ilk iki bağlantı (mobilde bir) arka planda çözülür. Önceki akışı PC 90 sn, mobil 30 sn saklar. 8788 testinde 300 sn atlama 5,33 sn, önceki bölüme komut dönüşü 2,83 ms. APK ve Termux paketi Downloads kopyaları doğrulandı. Ana hub son durum player, aktif ağ bağlantıları nedeniyle çalışırken yeniden başlatılmadı.
