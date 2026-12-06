import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,symlinkSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {loadCompanionPackages} from '../persona-skills.mjs';
const source=fileURLToPath(new URL('../',import.meta.url)),knownTools=['describe_record_type','query_records','read_record','read_url','read_attachment','propose_records','query_agent_proposals'];
const persona=JSON.parse(readFileSync(join(source,'companion/persona.json'))),skill=JSON.parse(readFileSync(join(source,'skills/capture-note/skill.json')));
function fixture(){const directory=mkdtempSync(join(tmpdir(),'jj-packages-'));mkdirSync(join(directory,'companion'));mkdirSync(join(directory,'skills'));writeFileSync(join(directory,'companion/persona.json'),JSON.stringify(persona));return directory;}
function add(directory,value=skill,name=value.id){mkdirSync(join(directory,'skills',name));writeFileSync(join(directory,'skills',name,'skill.json'),JSON.stringify(value));}
const rejected=dir=>assert.throws(()=>loadCompanionPackages({directory:dir,knownTools}),{code:'COMPANION_PACKAGE_INVALID'});

test('bundled original packages expose immutable complete content and raw byte hashes',()=>{
 const loaded=loadCompanionPackages({knownTools});assert.equal(loaded.persona.owner_address,'狗修金');assert.equal(loaded.persona.id,'jingjing');assert.equal(loaded.skills.length,2);assert(loaded.persona.prompt.includes('不能捏造'));
 for(const p of [loaded.persona,...loaded.skills]){const file=p===loaded.persona?'companion/persona.json':`skills/${p.id}/skill.json`;assert.equal(p.sha256,createHash('sha256').update(readFileSync(join(source,file))).digest('hex'));assert(Object.isFrozen(p));}
 assert.throws(()=>loaded.skills[0].allowed_tools.push('shell'),TypeError);
});
test('package reader rejects executable fields, undeclared tools and nested skill execution',()=>{
 for(const change of [{command:'node anything'},{allowed_tools:['shell']},{allowed_tools:['run_skill_tool']},{allowed_tools:['read_record','read_record']},{instructions:''},{id:'other'},{version:'latest'}]){const dir=fixture();add(dir,{...skill,...change},skill.id);rejected(dir);}
});
test('oversized, malformed UTF8 and unsupported package schemas fail closed',()=>{
 for(const value of [Buffer.alloc(16385,65),Buffer.from([0xff]),Buffer.from('{"schema_version":2}')]){const dir=fixture();writeFileSync(join(dir,'companion/persona.json'),value);rejected(dir);}
 const dir=fixture();add(dir,{...skill,instructions:'鲸'.repeat(3000)});rejected(dir);
 for(const change of [{id:null},{id:true},{owner_address:'狗\0修金'},{prompt:'\uD800'}]){const p=fixture();writeFileSync(join(p,'companion/persona.json'),JSON.stringify({...persona,...change}));rejected(p);}
});
test('symlinked package directories cannot read from outside the selected root',()=>{
 const dir=fixture(),outside=fixture();add(outside);symlinkSync(join(outside,'skills',skill.id),join(dir,'skills',skill.id),'junction');rejected(dir);
});
test('same version changed bytes changes fingerprint and empty skill inventory is supported',()=>{
 const dir=fixture();let first=loadCompanionPackages({directory:dir,knownTools});assert.deepEqual(first.skills,[]);add(dir);first=loadCompanionPackages({directory:dir,knownTools});writeFileSync(join(dir,'skills',skill.id,'skill.json'),JSON.stringify({...skill,instructions:skill.instructions+'\n更新。'}));const second=loadCompanionPackages({directory:dir,knownTools});assert.equal(first.skills[0].version,second.skills[0].version);assert.notEqual(first.skills[0].sha256,second.skills[0].sha256);
});
