// Rebuild deterministic, language-independent protocol examples for JS and Java consumers.
import { writeFileSync } from 'node:fs';
const run = (text, marks = {}) => ({ text, marks: { bold: false, color: null, font_size: null, href: null, ...marks } });
const sha = 'a'.repeat(64);
const event = {
  start_at: 1796086800000, end_at: 1796090400000, timezone: 'Asia/Shanghai', all_day: false,
  description: '原始提醒顺序必须保留', location: '', source_url: '', completed: false,
  reminder_minutes: [60, 1440], checkpoints: [], recurrence: null, exceptions: []
};
const rich = { title: '完整随手记', type: 'note', content_version: 1, content: { blocks: [
  { id: 'p1', type: 'paragraph', runs: [run('鲸鲸与狗修金 🌊', { bold: true, color: '#cC77FF', font_size: 18 }), run('链接', { href: 'https://example.com/path?q=1#here' })] },
  { id: 'h1', type: 'heading', level: 2, runs: [run('标题')] },
  { id: 'q1', type: 'quote', runs: [run('<script>只是文本</script>')] },
  { id: 'b1', type: 'list_item', style: 'bullet', indent: 0, runs: [run('无序项')] },
  { id: 'o1', type: 'list_item', style: 'ordered', indent: 2, runs: [run('有序项')] },
  { id: 'i1', type: 'image', attachment_id: sha, alt: '参考图片' }
] } };
const copy = value => JSON.parse(JSON.stringify(value));
const valid = [
  ['legacy-basic', { title: '旧记录' }], ['legacy-event-order', { title: '旧日程', event }],
  ['note-empty', { title: '空白便笺', type: 'note', content_version: 1, content: { blocks: [] } }],
  ['note-rich-all-blocks', rich],
  ['relation-record', { title: '资料引用', type: 'relation', content_version: 1, content: { source_id: 'note-source', target: { kind: 'record', id: 'event-target' }, relation: 'reference' } }],
  ['relation-attachment', { title: '文件引用', type: 'relation', content_version: 1, content: { source_id: 'note-source', target: { kind: 'attachment', id: sha }, relation: 'reference' } }],
  ...[
    ['url-chinese', 'https://例子.测试/鲸鲸?q=中文'],
    ['url-bracket-path', 'https://example.com/a[1]'],
    ['url-literal-percent-path', 'https://example.com/%zz'],
    ['url-empty-credentials', 'https://@example.com/'],
    ['url-empty-colon-credentials', 'https://:@example.com/'],
    ['url-short-ipv4', 'http://127.1/'],
    ['url-hex-ipv4', 'http://0x7f.1/'],
    ['url-ipv6', 'https://[::1]:443/path']
  ].map(([name, href]) => [name, { title: '链接样例', type: 'note', content_version: 1, content: { blocks: [{id:'p',type:'paragraph',runs:[run('链接',{href})]}] } }])
].map(([name, payload], index) => ({ name, payload, record: { id: `fixture-${index}`, version: 1, ...copy(payload), deleted: false, updated_at: 1796086800000 } }));
const invalid = [];
function bad(name, mutate, error = 'INVALID_PAYLOAD') { const payload = copy(rich); mutate(payload); invalid.push({ name, payload, error }); }
bad('unknown-type', p => p.type = 'future', 'RECORD_TYPE_UNSUPPORTED');
bad('unknown-content-version', p => p.content_version = 2, 'CONTENT_VERSION_UNSUPPORTED');
bad('missing-version', p => delete p.content_version, 'CONTENT_VERSION_UNSUPPORTED');
bad('typed-with-event', p => p.event = event);
bad('unknown-field', p => p.html = '<b>x</b>');
bad('duplicate-block-id', p => p.content.blocks[1].id = 'p1');
bad('unknown-block-type', p => p.content.blocks[0].type = 'raw_html');
bad('unknown-block-html', p => p.content.blocks[0].html = '<b>x</b>');
bad('missing-mark', p => delete p.content.blocks[0].runs[0].marks.color);
bad('invalid-font-size', p => p.content.blocks[0].runs[0].marks.font_size = 17);
bad('unsafe-color', p => p.content.blocks[0].runs[0].marks.color = 'url(x)');
bad('javascript-link', p => p.content.blocks[0].runs[0].marks.href = 'javascript:alert(1)');
bad('credential-link', p => p.content.blocks[0].runs[0].marks.href = 'https://u:p@example.com');
bad('whitespace-link', p => p.content.blocks[0].runs[0].marks.href = ' https://example.com');
bad('backslash-link', p => p.content.blocks[0].runs[0].marks.href = 'https://example.com\\path');
bad('bad-image-sha', p => p.content.blocks[5].attachment_id = 'A'.repeat(64));
bad('missing-title', p => delete p.title);
bad('empty-title', p => p.title = ' ');
bad('unicode-empty-title', p => p.title = '\u3000\ufeff');
bad('invalid-port-link', p => p.content.blocks[0].runs[0].marks.href = 'https://example.com:65536/');
bad('invalid-ipv4-link', p => p.content.blocks[0].runs[0].marks.href = 'http://999.1/');
bad('invalid-ipv4-octet', p => p.content.blocks[0].runs[0].marks.href = 'http://1.2.3.999/');
const invalid_records = invalid.map(({name, payload, error}) => ({name, record: {id: 'invalid-fixture', version: 1, ...payload, deleted: false, updated_at: 1796086800000}, error: ['CONTENT_VERSION_UNSUPPORTED','RECORD_TYPE_UNSUPPORTED'].includes(error) ? error : 'INVALID_SERVER_RECORD'}));
invalid_records.push({name:'unknown-server-field',record:{...copy(valid[0].record), future:{nested:true}},error:'INVALID_SERVER_RECORD'});
const delete_payloads = [{ name: 'empty-delete', payload: {} }, { name: 'legacy-empty-title-delete', payload: { title: '' } }, { name: 'legacy-delete-retains-original', payload: { title: '历史删除', event } }];
writeFileSync(new URL('record-fixtures.json', import.meta.url), JSON.stringify({ fixture_version: 1, valid, invalid, invalid_records, delete_payloads }, null, 2) + '\n');
