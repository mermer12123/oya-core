let socket=null,context=null,source=null,worklet=null,stream=null;
let playbackQueue=Promise.resolve();
const send=(type,extra={})=>chrome.runtime.sendMessage({type,...extra});

function playQueued(blob){
  playbackQueue=playbackQueue.then(()=>new Promise(resolve=>{
    const url=URL.createObjectURL(blob);
    const audio=new Audio(url);
    const finish=()=>{URL.revokeObjectURL(url);resolve();};
    audio.onended=finish;
    audio.onerror=finish;
    audio.play().catch(finish);
  }));
}

async function start(streamId,voiceProfile){
  stream=await navigator.mediaDevices.getUserMedia({audio:{mandatory:{chromeMediaSource:"tab",chromeMediaSourceId:streamId}},video:false});
  context=new AudioContext();
  await context.audioWorklet.addModule(chrome.runtime.getURL("pcm-worklet.js"));
  source=context.createMediaStreamSource(stream);
  worklet=new AudioWorkletNode(context,"oya-pcm");
  source.connect(worklet);\n  worklet.connect(context.destination);
  socket=new WebSocket("ws://127.0.0.1:8766/live?profile="+encodeURIComponent(voiceProfile||"auto"));
  socket.binaryType="arraybuffer";
  socket.onopen=()=>send("OYA_DUB_ENGINE_CONNECTED");
  socket.onmessage=event=>{
    const msg=JSON.parse(event.data);
    if(msg.type==="dub"){
      const bytes=Uint8Array.from(atob(msg.audio),c=>c.charCodeAt(0));
      playQueued(new Blob([bytes],{type:"audio/mpeg"}));
      send("OYA_DUB_TRANSCRIPT",{source:msg.source,text:msg.text,speaker:msg.speaker,speakerCount:msg.speaker_count,profile:msg.profile});
    } else if(msg.type==="error") send("OYA_DUB_ERROR",{message:msg.message});
    else if(msg.type==="ready") send("OYA_DUB_ENGINE_STATUS",{message:msg.message});
    else if(msg.type==="unsupported_language") send("OYA_DUB_ERROR",{message:"Bu kaynak dil henüz desteklenmiyor: "+msg.language});
  };
  socket.onerror=()=>send("OYA_DUB_ERROR",{message:"Yerel dublaj bağlantısı kesildi."});
  worklet.port.onmessage=e=>{if(socket?.readyState===WebSocket.OPEN)socket.send(e.data);};
  socket.onclose=()=>send("OYA_DUB_STOPPED");
}
function stop(){
  try{socket?.close();}catch{}
  try{worklet?.disconnect();source?.disconnect();stream?.getTracks().forEach(t=>t.stop());context?.close();}catch{}
  socket=null;context=null;source=null;worklet=null;stream=null;
  playbackQueue=Promise.resolve();
}
chrome.runtime.onMessage.addListener(m=>{
  if(m?.target!=="offscreen")return;
  if(m.type==="OYA_DUB_CAPTURE")start(m.streamId,m.voiceProfile).catch(e=>send("OYA_DUB_ERROR",{message:e.message}));
  if(m.type==="OYA_DUB_STOP")stop();
});
