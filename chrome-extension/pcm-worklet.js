class OYAPCMProcessor extends AudioWorkletProcessor {
  constructor(){ super(); this.buffer=[]; this.samples=0; this.target=16000*4; }
  process(inputs){
    const input=inputs[0]?.[0]; if(!input) return true;
    // Resample the browser AudioContext stream to 16 kHz mono.
    const ratio=sampleRate/16000;
    for(let i=0;i<input.length;i+=ratio){
      const v=Math.max(-1,Math.min(1,input[Math.floor(i)]||0));
      this.buffer.push(v<0?v*32768:v*32767); this.samples++;
      if(this.samples>=this.target){
        const pcm=new Int16Array(this.buffer);
        this.port.postMessage(pcm.buffer,[pcm.buffer]); this.buffer=[]; this.samples=0;
      }
    }
    return true;
  }
}
registerProcessor("oya-pcm",OYAPCMProcessor);