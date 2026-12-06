import {Store} from '../../../foundation/store.mjs';
import {createServer} from '../../../foundation/server.mjs';
import {Attachments} from '../../../foundation/attachments.mjs';
import {mkdirSync,writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {resolve,dirname} from 'node:path';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
mkdirSync(resolve(root,'evidence/private'),{recursive:true});
const runId=crypto.randomUUID();
const store=new Store(resolve(root,`evidence/private/network-test-05-${runId}.sqlite`));
const device=store.issueDevice('Android isolated integration test');

const attachments=new Attachments(store,{directory:resolve(root,`evidence/private/attachments-05-${runId}`)});
const server=createServer(store,{logger:()=>{},attachments});
server.listen(0,'127.0.0.1',()=>{const url='http://127.0.0.1:'+server.address().port;writeFileSync(resolve(root,'evidence/private/billing-network.credentials.local.json'),JSON.stringify({token:device.token,url}),{mode:0o600});console.log('Isolated Android 0.5 fixture '+url+' (credential saved privately)');});
const stop=()=>server.close(()=>{store.revoke(device,device.id);store.close();process.exit(0);});
process.once('SIGINT',stop);process.once('SIGTERM',stop);
