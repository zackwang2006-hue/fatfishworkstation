import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { validatePayload, validateRecord, validateNoteContent, validateRelationContent, payloadFromRecord, recordType } from '../contracts/record.mjs';
const fixtures = JSON.parse(readFileSync(new URL('../contracts/record-fixtures.json', import.meta.url)));
for (const example of fixtures.valid) test(`shared record fixture: ${example.name}`, () => {
  const original = JSON.stringify(example);
  assert.deepEqual(validatePayload(example.payload), example.payload);
  assert.deepEqual(validateRecord(example.record), example.record);
  assert.deepEqual(payloadFromRecord(example.record), example.payload);
  assert.equal(recordType(example.record), example.payload.type ?? (example.payload.event ? 'event' : 'basic'));
  assert.equal(JSON.stringify(example), original);
  const tombstone = { ...example.record, deleted: true };
  assert.deepEqual(validateRecord(tombstone), tombstone);
});
for (const example of fixtures.invalid) test(`reject payload: ${example.name}`, () => assert.throws(() => validatePayload(example.payload), { code: example.error }));
for (const example of fixtures.invalid_records) test(`reject record: ${example.name}`, () => assert.throws(() => validateRecord(example.record), { code: example.error }));
for (const example of fixtures.delete_payloads) test(`delete compatibility: ${example.name}`, () => {
  const original = JSON.stringify(example.payload); assert.deepEqual(validatePayload(example.payload, { action: 'delete' }), {}); assert.equal(JSON.stringify(example.payload), original);
});
test('contract makes detached copies, including styled runs', () => {
  const example = fixtures.valid.find(v => v.name === 'note-rich-all-blocks');
  const result = payloadFromRecord(example.record); result.content.blocks[0].runs[0].text = 'changed';
  assert.notEqual(result.content.blocks[0].runs[0].text, example.payload.content.blocks[0].runs[0].text);
});
test('note bounds count Unicode UTF-16, runs and serialized UTF-8 bytes', () => {
  const block = {id:'a', type:'paragraph', runs:[{text:'x', marks:{bold:false,color:null,font_size:null,href:null}}]};
  assert.throws(() => validateNoteContent({blocks:Array.from({length:1001},(_,i)=>({...block,id:`b${i}`}))}), {code:'INVALID_PAYLOAD'});
  assert.throws(() => validateNoteContent({blocks:[{...block,runs:Array(10001).fill(block.runs[0])}]}), {code:'INVALID_PAYLOAD'});
  assert.throws(() => validateNoteContent({blocks:[{...block,runs:[{...block.runs[0],text:'🌊'.repeat(100001)}]}]}), {code:'INVALID_PAYLOAD'});
  assert.throws(() => validateNoteContent({blocks:[{...block,runs:[{...block.runs[0],text:'鲸'.repeat(190000)}]}]}), {code:'INVALID_PAYLOAD'});
});
test('relations only describe ordinary references with strict attachment IDs', () => {
  const value = {source_id:'a',target:{kind:'record',id:'b'},relation:'reference'};
  assert.deepEqual(validateRelationContent(value), value);
  assert.throws(() => validateRelationContent({...value,relation:'parent'}), {code:'INVALID_PAYLOAD'});
  assert.throws(() => validateRelationContent({...value,target:{kind:'attachment',id:'../file'}}), {code:'INVALID_PAYLOAD'});
});
