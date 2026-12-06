import { validatePayload } from './record.mjs';

export const lifeNodePayload = (title, parent_id = null, values = {}) => validatePayload({
  title, type: 'life_node', content_version: 1,
  content: { parent_id, description: '', order: 0, attention: null, knowledge: [], ...values }
});
export const achievementPayload = (title, values = {}) => validatePayload({
  title, type: 'achievement', content_version: 1,
  content: { kind: 'goal', description: '', date: null, achieved: false, photos: [], ...values }
});

/** Deterministic acceptance data: 500 nodes, an eight-level path, then branches. */
export function lifeTreeFixture(count = 500) {
  if (!Number.isInteger(count) || count < 8 || count > 10000) throw Error('INVALID_FIXTURE_COUNT');
  return Array.from({ length: count }, (_, index) => ({
    id: `life-${String(index).padStart(4, '0')}`,
    payload: lifeNodePayload(index === 0 ? '我' : `节点 ${index}`, index === 0 ? null : `life-${String(index < 8 ? index - 1 : Math.floor((index - 8) / 100)).padStart(4, '0')}`, {
      order: index, attention: index % 7 === 0 ? null : index % 101,
      description: `合成节点 ${index} · 中文与 English`,
      knowledge: index % 3 === 0 ? [{ id: `knowledge-${index}`, title: `知识项 ${index}`, completed: index % 2 === 0 }] : []
    })
  }));
}
