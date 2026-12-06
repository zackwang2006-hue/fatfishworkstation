import { existsSync } from 'node:fs';
const packaged = new URL('./vendor/foundation/client/offline-queue.mjs', import.meta.url);
const root = existsSync(packaged) ? './vendor/foundation/client/' : '../../foundation/client/';
export const { OfflineQueue, AtomicJsonStorage } = await import(new URL(root + 'offline-queue.mjs', import.meta.url));
export const { ServerCache } = await import(new URL(root + 'server-cache.mjs', import.meta.url));
export const { validateEvent, expandEvents, planReminders } = await import(new URL(root + '../contracts/event.mjs', import.meta.url));
export const { validatePayload, validateRecord, payloadFromRecord, recordType, ContractError } = await import(new URL(root + '../contracts/record.mjs', import.meta.url));
export const { createDraft, editDraft, prepareDraft, adoptInflightDraft, ackDraft, reconcileDraft, resolveDraft, copyDraft, validateDraft, isDirty, isPlainNote, plainNotePayload, plainNoteText } = await import(new URL(root + '../contracts/draft.mjs', import.meta.url));

export const { validateBillRawRow, billAccountPayload, billEntryPayload, billReport } = await import(new URL(root + '../contracts/bill.mjs', import.meta.url));

export const { validateChatEntity, ChatValidationError } = await import(new URL(root + '../contracts/chat.mjs', import.meta.url));
export const { validateAgentEntity, validateAgentResult, validateAgentMutation, AGENT_LIMITS } = await import(new URL(root + '../contracts/agent.mjs', import.meta.url));
export const { validateMemoryEntity, validateMemorySource, validateMemoryMutation, validateMemoryReceipt, MEMORY_KINDS, MEMORY_LIMITS, MEMORY_FENCE_NOTICE } = await import(new URL(root + '../contracts/memory.mjs', import.meta.url));
export const { validateVoiceTask, validateVoiceProvider, validateVoiceReceipt, validateVoiceMutation, voiceExact, voiceText, voiceId, VOICE_LIMITS, VOICE_TERMINAL } = await import(new URL(root + '../contracts/voice.mjs', import.meta.url));
