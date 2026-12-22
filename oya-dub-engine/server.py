"""OYA DUB local audio engine. Processes user-captured tab audio; no DRM bypass."""
import asyncio, base64, io, os, tempfile
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
import edge_tts
from argostranslate import translate as argos_translate

APP=FastAPI(title="OYA DUB Local Engine",version="0.3.0")
APP.add_middleware(CORSMiddleware,allow_origins=[],allow_origin_regex=r"chrome-extension://.*",allow_methods=["*"],allow_headers=["*"])
MODEL_SIZE=os.getenv("OYA_WHISPER_MODEL","base")
DEVICE=os.getenv("OYA_WHISPER_DEVICE","cpu")
COMPUTE=os.getenv("OYA_WHISPER_COMPUTE","int8")
whisper=None

# 100 selectable profiles are pitch/rate variations over two available Turkish neural voices.
# They are profiles, not 100 separately trained or independently licensed voice models.
VOICE_PROFILES={}
for number in range(1,51):
    step=number-1
    rate=f"{-12 + (step % 9)*3:+d}%"
    pitch=f"{-12 + (step // 9)*4:+d}Hz"
    VOICE_PROFILES[f"tr_m_{number:02d}"]={"voice":"tr-TR-AhmetNeural","rate":rate,"pitch":pitch,"label":f"Erkek profil {number:02d}"}
    VOICE_PROFILES[f"tr_f_{number:02d}"]={"voice":"tr-TR-EmelNeural","rate":rate,"pitch":pitch,"label":f"Kadın profil {number:02d}"}

def get_whisper():
    global whisper
    if whisper is None:
        whisper=WhisperModel(MODEL_SIZE,device=DEVICE,compute_type=COMPUTE)
    return whisper

def translate_en_tr(text:str)->str:
    installed=argos_translate.get_installed_languages()
    en=next((x for x in installed if x.code=="en"),None)
    tr=next((x for x in installed if x.code=="tr"),None)
    if not en or not tr:
        raise RuntimeError("İngilizce→Türkçe Argos dil paketi kurulu değil. setup.bat dosyasını çalıştır.")
    pair=en.get_translation(tr)
    if pair is None: raise RuntimeError("İngilizce→Türkçe çeviri modeli bulunamadı.")
    return pair.translate(text)

async def speak_tr(text:str,profile:dict)->bytes:
    communicate=edge_tts.Communicate(text,profile["voice"],rate=profile["rate"],pitch=profile["pitch"],volume="+0%")
    out=io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"]=="audio": out.write(chunk["data"])
    return out.getvalue()

@APP.get("/health")
def health():
    return {"ok":True,"engine":"OYA DUB","whisper_model":MODEL_SIZE,"device":DEVICE,"turkish_voice_profiles":len(VOICE_PROFILES)}

@APP.get("/voices")
def voices():
    return [{"id":key,**value} for key,value in VOICE_PROFILES.items()]

@APP.websocket("/live")
async def live(ws:WebSocket):
    profile_id=ws.query_params.get("profile","tr_m_01")
    profile=VOICE_PROFILES.get(profile_id,VOICE_PROFILES["tr_m_01"])
    await ws.accept()
    try:
        await ws.send_json({"type":"ready","message":"OYA DUB motoru bağlandı","profile":profile_id})
        while True:
            raw=await ws.receive_bytes()
            if len(raw)<16000: continue
            with tempfile.NamedTemporaryFile(suffix=".wav",delete=False) as f:
                wav_path=f.name
            try:
                import wave
                with wave.open(wav_path,"wb") as wf:
                    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(16000); wf.writeframes(raw)
                segments,info=get_whisper().transcribe(wav_path,beam_size=1,vad_filter=True,language=None)
                spoken=" ".join(s.text.strip() for s in segments).strip()
                if not spoken:
                    await ws.send_json({"type":"empty"})
                    continue
                lang=info.language or "en"
                if lang=="tr": translated=spoken
                elif lang=="en": translated=translate_en_tr(spoken)
                else:
                    await ws.send_json({"type":"unsupported_language","language":lang,"text":spoken})
                    continue
                audio=await speak_tr(translated,profile)
                await ws.send_json({"type":"dub","source":spoken,"text":translated,"audio":base64.b64encode(audio).decode("ascii"),"format":"mp3","language":lang,"profile":profile_id})
            except Exception as exc:
                await ws.send_json({"type":"error","message":str(exc)[:400]})
            finally:
                try: os.unlink(wav_path)
                except OSError: pass
    except WebSocketDisconnect:
        return
