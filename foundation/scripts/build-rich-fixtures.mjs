import { createHash } from 'node:crypto';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { deflateSync } from 'node:zlib';
import { validatePayload } from '../contracts/record.mjs';
import { noteSearchText, imageDependencies } from '../contracts/rich-editor.mjs';

// A real 1 x 1 PNG, safe to decode in both native viewers and test renderers.
function chunk(name, bytes) {
  const data = Buffer.concat([Buffer.from(name), bytes]), size = Buffer.alloc(4), crc = Buffer.alloc(4);
  size.writeUInt32BE(bytes.length); let sum = 0xffffffff;
  for (const byte of data) { sum ^= byte; for (let bit = 0; bit < 8; bit++) sum = (sum >>> 1) ^ ((sum & 1) ? 0xedb88320 : 0); }
  crc.writeUInt32BE((sum ^ 0xffffffff) >>> 0); return Buffer.concat([size, data, crc]);
}
const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(1, 0); ihdr.writeUInt32BE(1, 4); ihdr[8] = 8; ihdr[9] = 6;
const png = Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(Buffer.from([0, 26, 136, 204, 255]))), chunk('IEND', Buffer.alloc(0))]);
const base64 = png.toString('base64');
const sha256 = createHash('sha256').update(Buffer.from(base64, 'base64')).digest('hex');
const sizes = [null, 12, 14, 16, 18, 20, 24, 32];
const marks = (i, override = {}) => ({ bold: i % 2 === 0, color: i % 3 ? '#1A88CC' : null, font_size: sizes[i % sizes.length], href: i % 2 ? 'https://example.org/notes?q=%E9%B2%B8%E9%B2%B8' : null, ...override });
const cases = Array.from({ length: 20 }, (_, i) => {
  const runs = [
    { text: `第 ${i + 1} 篇：鲸鲸 🐳 中文/English `, marks: marks(i) },
    { text: '<script>alert("文字")</script> & 保留换行\n第二行', marks: marks(i + 1) }
  ];
  const payload = validatePayload({ title: `富文本验收 ${String(i + 1).padStart(2, '0')} 🐳`, type: 'note', content_version: 1,
    content: { blocks: [
      { id: 'heading', type: 'heading', level: i % 3 + 1, runs: [{ text: '课程与灵感', marks: marks(i + 2) }] },
      { id: 'paragraph', type: 'paragraph', runs },
      { id: 'quote', type: 'quote', runs: [{ text: '保持原意，不丢格式。', marks: marks(i + 3) }] },
      { id: 'bullet', type: 'list_item', style: 'bullet', indent: i % 7, runs: [{ text: '复习知识点', marks: marks(i + 4) }] },
      { id: 'ordered', type: 'list_item', style: 'ordered', indent: (i + 1) % 7, runs: [{ text: '记录已完成', marks: marks(i + 5) }] },
      { id: 'empty', type: 'paragraph', runs: [] },
      { id: 'photo', type: 'image', attachment_id: sha256, alt: `图片说明 ${i + 1} 中文 🐳` },
      { id: 'shared-photo', type: 'image', attachment_id: sha256, alt: '同一文件的另一处引用' }
    ] } });
  return { id: `rich-${String(i + 1).padStart(2, '0')}`, payload, search_text: noteSearchText(payload.content), image_dependencies: imageDependencies(payload.content) };
});
const fixture = { schema_version: 1, content_version: 1, attachment: { filename: 'rich-fixture.png', mime: 'image/png', base64, sha256 }, cases };
writeFileSync(fileURLToPath(new URL('../contracts/rich-editor-fixtures.json', import.meta.url)), JSON.stringify(fixture, null, 2) + '\n');
console.log(JSON.stringify({ cases: cases.length, attachment_sha256: sha256 }));
