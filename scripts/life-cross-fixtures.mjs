/** Deterministic complete payloads for actual native 0.4 editor exchange. */
export function rootPayload() {
  return { title: '我 · 跨端验收', type: 'life_node', content_version: 1,
    content: { parent_id: null, description: '独立合成数据', order: 0, attention: null, knowledge: [] } };
}
export function branchPayload(parentId, index) {
  return { title: index === 0 ? '课程' : '科研', type: 'life_node', content_version: 1,
    content: { parent_id: parentId, description: '由用户选择关注程度', order: index,
      attention: index === 0 ? 80 : null, knowledge: [] } };
}
export function lifeCrossPayload(index, parents, attachmentId) {
  if (index % 4 < 2) return {
    title: `人生节点同步 ${index + 1}`, type: 'life_node', content_version: 1,
    content: { parent_id: parents[Math.floor(index / 4) % parents.length],
      description: `第 ${index + 1} 轮：课程、科研与生活\n<script>只是文字</script> & English 🐋`,
      order: index * 17, attention: index % 5 === 0 ? null : (index * 7) % 101,
      knowledge: [
        { id: 'geometry', title: `几何变换 ${index + 1}`, completed: index % 2 === 0 },
        { id: 'projection', title: '透视投影：理解与复习', completed: index % 3 === 0 },
        { id: 'lighting', title: '光照 / Lighting 🐋', completed: false }
      ] }
  };
  const kind = index % 8 < 4 ? 'goal' : 'record';
  const achieved = kind === 'record' || index % 2 === 1;
  return { title: `我的成就同步 ${index + 1}`, type: 'achievement', content_version: 1,
    content: { kind, description: `由我确认的第 ${index + 1} 轮记录\n照片、日期与说明保持一致。`,
      date: achieved ? `2026-12-${String(index + 1).padStart(2, '0')}` : null, achieved,
      photos: [{ attachment_id: attachmentId, alt: `成就照片 ${index + 1} · 海蓝方格` }] } };
}
