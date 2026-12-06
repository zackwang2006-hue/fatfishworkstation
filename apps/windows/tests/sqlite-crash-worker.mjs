import { LocalDatabase } from '../local-database.mjs';
import { OfflineQueue } from '../shared.mjs';
const database = await LocalDatabase.open({ directory: process.argv[2] });
const queue = await OfflineQueue.open({ storage: database.adapter('queue') });
await queue.enqueue({ command_id: 'crash-command', entity_id: 'record', epoch: 'epoch', base_version: 0, action: 'create', payload: { title: 'Survived crash' } });
process.exit(91);
