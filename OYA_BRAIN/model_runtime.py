import json
import os
import re
import threading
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

    def load(self):
        os.environ.setdefault("HF_HOME", str(self.model_dir / "hf-cache"))
        os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
        try:
            import torch
            from transformers import pipeline
            from huggingface_hub import snapshot_download
        except Exception as exc:
            raise RuntimeError(
                "Model altyapısı yüklenemedi. Gerekli paketleri kontrol edin: " + str(exc)
            ) from exc

        self.model_dir.mkdir(parents=True, exist_ok=True)
        vision_path = self.model_dir / "LFM2.5-VL-450M"
        decision_path = self.model_dir / "Qwen3.5-0.8B"

        self._status("1/2 Görme modeli indiriliyor / hazırlanıyor…")
        snapshot_download(repo_id=VISION_MODEL_ID, local_dir=str(vision_path))
        self._status("1/2 LFM2.5-VL-450M yükleniyor…")
        self.vision_pipe = pipeline(
            "image-text-to-text",
            model=str(vision_path),
            device=-1,
            model_kwargs={"torch_dtype": torch.float32},
        )

        self._status("2/2 Karar modeli indiriliyor / hazırlanıyor…")
        snapshot_download(repo_id=DECISION_MODEL_ID, local_dir=str(decision_path))
        self._status("2/2 Qwen3.5-0.8B yükleniyor…")
        self.decision_pipe = pipeline(
            "image-text-to-text",
            model=str(decision_path),
            device=-1,
            model_kwargs={"torch_dtype": torch.float32},
        )
        self.ready = True
        self._status("İki model de hazır — birlikte çalışıyor.")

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
            "Sadece tek satır geçerli JSON döndür: {\\\"action\\\":\\\"...\\\",\\\"reason\\\":\\\"kısa neden\\\"}. "
            "action şu listeden biri olmalı: " + ", ".join(allowed) + ".\\n"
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
        # Conservative fallback: never fall back to random key presses.
        for action in allowed:
            if action.casefold() in answer.casefold():
                return action, "Model yanıtından güvenli eylem çıkarıldı.", answer[:500]
        return "Bekle", "Model geçerli bir eylem döndürmedi; güvenli bekleme.", answer[:500]
