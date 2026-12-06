import { writeFileSync } from 'node:fs';
import { lifeNodePayload, achievementPayload, lifeTreeFixture } from '../contracts/life.mjs';
const clone = value => structuredClone(value);
const valid = [
  ['root', lifeNodePayload('我')],
  ['branch', lifeNodePayload('科研', 'root', { description: '计算机图形学\n中文 / English', attention: 70, order: 2 })],
  ['knowledge', lifeNodePayload('课程', 'root', { knowledge: [{ id: 'a', title: '矩阵与向量', completed: true }, { id: 'b', title: '投影', completed: false }] })],
  ['attention-zero', lifeNodePayload('健康', 'root', { attention: 0 })],
  ['attention-max', lifeNodePayload('英语', 'root', { attention: 100 })],
  ['record', achievementPayload('完成项目', { kind: 'record', achieved: true, date: '2026-12-02' })],
  ['goal', achievementPayload('比赛目标')],
  ['achieved-goal', achievementPayload('完成目标', { achieved: true, date: '2024-02-29' })],
  ['photo-record', achievementPayload('有照片的成就', { kind: 'record', achieved: true, date: '2026-12-02', photos: [{ attachment_id: 'a'.repeat(64), alt: '领奖照片' }] })]
].map(([name, payload], i) => ({ name, payload, record: { id: `fixture-${i}`, version: 1, deleted: false, updated_at: 1796212800000, ...payload } }));
const invalid = [];
function bad(name, index, change, error = 'INVALID_PAYLOAD') { const payload = clone(valid[index].payload); change(payload); invalid.push({ name, payload, error }); }
bad('unknown-life-field',0,p=>p.content.extra=true);
bad('invalid-parent',0,p=>p.content.parent_id='../bad');
bad('fractional-order',0,p=>p.content.order=1.5);
bad('negative-order',0,p=>p.content.order=-1);
bad('attention-fraction',0,p=>p.content.attention=1.5);
bad('attention-out-of-range',0,p=>p.content.attention=101);
bad('duplicate-knowledge',2,p=>p.content.knowledge[1].id='a');
bad('blank-knowledge',2,p=>p.content.knowledge[0].title=' ');
bad('nonboolean-knowledge',2,p=>p.content.knowledge[0].completed=1);
bad('missing-required',0,p=>delete p.content.description);
bad('record-must-be-achieved',5,p=>p.content.achieved=false);
bad('goal-date-before-achieved',6,p=>p.content.date='2026-01-01');
bad('non-leap-date',7,p=>p.content.date='2026-02-29');
bad('zero-year',7,p=>p.content.date='0000-01-01');
bad('invalid-month-day',7,p=>p.content.date='2026-04-31');
bad('photo-hash',8,p=>p.content.photos[0].attachment_id='A'.repeat(64));
bad('duplicate-photo',8,p=>p.content.photos.push(clone(p.content.photos[0])));
bad('photo-extra',8,p=>p.content.photos[0].url='https://example.com');
bad('unknown-version',0,p=>p.content_version=2,'CONTENT_VERSION_UNSUPPORTED');
bad('unknown-type',0,p=>p.type='future_life','RECORD_TYPE_UNSUPPORTED');
writeFileSync(new URL('../contracts/life-fixtures.json', import.meta.url), JSON.stringify({ protocol_version: 3, content_version: 1, valid, invalid, tree: lifeTreeFixture() }, null, 2) + '\n');
console.log(JSON.stringify({ valid: valid.length, invalid: invalid.length, tree: 500 }));
