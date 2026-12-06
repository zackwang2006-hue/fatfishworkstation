import {readFileSync,statfsSync} from 'node:fs';import {X509Certificate,createPrivateKey,createPublicKey} from 'node:crypto';import {spawnSync} from 'node:child_process';import {isIP} from 'node:net';
import {safePath,readConfig} from './common.mjs';import {createProviderRegistry} from '../foundation/providers/index.mjs';
export function doctor(root){
 const c=readConfig(root);let certificate=false,certificate_days_left=null,model_configuration_error=null,model_configured_count=0;
 try{const cert=new X509Certificate(readFileSync(safePath(root,c.certificate))),privateKey=createPrivateKey(readFileSync(safePath(root,c.privateKey))),host=new URL(c.publicOrigin).hostname;certificate_days_left=Math.floor((Date.parse(cert.validTo)-Date.now())/86400000);certificate=Date.parse(cert.validFrom)<=Date.now()&&certificate_days_left>=0&&!!(isIP(host)?cert.checkIP(host):cert.checkHost(host))&&cert.publicKey.export({format:'der',type:'spki'}).equals(createPublicKey(privateKey).export({format:'der',type:'spki'}));}catch{}
 const expected={openpyxl:'3.1.5',pypdf:'6.21.4',xlrd:'2.0.2'},python=process.env.JINGJING_PYTHON??(process.platform==='win32'?'python':'python3');
 const code='import importlib.metadata as m,json\nr={}\nfor name in ["openpyxl","pypdf","xlrd"]:\n try:r[name]=m.version(name)\n except m.PackageNotFoundError:r[name]=None\nprint(json.dumps(r))';
 const child=spawnSync(python,['-c',code],{encoding:'utf8',windowsHide:true,timeout:5000});let packages={};try{if(child.status===0)packages=JSON.parse(child.stdout);}catch{}
 try{model_configured_count=createProviderRegistry({configPath:safePath(root,'foundation/providers.local.json')}).catalog().filter(x=>x.configured).length;}catch{model_configuration_error='PROVIDER_INVALID_CONFIG';}
 const disk=statfsSync(root),python_ready=Object.entries(expected).every(([k,v])=>packages[k]===v);
 return {node:process.version,platform:process.platform,certificate,certificate_days_left,certificate_publicly_trusted:'not_verified',python_ready,python_packages:packages,model_configured_count,model_configuration_error,model_live_verified:false,qq_configured:c.qqEnabled,qq_live_verified:false,free_bytes:Number(disk.bavail)*Number(disk.bsize),ready_for_core:Number(process.versions.node.split('.')[0])>=24&&certificate&&python_ready&&!model_configuration_error};
}
