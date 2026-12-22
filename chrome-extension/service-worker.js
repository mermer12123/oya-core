async function ensureOffscreen(){
  const url=chrome.runtime.getURL("offscreen.html");
  const contexts=await chrome.runtime.getContexts({contextTypes:["OFFSCREEN_DOCUMENT"],documentUrls:[url]});
  if(!contexts.length)await chrome.offscreen.createDocument({url:"offscreen.html",reasons:["USER_MEDIA","AUDIO_PLAYBACK"],justification:"Capture the user's active tab audio after an explicit click and play the translated Turkish dub."});
}
chrome.runtime.onMessage.addListener((m,sender,reply)=>{
  if(m?.type==="OYA_DUB_START"){
    (async()=>{
      try{
        const tab=await chrome.tabs.get(m.tabId);
        const streamId=await chrome.tabCapture.getMediaStreamId({targetTabId:tab.id});
        await ensureOffscreen();
        chrome.runtime.sendMessage({target:"offscreen",type:"OYA_DUB_CAPTURE",streamId});
        reply({ok:true});
      }catch(e){reply({ok:false,error:e.message});}
    })();
    return true;
  }
  if(m?.type==="OYA_DUB_STOP"){
    chrome.runtime.sendMessage({target:"offscreen",type:"OYA_DUB_STOP"});
    reply({ok:true}); return true;
  }
  if(m?.type==="OYA_DUB_ENGINE_CONNECTED"||m?.type==="OYA_DUB_STOPPED"||m?.type==="OYA_DUB_ERROR"||m?.type==="OYA_DUB_TRANSCRIPT"){
    chrome.runtime.sendMessage(m); return false;
  }
});