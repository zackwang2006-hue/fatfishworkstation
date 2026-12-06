import test from 'node:test';
import assert from 'node:assert/strict';
import {safeBounds,presentation} from '../companion-state.mjs';
test('companion clamps removed display and oversized corrupt settings into work area',()=>{
  const a={x:-1280,y:40,width:1280,height:680};
  for(const s of [{x:99999,y:-99999,width:99999,height:99999},{x:NaN,y:Infinity,width:'bad'},null]){const b=safeBounds(s,[a]);assert(b.x>=a.x&&b.x+b.width<=a.x+a.width);assert(b.y>=a.y&&b.y+b.height<=a.y+a.height);}
  assert.deepEqual(safeBounds({x:-1200,y:50,width:260,height:360},[a,{x:0,y:0,width:1920,height:1040}]),{x:-1200,y:50,width:260,height:360});
});
test('companion prioritizes live capture and wake without publishing content or credentials',()=>{
  const s={secret:'private',agent:{proposals:[{id:'p',conversation_id:'c',status:'pending',summary:'private'}]},chat:{runs:[{conversation_id:'r',status:'running'}]}};
  assert.deepEqual(presentation(s),{kind:'confirmation',conversation_id:'c',proposal_id:'p'});
  assert.equal(presentation(s,{state:'listening'}).kind,'listening');assert.equal(presentation(s,{state:'listening'},{recording:true}).kind,'recording');
  s.agent.proposals[0].status='confirmed';assert.equal(presentation(s).kind,'generating');s.chat.runs[0].status='completed';assert.equal(presentation(s).kind,'idle');assert(!JSON.stringify(presentation(s)).includes('private'));
});
