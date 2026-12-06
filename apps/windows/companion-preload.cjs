const {contextBridge,ipcRenderer}=require('electron');
const actions=new Set(['state','hide','size','top','through','open']);
contextBridge.exposeInMainWorld('companion',Object.freeze({
  invoke:(action,payload)=>actions.has(action)?ipcRenderer.invoke('whale:companion',action,payload):Promise.resolve({ok:false,error:'IPC_REJECTED'}),
  onState:callback=>{if(typeof callback==='function')ipcRenderer.on('whale:companion-state',(_e,state)=>callback(state));}
}));
