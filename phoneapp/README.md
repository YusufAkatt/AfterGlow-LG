# AfterGlow Kumanda

Android 7 ve üzeri. AfterGlow-Kumanda.apk dosyasını telefona aktarıp kur. Telefon ve hub aynı yerel ağda olmalı. Başlangıç adresi 192.168.1.127, port 8787. Bağlantı menüsünden adresi değiştirebilirsin. Ağda ara yalnızca Wi-Fi bağlantısında yerel /24 aralığını kontrol eder. Bulunan adresi doğrula. Hub için güvenilir ev ağı kullan, 8787 portunu internete açma.

YouTube’da Paylaş → AfterGlow Kumanda ile bağlantı gönderilir. Kumandayı ayrı açarsan arama, geçmiş ve oynatma düğmeleri gelir. APK tek başına video sunucusu çalıştırmaz.

## Yeniden derleme

JDK 17, SDK 34, Gradle 8.9. Bu Windows hesabında PowerShell ile phoneapp klasöründen çalıştır.

~~~powershell
$env:ANDROID_HOME="$HOME/Android/Sdk"
$env:AG_SIGN=[Net.NetworkCredential]::new("",(Import-Clixml "$HOME/.android/afterglow-lg.xml")).Password
try { & "$HOME/tools/gradle-8.9/bin/gradle.bat" assembleRelease } finally { Remove-Item Env:AG_SIGN }
~~~

İmza anahtarı kullanıcı profilinde .android/afterglow-lg.jks dosyasında. Parola Windows kullanıcı hesabıyla korunur. Güncellemeler için anahtar ve parola gerekir. İkisini de güvenli biçimde yedekle.

## 1.1 • YouTube ana sayfası

Uygulama açıldığında desteklenen tarayıcıda YouTube ana sayfası açılır. Oturum aç seçeneğiyle kendi hesabını seç. Bir video açıp üstteki TV simgesine ya da menüde AfterGlow ile TV’de aç seçeneğine dokun. Bu işlem yalnızca video kimliğinden oluşturulan bağlantıyı hub’a gönderir. Tarayıcıyı kapatınca kumandaya dönersin. Sekme desteği yoksa YouTube’da Paylaş → AfterGlow Kumanda yolunu kullan.

Oturum tarayıcıda kalır. Hub hesap gerektiren videolara erişmez. Tarayıcıdaki YouTube önerileri kumandanın arama önbelleğinden bağımsızdır. Derleme çıktısı Windows geçici dizininde afterglow-remote-build-v2/outputs/apk/release altındadır.
