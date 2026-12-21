# OYA AL 1.0 - Ollama temel tanımı

Bu klasör, bilgisayarda zaten yüklü olan `qwen3.5:4b` modelinden
`oya-al:1.0` adlı bir Ollama modeli oluşturmak için gereken dosyaları içerir.

## Önemli

- Qwen 3.5 4B'nin temel ağırlıkları değiştirilmez.
- Yeniden eğitim yapılmaz.
- Bu işlem yeni bir temel model eğitmez; mevcut modeli OYA AL adı ve
  sistem talimatıyla ayrı bir Ollama etiketi olarak kaydeder.
- Kaynak model etiketi `qwen3.5:4b` varsayılmıştır.
- Bu adım tek başına GGUF dışa aktarımı veya görsel/video yeteneği eklemez.

## Kurulum

Ollama'nın açık olduğundan ve `qwen3.5:4b` modelinin yüklü olduğundan emin ol.

Komut satırından:
```sh
ollama create oya-al:1.0 -f OYA_AL_1_0/Modelfile
ollama run oya-al:1.0
```

Windows'ta `Kurulum.vbs` dosyasını çalıştırarak kurulumu gizli pencerede başlatabilirsin.
Sonuç `kurulum_sonucu.txt` dosyasına yazılır.
