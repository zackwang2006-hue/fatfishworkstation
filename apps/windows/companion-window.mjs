import {BrowserWindow,ipcMain,screen,session} from 'electron';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {readFile,writeFile,rename} from 'node:fs/promises';
import {randomUUID} from 'node:crypto';
import {safeBounds,sizes} from './companion-state.mjs';

export class CompanionWindow {
  constructor({root,dataDir,getState,getBinding,openTarget,smoke=false}) {
    Object.assign(this,{root,getState,getBinding,openTarget,smoke});this.file=join(dataDir,'companion-window.json');this.url=pathToFileURL(join(root,'ui','companion.html')).href;
    this.window=null;this.settings={top:true};this.through=false;this.token=randomUUID();this.binding=null;this.saveQueue=Promise.resolve();
    this.displayChanged=()=>{if(this.window)this.window.setBounds(this.bounds(this.window.getBounds()));};
    for(const name of ['display-added','display-removed','display-metrics-changed'])screen.on(name,this.displayChanged);
    ipcMain.handle('whale:companion',async(event,action,payload)=>{
      if(!this.window||event.sender!==this.window.webContents||event.senderFrame!==this.window.webContents.mainFrame||event.senderFrame.url!==this.url)return {ok:false,error:'IPC_REJECTED'};
      try {
        if(action==='state')return {ok:true,data:this.state()};
        if(action==='hide'){this.close();return {ok:true};}
        if(action==='size'){if(!Object.hasOwn(sizes,payload))throw Error('INVALID_SIZE');const [width,height]=sizes[payload];this.window.setBounds(this.bounds({...this.window.getBounds(),width,height}));this.save();}
        else if(action==='top'){if(typeof payload!=='boolean')throw Error('INVALID_VALUE');this.settings.top=payload;this.window.setAlwaysOnTop(payload);this.save();}
        else if(action==='through'){if(typeof payload!=='boolean')throw Error('INVALID_VALUE');this.through=payload;this.window.setIgnoreMouseEvents(payload,{forward:true});}
        else if(action==='open'){const current=this.state();if(payload?.token!==current.token||payload?.kind!==current.kind||payload?.conversation_id!==current.conversation_id||payload?.proposal_id!==current.proposal_id)throw Error('STALE_TARGET');await this.openTarget(current);}
        else throw Error('IPC_REJECTED');
        this.push();return {ok:true,data:this.state()};
      }catch(e){return {ok:false,error:e.message};}
    });
  }
  bounds(value){return safeBounds(value,screen.getAllDisplays().map(d=>d.workArea));}
  async init(){try {const s=JSON.parse(await readFile(this.file,'utf8'));this.settings={bounds:this.bounds(s.bounds),top:s.top!==false};}catch{}return this;}
  state(){const binding=JSON.stringify(this.getBinding());if(binding!==this.binding){this.binding=binding;this.token=randomUUID();}return {...this.getState(),token:this.token,top:this.settings.top,through:this.through,preference_error:Boolean(this.preferenceError),size:Object.keys(sizes).find(k=>sizes[k][0]===(this.window?.getBounds().width??this.settings.bounds?.width??320))??"medium"};}
  push(){if(this.window&&!this.window.isDestroyed()&&!this.window.webContents.isLoadingMainFrame())this.window.webContents.send('whale:companion-state',this.state());}
  save(){if(this.window&&!this.window.isDestroyed())this.settings.bounds=this.window.getBounds();const data=JSON.stringify(this.settings);this.saveQueue=this.saveQueue.catch(()=>{}).then(async()=>{await writeFile(this.file+'.tmp',data);await rename(this.file+'.tmp',this.file);this.preferenceError=false;this.push();}).catch(()=>{this.preferenceError=true;this.push();});}
  async show(){
    if(this.window){this.window.showInactive();return;}
    const isolated=session.fromPartition('companion');isolated.setPermissionRequestHandler((_c,_p,cb)=>cb(false));isolated.setPermissionCheckHandler(()=>false);
    isolated.webRequest.onBeforeRequest((details,callback)=>{let allowed=false;try{const u=new URL(details.url);allowed=u.protocol==='file:'&&decodeURIComponent(u.pathname).toLowerCase().startsWith(decodeURIComponent(new URL(pathToFileURL(this.root+'/').href).pathname).toLowerCase());}catch{}callback({cancel:!allowed});});
    this.through=false;
    const w=this.window=new BrowserWindow({...this.bounds(this.settings.bounds),show:false,frame:false,transparent:true,resizable:false,skipTaskbar:true,alwaysOnTop:this.settings.top,hasShadow:false,title:'鲸鲸 · 数字人',webPreferences:{preload:join(this.root,'companion-preload.cjs'),partition:'companion',sandbox:true,contextIsolation:true,nodeIntegration:false,webSecurity:true,backgroundThrottling:false,devTools:this.smoke}});
    w.webContents.setWindowOpenHandler(()=>({action:'deny'}));w.webContents.on('will-navigate',e=>e.preventDefault());w.webContents.on('will-attach-webview',e=>e.preventDefault());
    w.on('move',()=>this.save());w.on('resize',()=>this.save());w.on('closed',()=>{if(this.window===w){this.window=null;clearInterval(this.timer);this.timer=null;this.through=false;}});
    w.webContents.on('render-process-gone',()=>{if(!w.isDestroyed())w.destroy();});
    try{await w.loadURL(this.url);if(!w.isDestroyed()){w.showInactive();this.push();this.timer=setInterval(()=>this.push(),500);}}catch(e){if(!w.isDestroyed())w.destroy();throw e;}
  }
  async recover(){await this.show();if(!this.window)return;this.through=false;this.window.setIgnoreMouseEvents(false);this.window.setBounds(this.bounds(this.window.getBounds()));this.window.show();this.window.focus();this.push();}
  close(){if(this.window){this.save();this.window.destroy();}}
  async dispose(){this.close();for(const n of ['display-added','display-removed','display-metrics-changed'])screen.removeListener(n,this.displayChanged);ipcMain.removeHandler('whale:companion');await this.saveQueue;}
}
