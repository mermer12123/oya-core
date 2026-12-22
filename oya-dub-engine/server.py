"""OYA DUB local audio engine. User-authorized tab audio only; no DRM bypass."""
import asyncio, base64, io, os, tempfile, wave
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
import edge_tts
from argostranslate import translate as argos_translate

APP=FastAPI(title="OYA DUB Local Engine",version="0.4.0")
APP.add_middleware(CORSMiddleware,allow_origins=[],allow_origin_regex=r"chrome-extension://.*",allow_methods=["*"],allow_headers=["*"])
MODEL_SIZE=os.getenv("OYA_WHISPER_MODEL","base")
DEVICE=os.getenv("OYA_WHISPER_DEVICE","cpu")
COMPUTE=os.getenv("OYA_WHISPER_COMPUTE","int8")
whisper=None
speaker_encoder=None
speaker_encoder_checked=False

# 100 profiles are variations of two available Turkish neural voices, not 100 unique models.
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

def get_speaker_encoder():
    """Load optional CPU speaker embeddings once; graceful fallback if unavailable."""
    global speaker_encoder, speaker_encoder_checked
    if not speaker_encoder_checked:
        speaker_encoder_checked=True
        try:
            from resemblyzer import VoiceEncoder
            speaker_encoder=VoiceEncoder(device="cpu",verbose=False)
        except Exception as exc:
            print(f"OYA DUB: konuşmacı tanıma devre dışı: {exc}")
    return speaker_encoder

def assign_speaker(audio:np.ndarray, start:float, end:float, sample_rate:int, known:list)->tuple[int,bool]:
    """Match an utterance embedding to this session's speaker centroids."""
    encoder=get_speaker_encoder()
    if encoder is None or end-start < 1.25:
        return (known[-1]["id"] if known else 1, False)
    from resemblyzer import preprocess_wav
    a=max(0,int(start*sample_rate)); b=min(len(audio),int(end*sample_rate))
    clip=audio[a:b]
    if len(clip)<int(sample_rate*1.25):
        return (known[-1]["id"] if known else 1, False)
    wav16=preprocess_wav(clip.astype(np.float32)/32768.0, source_sr=sample_rate)
    if len(wav16)<20000:
        return (known[-1]["id"] if known else 1, False)
    emb=encoder.embed_utterance(wav16)
    norm=np.linalg.norm(emb)
    if not norm: return (known[-1]["id"] if known else 1,False)
    emb=emb/norm
    best_id,best_score=None,-1.0
    for item in known:
        score=float(np.dot(emb,item["centroid"]))
        if score>best_score: best_id,best_score=item["id"],score
    if best_id is not None and best_score>=0.76:
        item=next(x for x in known if x["id"]==best_id)
        updated=item["centroid"]*0.75+emb*0.25
        item["centroid"]=updated/(np.linalg.norm(updated) or 1.0)
        return best_id,True
    if len(known)>=8:
        return (best_id if best_id is not None else known[-1]["id"],False)
    new_id=len(known)+1
    known.append({"id":new_id,"centroid":emb})
    return new_id,True

def profile_for_speaker(speaker_id:int)->tuple[str,dict]:
    # Alternate voice families and vary the profile number to keep speakers distinct.
    number=((speaker_id-1)//2)%50+1
    profile_id=("tr_m_" if speaker_id%2 else "tr_f_")+f"{number:02d}"
    return profile_id,VOICE_PROFILES[profile_id]

def translate_en_tr(text:str)->str:
    installed=argos_translate.get_installed_languages()
    en=next((x for x in installed if x.code=="en"),None)
    tr=next((x for x in installed if x.code=="tr"),None)
    if not en or not tr: raise RuntimeError("İngilizce→Türkçe Argos dil paketi kurulu değil. setup.bat dosyasını çalıştır.")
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
    return {"ok":True,"engine":"OYA DUB","version":"0.4.0","whisper_model":MODEL_SIZE,"device":DEVICE,"turkish_voice_profiles":len(VOICE_PROFILES),"speaker_diarization":"optional-resemblyzer"}

@APP.get("/voices")
def voices():
    return [{"id":key,**value} for key,value in VOICE_PROFILES.items()]

@APP.websocket("/live")
async def live(ws:WebSocket):
    await ws.accept()
    session_speakers=[]
    await ws.send_json({"type":"ready","message":"OYA DUB motoru bağlandı; otomatik konuşmacı eşleştirme etkin","mode":"automatic"})
    try:
        while True:
            raw=await ws.receive_bytes()
            if len(raw)<16000: continue
            with tempfile.NamedTemporaryFile(suffix=".wav",delete=False) as f: wav_path=f.name
            try:
                with wave.open(wav_path,"wb") as wf:
                    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(16000); wf.writeframes(raw)
                pcm=np.frombuffer(raw,dtype=np.int16).copy()
                segments,info=get_whisper().transcribe(wav_path,beam_size=1,vad_filter=True,language=None)
                segments=list(segments)
                if not segments:
                    await ws.send_json({"type":"empty"}); continue
                lang=info.language or "en"
                if lang not in ("en","tr"):
                    await ws.send_json({"type":"unsupported_language","language":lang}); continue
                for seg in segments:
                    spoken=seg.text.strip()
                    if not spoken: continue
                    speaker_id,identified=assign_speaker(pcm,seg.start,seg.end,16000,session_speakers)
                    profile_id,profile=profile_for_speaker(speaker_id)
                    translated=spoken if lang=="tr" else translate_en_tr(spoken)
                    audio=await speak_tr(translated,profile)
                    await ws.send_json({"type":"dub","source":spoken,"text":translated,"audio":base64.b64encode(audio).decode("ascii"),"format":"mp3","language":lang,"profile":profile_id,"speaker":speaker_id,"speaker_count":len(session_speakers),"speaker_identified":identified})
            except Exception as exc:
                await ws.send_json({"type":"error","message":str(exc)[:400]})
            finally:
                try: os.unlink(wav_path)
                except OSError: pass
    except WebSocketDisconnect:
        return
