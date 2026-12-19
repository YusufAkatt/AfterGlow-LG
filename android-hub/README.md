# AfterGlow LG • Android sunucu denemesi

Kumanda APK’sı ve sunucu ayrı çalışır. Android sunucu için telefonun internete ve TV ile aynı yerel ağa bağlı olması gerekir. Yalnız güvendiğin ev ağında çalıştır. Hub’da erişim anahtarı yok.

1. AfterGlow-Android.sh ile AfterGlow-Kumanda.apk dosyalarını telefonun Download klasörüne kopyala. [Termux](https://f-droid.org/packages/com.termux/) ve kumandayı kur.
2. Termux’ta termux-setup-storage çalıştır. İzin verdikten sonra aşağıdaki komutu gir.

~~~sh
bash ~/storage/downloads/AfterGlow-Android.sh
~~~

Kurulum Python, FFmpeg, Node.js, yt-dlp ve yt-dlp-ejs paketlerini indirir. Betik hub ve iki web sayfasını kendi içinde taşır. Sonraki açılışlarda yalnızca şu komutu kullan.

~~~sh
~/bin/afterglow
~~~

3. Termux’un gösterdiği telefon IP adresini not al. IP görünmezse Wi-Fi ayarlarından bak. Kumandada Bağlantı bölümüne bu IP’yi gir. LG yükleyicisinin PC’ye bağlanmaması için PC hub’ı boşta ve kapalıyken dene. Mavi tuş ağda arar. Elle girişte kırmızı tuş nokta, OK onay.
4. Aynı videoda önce başlangıç süresini, sonra +10 saniye ve +5 dakika geçişlerini karşılaştır. Kumandada çözünürlük ve hazır süre görünür. Ekran kilitliyken de birkaç dakika dene. Sorun olursa Termux’ta Ctrl+C ile durdur ve ~/bin/afterglow 720 ile yeniden başlat. Telefonu serin tut. Pil ve depolama kullanımını kontrol et.
5. Deneme bitince Ctrl+C ile kapat. Sonra kumandada PC adresine (192.168.1.127) dönebilirsin.

Fiziksel Android ve NetCast testi bekleniyor. Bu sürüm, Termux’u açık tutmayı gerektirir. Android arka plan sınırları oynatmayı kesebilir. APK tek başına sunucu çalıştırmaz.
