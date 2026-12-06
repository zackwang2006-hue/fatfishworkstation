import {readFileSync} from 'node:fs';
import {Store} from '../store.mjs';
const [path,mode]=process.argv.slice(2),s=new Store(path),actor=s.authenticate(readFileSync(0,'utf8'));
if(mode==='before')s.beforeCommit=()=>process.exit(91);
s.manual(actor,{epoch:s.epoch,command_id:'cmd-crash-0',entity_id:'crash',base_version:0,action:'create',payload:{title:'crash'}});
process.exit(91);
