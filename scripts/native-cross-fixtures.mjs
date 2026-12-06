/** Synthetic, deterministic rich content used only by the native integration harness. */
import { deflateSync } from 'node:zlib';

const crc32 = bytes => {
  let crc = 0xffffffff;
  for (const value of bytes) {
    crc ^= value;
    for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
  }
  return (crc ^ 0xffffffff) >>> 0;
};
const chunk = (type, bytes) => {
  const label = Buffer.from(type), size = Buffer.alloc(4), checksum = Buffer.alloc(4);
  size.writeUInt32BE(bytes.length); checksum.writeUInt32BE(crc32(Buffer.concat([label, bytes])));
  return Buffer.concat([size, label, bytes, checksum]);
};
export function fixturePng(seed = 0) {
  const width = 48, height = 48, header = Buffer.alloc(13), rows = Buffer.alloc(height * (1 + width * 3));
  header.writeUInt32BE(width, 0); header.writeUInt32BE(height, 4); header[8] = 8; header[9] = 2;
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const index = y * (1 + width * 3) + 1 + x * 3, light = (Math.floor(x / 8) + Math.floor(y / 8)) % 2;
    rows[index] = 35 + seed * 55; rows[index + 1] = light ? 190 : 100; rows[index + 2] = light ? 255 : 190;
  }
  return Buffer.concat([Buffer.from('89504e470d0a1a0a', 'hex'), chunk('IHDR', header), chunk('IDAT', deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}
export function richCrossContent(index, attachmentId) {
  const sizes = [12, 14, 16, 18, 20, 24, 32];
  const run = (text, marks = {}) => ({ text, marks: { bold: false, color: null, font_size: null, href: null, ...marks } });
  return { blocks: [
    { id: 'heading', type: 'heading', level: index % 3 + 1, runs: [run(`第 ${index + 1} 轮 · 鲸鲸 🌊`, { bold: true, color: '#3366CC', font_size: sizes[index % sizes.length] })] },
    { id: 'body', type: 'paragraph', runs: [run('中文和 English\n多段格式保持一致。'), run(`彩色修订 ${index}`, { color: '#d23C70', font_size: sizes[(index + 1) % sizes.length] }), run('查看来源', { href: 'https://example.com/learning?round=' + index, bold: true })] },
    { id: 'quote', type: 'quote', runs: [run('<script>alert("只是文字")</script> & 引言', { color: '#666666' })] },
    { id: 'bullet', type: 'list_item', style: 'bullet', indent: index % 7, runs: [run('第一条任务 🐋')] },
    { id: 'ordered', type: 'list_item', style: 'ordered', indent: (index + 1) % 7, runs: [run('第二条任务', { font_size: 20 })] },
    { id: 'empty', type: 'paragraph', runs: [] },
    { id: 'picture', type: 'image', attachment_id: attachmentId, alt: `离线图片 ${index + 1} · 海蓝方格` },
  ] };
}
