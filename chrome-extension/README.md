# OYA DUB Chrome Extension 0.2.0
Chrome Manifest V3 eklentisi; kullanıcı düğmesine bastığında aktif sekmenin sesini Chrome tabCapture API ile alır ve localhost üzerindeki OYA DUB motoruna PCM ses gönderir. Orijinal ses AudioContext çıkışına bağlanmaz; Türkçe ses motor yanıtı olarak çalınır.

## Kurulum
1. `oya-dub-engine/setup.bat` dosyasını bir kez çalıştır.
2. `oya-dub-engine/run.bat` ile motoru aç.
3. Chrome'da `chrome://extensions` → Geliştirici modu → Paketlenmemiş öğe yükle.
4. `chrome-extension` klasörünü seç.
5. İşlemeye yetkili olduğun, DRM koruması olmayan bir videoyu aç. Eklenti simgesine basıp Türkçe dublajı başlat.

## Bilinen sınırlar
Bu ilk uçtan uca prototipte İngilizce konuşma tanıma/çeviri ve genel bir Türkçe neural ses vardır. Karakter bazlı konuşmacı ayrımı, karaktere özgü tutarlı ses profilleri, hassas dudak senkronu ve düşük gecikme henüz tamamlanmadı. Edge TTS ses üretimi için internet gerekir. Koruma/DRM atlatılmaz.