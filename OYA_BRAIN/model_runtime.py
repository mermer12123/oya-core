import json
import os
import re
import threading
import time
from pathlib import Path

from PIL import Image

VISION_MODEL_ID = "LiquidAI/LFM2.5-VL-450M"
DECISION_MODEL_ID = "Qwen/Qwen3.5-0.8B"

class ModelPair:
    """Loads both local vision-language models and keeps them resident together."""

    def __init__(self, model_dir, status_callback=None):
        self.model_dir = Path(model_dir)
        self.status_callback = status_callback or (lambda _message: None)
        self.vision_pipe = None
        self.decision_pipe = None
        self.lock = threading.Lock()
        self.ready = False

    def _status(self, message):
        try:
            self.status_callback(message)
        except Exception:
            pass

    def download_models(self, progress_callback=None):
        """Download both model repositories with visible progress and retries."""
        callback = progress_callback or self._status
        # Keep downloads on the regular HTTPS path and give slow connections time.
        os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", "30")
        os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "90")
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        os.environ.setdefault("HF_HOME", str(self.model_dir / "hf-cache"))
        try:
            from huggingface_hub import snapshot_download
            from tqdm.auto import tqdm
        except Exception as exc:
            raise RuntimeError("İndirme altyapısı yüklenemedi: " + str(exc)) from exc

        last_report = [0.0]
        class GuiTqdm(tqdm):
            def update(self, n=1):
                result = super().update(n)
                now = time.monotonic()
                if self.total and now - last_report[0] >= 1.0:
                    last_report[0] = now
                    percent = min(100, int(self.n * 100 / self.total))
                    name = str(self.desc or "Dosya").replace("\\n", " ")[:55]
                    callback(f"{name}: %{percent} indirildi")
                return result

        self.model_dir.mkdir(parents=True, exist_ok=True)
        targets = [
            ("1/2 Görme modeli", VISION_MODEL_ID, self.model_dir / "LFM2.5-VL-450M"),
            ("2/2 Karar modeli", DECISION_MODEL_ID, self.model_dir / "Qwen3.5-0.8B"),
        ]
        for message, repo_id, target in targets:
            target.mkdir(parents=True, exist_ok=True)
            last_error = None
            for attempt in range(1, 4):
                callback(f"{message} indiriliyor — deneme {attempt}/3")
                try:
                    snapshot_download(
                        repo_id=repo_id,
                        local_dir=str(target),
                        max_workers=2,
                        tqdm_class=GuiTqdm,
                    )
                    last_error = None
                    break
                except Exception as exc:
                    last_error = exc
                    callback(f"{message}: bağlantı hatası ({attempt}/3): {str(exc)[:110]}")
                    if attempt < 3:
                        time.sleep(3 * attempt)
            if last_error is not None:
                raise RuntimeError(
                    f"{repo_id} indirilemedi. İnternet bağlantısını kontrol edip yeniden deneyin. "
                    f"İndirilen dosyalar korunur. Ayrıntı: {str(last_error)[:220]}"
                ) from last_error
        callback("İki model de indirildi. Artık çevrimdışı yüklenebilir.")

    def load(self):
        os.environ.setdefault("HF_HOME", str(self.model_dir / "hf-cache"))
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
        try:
            import torch
            from transformers import pipeline
        except Exception as exc:
            raise RuntimeError(
                "Model altyapısı yüklenemedi. Gerekli paketleri kontrol edin: " + str(exc)
            ) from exc

        vision_path = self.model_dir / "LFM2.5-VL-450M"
        decision_path = self.model_dir / "Qwen3.5-0.8B"
        required = [
            (vision_path, "LFM2.5-VL-450M"),
            (decision_path, "Qwen3.5-0.8B"),
        ]
        for folder, label in required:
            if not folder.is_dir() or not any(folder.glob("config.json")):
                raise RuntimeError(
                    f"{label} bulunamadı veya eksik. Önce 'Modelleri indir' düğmesine bas."
                )

        self._status("1/2 LFM2.5-VL-450M çevrimdışı yükleniyor…")
        self.vision_pipe = pipeline(
            "image-text-to-text",
            model=str(vision_path),
            device=-1,
            model_kwargs={"torch_dtype": torch.float32, "local_files_only": True},
        )

        self._status("2/2 Qwen3.5-0.8B çevrimdışı yükleniyor…")
        self.decision_pipe = pipeline(
            "image-text-to-text",
            model=str(decision_path),
            device=-1,
            model_kwargs={"torch_dtype": torch.float32, "local_files_only": True},
        )
        self.ready = True
        self._status("İki model de hazır — çevrimdışı çalışıyor.")

    @staticmethod
    def _text_from_result(result):
        if not result:
            return ""
        item = result[0] if isinstance(result, list) else result
        generated = item.get("generated_text", item) if isinstance(item, dict) else item
        if isinstance(generated, str):
            return generated.strip()
        if isinstance(generated, list):
            for message in reversed(generated):
                if isinstance(message, dict) and message.get("role") == "assistant":
                    content = message.get("content", "")
                    if isinstance(content, str):
                        return content.strip()
                    if isinstance(content, list):
                        return " ".join(
                            part.get("text", "") for part in content
                            if isinstance(part, dict) and part.get("type") == "text"
                        ).strip()
            if generated and isinstance(generated[-1], dict):
                return str(generated[-1].get("content", "")).strip()
        return str(generated).strip()

    def describe_screen(self, image):
        if not self.ready:
            raise RuntimeError("Modeller henüz hazır değil.")
        if not isinstance(image, Image.Image):
            raise TypeError("Görüntü PIL Image olmalı.")
        frame = image.convert("RGB")
        frame.thumbnail((512, 512))
        messages = [{
            "role": "user",
            "content": [
                {"type": "image", "image": frame},
                {"type": "text", "text":
                    "Bu Roblox oyun ekranını Türkçe ve kısa analiz et. "
                    "Oyuncunun görünür konumunu, çevredeki engelleri/alanı, "
                    "oyun içi mi lobi mi olduğunu ve görülebilen hedefleri belirt. "
                    "Emin olmadığın şeyi uydurma. En fazla 70 kelime."}
            ],
        }]
        with self.lock:
            result = self.vision_pipe(text=messages, max_new_tokens=100, do_sample=False)
        return self._text_from_result(result)

    def choose_action(self, screen_description, ocr_text, screen_state, recent_actions, action_values):
        if not self.ready:
            raise RuntimeError("Modeller henüz hazır değil.")
        allowed = [
            "İleri", "Geri", "Sol", "Sağ",
            "İleri + Sol", "İleri + Sağ", "Geri + Sol", "Geri + Sağ",
            "Zıpla", "İleri + Zıpla", "Bekle"
        ]
        prompt = (
            "Sen Roblox için hareket kararı veren bir oyun ajanısın. "
            "Yalnızca verilen gözlemlere göre karar ver; görmediğin rakip, hedef veya olay uydurma. "
            "Aynı yönü art arda seçme; yönleri ve ileri/geri hareketlerini dengeli dene. "
            "Eğer ekran lobi/menü/yükleme ise hareket etmek yerine Bekle seç. "
            'Sadece tek satır geçerli JSON döndür. Örnek: {"action":"İleri","reason":"açık alan"}. '
            "action şu listeden biri olmalı: " + ", ".join(allowed) + ".\n"
            "Ekran durumu: " + str(screen_state)[:100] + "\\n"
            "Görsel analiz: " + str(screen_description)[:700] + "\\n"
            "OCR metni: " + str(ocr_text)[:400] + "\\n"
            "Son hareketler: " + ", ".join(recent_actions[-6:]) + "\\n"
            "Öğrenilmiş eylem değerleri (yalnızca yardımcı sinyal): " + json.dumps(action_values, ensure_ascii=False)[:500]
        )
        messages = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
        with self.lock:
            result = self.decision_pipe(text=messages, max_new_tokens=90, do_sample=False)
        answer = self._text_from_result(result)
        match = re.search(r"\{.*?\}", answer, flags=re.DOTALL)
        if match:
            try:
                payload = json.loads(match.group(0))
                action = payload.get("action", "Bekle")
                reason = str(payload.get("reason", ""))[:160]
                if action in allowed:
                    return action, reason, answer[:500]
            except Exception:
                pass
        # Conservative fallback: never infer an action from incidental words.
        return "Bekle", "Model geçerli JSON eylemi döndürmedi; güvenli bekleme.", answer[:500]
