const titleEl=document.getElementById("videoTitle"),metaEl=document.getElementById("videoMeta"),button=document.getElementById("startButton"),dot=document.getElementById("statusDot"),note=document.getElementById("note"),transcript=document.getElementById("transcript");
let tabId=null,running=false;
async function checkEngine(){try{const r=await fetch("http://127.0.0.1:8766/health");return r.ok;}catch{return false;}}
async function init(){
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true});tabId=tab?.id??null;
 if(!tabId){titleEl.textContent="Sekme bulunamadı";button.disabled=true;return;}
 titleEl.textContent=tab.title||"Aktif sekme";
 try{const r=await chrome.tabs.sendMessage(tabId,{type:"OYA_DUB_GET_VIDEO"});const v=r?.video;
 if(v)metaEl.textContent=v.source+" · "+(v.paused?"Duraklatıldı":"Oynatılıyor");
 else metaEl.textContent="Sayfada HTML5 video bulunamadı (bazı oynatıcılar desteklenmeyebilir).";
 }catch{metaEl.textContent="Bu Chrome sayfasında video algılanamıyor.";}
 const ok=await checkEngine();dot.classList.toggle("on",ok);
 button.disabled=!ok;button.textContent=ok?"Türkçe dublajı başlat":"OYA DUB motoru kapalı";
 note.textContent=ok?"Motor hazır. Konuşmacılar otomatik ayrılacak.":"Önce oya-dub-engine klasöründeki run.bat dosyasını çalıştır.";
}
button.addEventListener("click",async()=>{
 if(!tabId)return;
 if(!running){
  button.disabled=true;button.textContent="Bağlanıyor…";
  const r=await chrome.runtime.sendMessage({type:"OYA_DUB_START",tabId,voiceProfile:"auto"});
  if(r?.ok){running=true;button.textContent="Dublajı durdur";note.textContent="Otomatik konuşmacı tanıma etkin. İlk ses örneklerinde eşleştirme oturabilir.";}
  else{button.textContent="Başlatılamadı";note.textContent=r?.error||"Motor bağlantısı kurulamadı.";}
  button.disabled=false;
 }else{
  await chrome.runtime.sendMessage({type:"OYA_DUB_STOP"});running=false;button.textContent="Türkçe dublajı başlat";note.textContent="Dublaj durduruldu.";
 }
});
chrome.runtime.onMessage.addListener(m=>{
 if(m?.type==="OYA_DUB_ENGINE_CONNECTED"){dot.classList.add("on");note.textContent="Yerel motor bağlandı. Otomatik konuşmacı analizi yapılıyor.";}
 if(m?.type==="OYA_DUB_TRANSCRIPT"){transcript.textContent="Konuşmacı "+(m.speaker??"—")+" · Türkçe: "+m.text;}
 if(m?.type==="OYA_DUB_ERROR"){note.textContent="Hata: "+m.message;}
 if(m?.type==="OYA_DUB_STOPPED"){running=false;button.textContent="Türkçe dublajı başlat";}
});
init();
