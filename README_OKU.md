# OYA Core 2.0 → Windows kurulum paketi (OYA_Setup.exe)

Bu paket, attığın iki eski sürümü (1.1 ve 2.0) inceleyip tek, düzeltilmiş bir
sürüm haline getirip; onu gerçek bir Windows kurulum dosyasına
(`OYA_Setup.exe`) dönüştürecek **eksiksiz derleme altyapısını** içerir.

## Önce dürüstçe bir sınır: neyi yapıp neyi yapamadım

Ben Linux tabanlı bir bulut ortamında çalışıyorum; elimde Windows makinesi
yok. PyInstaller **çapraz derleme desteklemez** — Windows .exe'si ancak
Windows üzerinde derlenebilir, aynı şekilde Inno Setup da yalnızca Windows'ta
çalışır. Bu yüzden:

- **Yaptığım:** Kodu düzelttim, birleştirdim, Python söz dizimi ve statik
  analiz (`py_compile`, `pyflakes`) ile doğruladım; PyInstaller `.spec`
  dosyasını, Inno Setup `.iss` betiğini ve her şeyi tek seferde çalıştıran
  `BUILD.bat`'ı yazdım ve mantığını satır satır kontrol ettim.
- **Yapamadığım:** `OYA_Setup.exe`'yi fiilen üretmek, gerçek i5-8300H /
  GTX 1050 donanımında kurup çalıştırmak, llama-cpp-python'un o makinede
  gerçekten derlenip çalıştığını görmek. Bunlar yalnızca bir Windows
  makinesinde yapılabilir. "Başarısız testleri gizleme" talimatına uyarak
  bunu net söylüyorum — bir Linux ortamında Windows .exe testini simüle
  edip "çalıştı" demek yanıltıcı olurdu.

**Senin yapman gereken tek şey:** Bu klasörü bir Windows bilgisayara
kopyalayıp `BUILD.bat` dosyasına **çift tıklamak**. Script Python ve Inno
Setup'ı (kuruluysa) kullanıp `installer\output\OYA_Setup.exe`'yi üretir ve
dosyanın gerçekten oluştuğunu boyutunu yazdırarak doğrular. Üretilen
`OYA_Setup.exe` son kullanıcıya gönderilecek dosyadır; onu çalıştıran kişi
hiçbir CMD/PowerShell penceresi görmez, sadece kurulum sihirbazını görür.

Gereksinimler (yalnızca BUILD.bat'ı çalıştıran kişi için, son kullanıcı için
değil):
- Python 3.11 veya 3.12 ("Add to PATH" seçili) — https://python.org
- Inno Setup 6 — https://jrsoftware.org/isdl.php (ücretsiz)
- Derleme sırasında internet (paketler ve varsa CUDA uyumlu wheel için)

## İstenen 12 maddenin durumu

1. **Tek `OYA_Setup.exe`** → `BUILD.bat` ile üretilir (Inno Setup çıktısı).
2. **Sihirbaz otomatik indirip kursun** → Inno Setup GUI sihirbazı uygulamayı
   kopyalar; model dosyalarını ise uygulama kendi içinden (Model Merkezi)
   indirir — kurulum dosyasına 6 GB model gömmek yerine, ilk açılışta
   istenince indirilir (`KURULUM.bat`/`BASLAT.bat` artık gerekmiyor, sadece
   geliştirici testleri için `DEV_CALISTIR.bat` bırakıldı).
3. **Son kullanıcı CMD/PowerShell/Python/Ollama açmaz** → PyInstaller
   `console=False` ile derlenir; `OYA_Core.py` içinde yakalanmayan hatalar
   bile konsola değil `QMessageBox`'a düşer.
4. **Masaüstü kısayolu** → `oya_setup.iss` içindeki `[Tasks]`/`[Icons]`
   bölümünde, kurulum sırasında işaretli gelen bir seçenek olarak var.
5. **Açılışta doğrudan sohbet arayüzü** → `main()` doğrudan `OYAWindow`'u
   açar.
6. **Yerel AI motoru otomatik kurulsun** → `llama-cpp-python`, `BUILD.bat`
   içinde `requirements.txt` ile derleme sırasında kurulur ve nihai `.exe`
   içine gömülür; son kullanıcı ayrıca bir şey kurmaz.
7. **Qwen 3.5 4B (genel) / Roblox-Coder V2 (kodlama)** → `MODEL_CATALOG`
   aynen korundu; Model Merkezi'nden ayrı ayrı indirilip otomatik olarak
   doğru göreve atanıyor.
8. **Modeller aynı anda bellekte tutulmasın** → `InferenceWorker` her
   istekte tek bir `Llama` nesnesi yükleyip işi bitince siliyor (`del llm`);
   iki model asla aynı anda yüklenmiyor.
9. **GPU başarısızsa otomatik CPU'ya geç** → `InferenceWorker._load_llama`
   önce `config["gpu_layers"]` ile dener, yükleme hata verirse yakalayıp
   `n_gpu_layers=0` ile tekrar dener ve kullanıcıya "CPU moduna geçildi"
   diye bildiriyor. **Not:** PyPI'daki varsayılan `llama-cpp-python` tekerleği
   CPU-only derlenir; GTX 1050 (4 GB, eski mimari) için gerçek GPU
   hızlanması istiyorsan CUDA'lı bir wheel kurulumu/derlemesi gerekir — bu,
   hedef donanımda ayrıca test edilmeli, ben burada bunu doğrulayamam.
   Varsayılan (`gpu_layers: 0`) güvenli CPU modudur ve her bilgisayarda
   çalışır.
10. **İnternetsiz çevrimdışı çalışma** → Modeller diskteyse sohbet asla ağa
    çıkmaz; indirme adımı `is_online()` ile önceden kontrol edilip net bir
    "internet yok" mesajı veriyor, sessizce takılmıyor.
11. **Siyah-altın tasarım korundu.** **OYA robot maskotu** için: elimde
    orijinal maskot görseli / marka varlığı yoktu (yüklenen dosyalarda yoktu)
    ve ben bir marka karakterini "tahmin ederek" çizmek yerine, yer tutucu
    basit bir ikon ürettim (`app/assets/oya_icon.ico` — siyah zemin, altın
    çerçeve, basit robot-yüzü glifi). Gerçek maskot görselinizi
    `app/assets/oya_icon.ico` (ve istersen pencere içi bir logo için ayrı bir
    PNG) olarak değiştirip `BUILD.bat`'ı tekrar çalıştırman yeterli.
12. **Sohbet geçmişi / hafıza korunuyor** → `oya_memory.db` ve `config.json`
    artık kurulum klasörü yerine `%LOCALAPPDATA%\OYA Core\data` altında;
    böylece Program Files'a yazma izni olmayan bir kullanıcıda da çalışır ve
    uygulamayı kaldırsan bile (varsayılan ayarla) veriler silinmez.

## Düzeltilen gerçek hata

Önceki 2.0 sürümünde `ModelDownloadWorker` indirme URL'ini oluştururken
`urllib.parse.quote(...)` çağırıyordu ama dosyanın başında yalnızca
`urllib.request` ve `urllib.error` import edilmişti — `urllib.parse` modülü
hiç import edilmemişti. Bu, her model indirme denemesinde
`AttributeError: module 'urllib' has no attribute 'parse'` ile çökerdi. Şimdi
düzeltildi.

## Klasör yapısı

```
oya/
├── BUILD.bat                 ← (geliştirici) tek tık: OYA_Setup.exe üretir
├── DEV_CALISTIR.bat           ← (geliştirici) kurulum yapmadan hızlı test
├── app/
│   ├── OYA_Core.py            ← düzeltilmiş, birleştirilmiş uygulama
│   ├── requirements.txt
│   └── assets/oya_icon.ico    ← yer tutucu ikon (gerçek maskotla değiştir)
└── installer/
    ├── oya.spec                ← PyInstaller paketleme tarifi
    └── oya_setup.iss           ← Inno Setup kurulum sihirbazı tarifi
```

## Sırada ne var

`BUILD.bat`'ı bir Windows makinede çalıştırıp çıkan `installer\output\OYA_Setup.exe`'yi
hedef bilgisayara (i5-8300H, 12 GB RAM, GTX 1050) kurup gerçek testi
yapman gerekiyor — ilk açılış, model indirme, bir soru sorup CPU modunda
yanıt alma. Orada çıkan herhangi bir hatayı (ekran görüntüsü/metin) bana
iletirsen, üzerinde devam ederim.
