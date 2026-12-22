const titleEl=document.getElementById("videoTitle"),metaEl=document.getElementById("videoMeta"),button=document.getElementById("startButton"),dot=document.getElementById("statusDot"),note=document.getElementById("note"),transcript=document.getElementById("transcript"),voiceSelect=document.getElementById("voiceProfile"),voiceMeta=document.getElementById("voiceMeta");
let tabId=null,running=false;
const profiles=[];
for(let i=1;i<=100;i++){
 const female=i%2===0,variant=Math.ceil(i/2);
 const id=(female?"tr_f_":"tr_m_")+String(variant).padStart(2,"0");
 profiles.push({id,label:(female?"Kadın":"Erkek")+" profil "+String(variant).padStart(2,"0")});
}
voiceSelect.innerHTML="";
for(const p of profiles){const o=document.createElement("option");o.value=p.id;o.textContent=p.label;voiceSelect.appendChild(o);}
voiceSelect.value="tr_m_01";
voiceMeta.textContent="100 profil hazır · 2 temel Türkçe ses, farklı perde ve hız kombinasyonları.";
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
 note.textContent=ok?"Motor hazır. Başlat'a basınca bu sekmenin sesi yakalanır.":"Önce oya-dub-engine klasöründeki run.bat dosyasını çalıştır.";
}
button.addEventListener("click",async()=>{
 if(!tabId)return;
 if(!running){
  button.disabled=true;button.textContent="Bağlanıyor…";
  const r=await chrome.runtime.sendMessage({type:"OYA_DUB_START",tabId,voiceProfile:voiceSelect.value});
  if(r?.ok){running=true;button.textContent="Dublajı durdur";note.textContent="OYA DUB çalışıyor. Seçili Türkçe ses profili kullanılıyor.";}
  else{button.textContent="Başlatılamadı";note.textContent=r?.error||"Motor bağlantısı kurulamadı.";}
  button.disabled=false;
 }else{
  await chrome.runtime.sendMessage({type:"OYA_DUB_STOP"});running=false;button.textContent="Türkçe dublajı başlat";note.textContent="Dublaj durduruldu.";
 }
});
chrome.runtime.onMessage.addListener(m=>{
 if(m?.type==="OYA_DUB_ENGINE_CONNECTED"){dot.classList.add("on");note.textContent="Yerel motor bağlandı. Ses işleniyor.";}
 if(m?.type==="OYA_DUB_TRANSCRIPT"){transcript.textContent="Türkçe: "+m.text;}
 if(m?.type==="OYA_DUB_ERROR"){note.textContent="Hata: "+m.message;}
 if(m?.type==="OYA_DUB_STOPPED"){running=false;button.textContent="Türkçe dublajı başlat";}
});
init();