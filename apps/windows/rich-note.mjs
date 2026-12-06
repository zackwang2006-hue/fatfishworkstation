import { validatePayload } from './shared.mjs';
export const defaultMarks = () => ({bold:false,color:null,font_size:null,href:null});
export function isRichNote(value) { try { return validatePayload({...value,title:value.title?.trim() || '草稿'}).type === 'note'; } catch { return false; } }
export function richText(content) { return (content?.blocks ?? []).map(b => b.type === 'image' ? b.alt : (b.runs ?? []).map(r=>r.text).join('')).join('\n'); }
export function imageIds(content) { return [...new Set((content?.blocks ?? []).filter(b=>b.type==='image').map(b=>b.attachment_id))]; }
export function richPayload(title,content) { const payload={title,type:'note',content_version:1,content:structuredClone(content)}; validatePayload({...payload,title:title.trim() || '草稿'}); return payload; }
