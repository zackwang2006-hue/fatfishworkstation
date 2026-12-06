class WakeCapture extends AudioWorkletProcessor{
  constructor(){super();this.buffer=new Float32Array(1600);this.used=0;}
  process(inputs,outputs){for(const channel of outputs[0]??[])channel.fill(0);const input=inputs[0]?.[0];if(input)for(const x of input){this.buffer[this.used++]=Math.max(-1,Math.min(1,x));if(this.used===1600){this.port.postMessage(this.buffer.buffer,[this.buffer.buffer]);this.buffer=new Float32Array(1600);this.used=0;}}return true;}
}
registerProcessor('jingjing-wake-capture',WakeCapture);
