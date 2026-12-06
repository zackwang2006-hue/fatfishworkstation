import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdir,mkdtemp,writeFile,readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {CredentialVault,waitForWindowsProfileKey} from '../vault.mjs';

test('fresh Windows profile key must persist before credential acknowledgement; unavailable key never saves ciphertext',async()=>{
  const parent=new URL('../.test-data/vault-durable/',import.meta.url);await mkdir(parent,{recursive:true});const root=await mkdtemp(new URL('case-',parent)),key=join(root,'Local State'),path=join(root,'credential.json');let acknowledged=false;
  const crypto={isAvailable:async()=>true,encrypt:async s=>Buffer.from(s),decrypt:async b=>String(b),ensureDurable:()=>waitForWindowsProfileKey(key,{timeoutMs:150,pollMs:10})},v=await new CredentialVault(path,crypto).open(),credential={id:'test',token:'test-token-is-long-enough',role:'owner',name:'fixture',expires_at:null};
  await assert.rejects(v.save(credential,'http://127.0.0.1:12345'),/SECURE_STORAGE_PENDING/);await assert.rejects(readFile(path),{code:'ENOENT'});assert.equal(v.info('http://127.0.0.1:12345').configured,false);
  const saved=v.save(credential,'http://127.0.0.1:12345').then(()=>{acknowledged=true;});await delay(20);assert.equal(acknowledged,false);const exact=JSON.stringify({os_crypt:{encrypted_key:'synthetic-encrypted-key-for-test-only-xxxxxxxx'}});await writeFile(key,exact);await saved;assert.equal(acknowledged,true);assert.equal(await readFile(key,'utf8'),exact);assert.equal((await new CredentialVault(path,crypto).open()).info('http://127.0.0.1:12345').configured,true);
});
