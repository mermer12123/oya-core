# OYA DUB Chrome Extension 0.4.0
Chrome Manifest V3 eklentisi, kullanıcı düğmesine bastığında aktif sekmenin sesini Chrome tabCapture ile alır ve localhost üzerindeki OYA DUB motoruna PCM gönderir. Sekme sesi doğrudan çıkışa bağlanmaz; Türkçe üretilen konuşmalar sırayla çalınır.

## Kurulum
1. `oya-dub-engine/setup.bat` dosyasını bir kez çalıştır. Whisper/Argos temel bileşenleri kurulur; konuşmacı eşleştirme için isteğe bağlı Resemblyzer paketi de denenir.
2. `oya-dub-engine/run.bat` ile motoru aç.
3. Chrome'da `chrome://extensions` → Geliştirici modu → Paketlenmemiş öğe yükle.
4. `chrome-extension` klasörünü seç.
5. İşlemeye yetkili olduğun, DRM koruması olmayan bir videoyu aç. Eklenti simgesine basıp Türkçe dublajı başlat.

## Otomatik konuşmacı profilleri
- Konuşmacı tanıma Resemblyzer ses gömmeleriyle CPU üzerinde isteğe bağlı çalışır.
- Tanınan konuşmacılara oturum boyunca sabit profil atanır; her yeni konuşmacı farklı bir profil alır.
- Resemblyzer yüklenemezse motor çalışır ancak gerçek konuşmacı ayrımı garanti edilmez; bu durumda aynı/son profil kullanılabilir.
- Çok kısa replikler, arka plan müziği, üst üste konuşma ve benzer sesler eşleştirme hatasına neden olabilir.
- 100 profil, iki temel Edge Türkçe neural sesinin hız/perde varyasyonlarıdır; 100 ayrı ses modeli değildir.
- Edge TTS ses üretimi için internet gerekir. Whisper ve Argos çevirisi kurulumdan sonra yerel çalışır.
- İlk prototip hassas dudak senkronu ve tam zamanlı film dublajı garantisi vermez. DRM/erişim koruması atlatılmaz.
