import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { inflateSync } from 'node:zlib';
import { validatePayload } from '../contracts/record.mjs';
import { noteSearchText, imageDependencies, relationIsVisible, richNotePayload } from '../contracts/rich-editor.mjs';
const fixtures = JSON.parse(readFileSync(new URL('../contracts/rich-editor-fixtures.json', import.meta.url), 'utf8'));

test('20 rich editor fixtures retain every field and use a complete decodable PNG', () => {
  assert.equal(fixtures.cases.length, 20); const bytes = Buffer.from(fixtures.attachment.base64, 'base64');
  assert.equal(createHash('sha256').update(bytes).digest('hex'), fixtures.attachment.sha256);
  assert.deepEqual(bytes.subarray(0, 8), Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]));
  const compressed = []; let offset = 8;
  while (offset < bytes.length) {
    const size = bytes.readUInt32BE(offset), name = bytes.subarray(offset + 4, offset + 8).toString(), data = bytes.subarray(offset + 4, offset + 8 + size);
    let crc = 0xffffffff; for (const byte of data) { crc ^= byte; for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0); }
    assert.equal((crc ^ 0xffffffff) >>> 0, bytes.readUInt32BE(offset + 8 + size));
    if (name === 'IDAT') compressed.push(data.subarray(4)); offset += size + 12;
  }
  assert.equal(offset, bytes.length); assert.deepEqual(inflateSync(Buffer.concat(compressed)), Buffer.from([0, 26, 136, 204, 255]));
  for (const sample of fixtures.cases) {
    const before = JSON.stringify(sample.payload), checked = validatePayload(sample.payload);
    assert.equal(JSON.stringify(sample.payload), before); assert.deepEqual(checked, sample.payload);
    assert.equal(noteSearchText(sample.payload.content), sample.search_text);
    assert.deepEqual(imageDependencies(sample.payload.content), [fixtures.attachment.sha256]);
  }
});

test('search includes alt and literal text, joins runs but excludes marks and field names', () => {
  const sample = fixtures.cases[0], text = noteSearchText(sample.payload.content);
  assert.ok(text.includes('<script>alert("文字")</script>')); assert.ok(text.includes('中文/English <script>'));
  assert.ok(text.includes('图片说明 1 中文 🐳')); assert.ok(text.includes('\n\n图片说明'));
  for (const excluded of ['font_size', 'attachment_id', 'https://example.org/', '#1A88CC', fixtures.attachment.sha256]) assert.ok(!text.includes(excluded));
});

test('rich local payload allows blank title without loosening server or content validation', () => {
  const content = fixtures.cases[0].payload.content, before = structuredClone(content);
  const local = richNotePayload('', content); assert.equal(local.title, ''); assert.deepEqual(local.content, before);
  local.content.blocks[0].runs[0].text = 'changed output'; assert.deepEqual(content, before);
  assert.throws(() => validatePayload(local));
  assert.throws(() => richNotePayload('x'.repeat(501), content));
  assert.throws(() => richNotePayload(' '.repeat(501), content));
  const bad = structuredClone(content); bad.blocks[0].runs[0].marks.href = 'javascript:alert(1)';
  assert.throws(() => richNotePayload('', bad)); assert.throws(() => noteSearchText(bad));
});

test('reference visibility does not resurrect deleted edges or erase uncached file links', () => {
  const a = { id: 'a', title: 'A', deleted: false }, b = { id: 'b', title: 'B', deleted: false };
  const edge = { id: 'edge', title: 'reference', type: 'relation', content_version: 1, deleted: false,
    content: { source_id: 'a', target: { kind: 'record', id: 'b' }, relation: 'reference' } };
  assert.equal(relationIsVisible(edge, [a, b]), true);
  assert.equal(relationIsVisible(edge, [a, { ...b, deleted: true }]), false);
  assert.equal(relationIsVisible({ ...edge, deleted: true }, [a, b]), false);
  assert.equal(relationIsVisible(edge, [a]), false);
  assert.equal(relationIsVisible({ ...edge, content: { ...edge.content, target: { kind: 'record', id: 'edge' } } }, [a, edge]), false);
  assert.equal(relationIsVisible({ ...edge, content: { ...edge.content, target: { kind: 'attachment', id: fixtures.attachment.sha256 } } }, [a]), true);
});
