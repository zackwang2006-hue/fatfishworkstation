package cn.jingjing.workstation;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.List;
import java.util.UUID;

/** Action receipts must update draft state even if the following HTTP pull never runs. */
final class DraftActionChecks {
    interface Reporter { void passed(String name) throws Exception; }
    private static final String FIRST = "http://127.0.0.1:4181";
    private static final String SECOND = "http://127.0.0.1:4182";
    private static final String EPOCH = "action-receipt-history";

    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static JSONObject payload(String title, long start) throws Exception {
        JSONObject event = Schedule.emptyEvent(start);
        event.put("reminder_minutes", new JSONArray().put(0));
        event.put("description", title);
        return DraftState.object("title", title, "event", event);
    }

    private static JSONObject record(String entity, long version, JSONObject payload) throws Exception {
        return new JSONObject(payload.toString()).put("id", entity).put("version", version)
            .put("updated_at", version * 1000).put("deleted", false);
    }

    private static JSONObject page(long cursor, JSONObject... records) throws Exception {
        JSONArray changes = new JSONArray();
        long sequence = cursor - records.length + 1;
        for (JSONObject record : records) changes.put(DraftState.object(
            "cursor", sequence++, "command_id", "action-check-remote", "record", record));
        return DraftState.object("epoch", EPOCH, "cursor", cursor, "has_more", false, "changes", changes);
    }

    private static String action(LocalStore store) throws Exception {
        return store.enqueueAction("/v1/commands/earlier-action/undo", new JSONObject());
    }

    private static JSONObject undo(String command, JSONObject... records) throws Exception {
        JSONArray values = new JSONArray();
        for (JSONObject record : records) values.put(record);
        return DraftState.object("command_id", command, "status", "undone", "records", values);
    }

    private static JSONObject visible(LocalStore store, String entity) throws Exception {
        for (JSONObject record : store.records()) if (entity.equals(record.optString("id"))) return record;
        throw new AssertionError("Missing visible record " + entity);
    }

    static int run(Context context, Reporter reporter) throws Exception {
        cleanActionWithoutPull(context);
        reporter.passed("undo receipt replaces a clean draft and reminder version before any following pull");
        dirtyProtectedAndScope(context);
        reporter.passed("action receipt preserves dirty/protected inputs and never adopts another server scope");
        return 2;
    }

    private static void cleanActionWithoutPull(Context context) throws Exception {
        String database = "draft-action-clean-" + UUID.randomUUID() + ".db";
        LocalStore store = new LocalStore(context, database);
        long now = System.currentTimeMillis(), oldAt = now + 2 * 3600000L, restoredAt = now + 3 * 3600000L;
        try {
            store.bindServer(FIRST);
            JSONObject before = payload("before undo", oldAt), after = payload("restored by undo", restoredAt);
            store.applyPage(page(1, record("clean-event", 2, before)));
            DraftRepository repository = new DraftRepository(store, () -> FIRST);
            repository.open("clean-event", before);
            check(!DraftState.dirty(repository.get("clean-event")), "Expected a clean draft before undo");

            String command = action(store);
            store.actionReceipt(command, undo(command, record("clean-event", 3, after)));
            // Deliberately do not pull or call DraftRepository.reconcileAll here.
            check(store.cursor() == 1, "Action receipt must not pretend a pull cursor advanced");
            JSONObject shown = visible(store, "clean-event"), draft = repository.get("clean-event");
            check(shown.getLong("version") == 3 && shown.getString("title").equals("restored by undo"),
                "Clean draft hid the already acknowledged undo record");
            check(draft.getLong("base_version") == 3 && !DraftState.dirty(draft),
                "Draft did not atomically adopt the undo baseline");
            List<JSONObject> reminders = Schedule.reminders(store.records(), now, now + 8 * 3600000L, EPOCH);
            check(reminders.size() == 1 && reminders.get(0).getLong("version") == 3
                && reminders.get(0).getLong("target_at") == restoredAt,
                "Reminder still used the schedule from before undo");

            LocalStore reopened = new LocalStore(context, database);
            try {
                check(visible(reopened, "clean-event").getLong("version") == 3,
                    "Restart lost the action/draft transaction");
                check(reopened.draft("clean-event").getLong("base_version") == 3,
                    "Restart recovered an obsolete clean draft");
            } finally { reopened.close(); }
        } finally { store.close(); context.deleteDatabase(database); }
    }

    private static void dirtyProtectedAndScope(Context context) throws Exception {
        String database = "draft-action-input-" + UUID.randomUUID() + ".db";
        LocalStore store = new LocalStore(context, database);
        long now = System.currentTimeMillis(), at = now + 2 * 3600000L;
        try {
            store.bindServer(FIRST);
            JSONObject original = payload("displayed before undo", at);
            store.applyPage(page(2, record("dirty-event", 2, original), record("protected-event", 2, original)));
            DraftRepository repository = new DraftRepository(store, () -> FIRST);
            repository.open("dirty-event", original);
            repository.save("dirty-event", payload("local input already saved", at), false);
            JSONObject displayed = repository.open("protected-event", original);
            store.protectedInputs.add("protected-event");
            JSONObject dirtyBefore = repository.get("dirty-event");
            String command = action(store);
            store.actionReceipt(command, undo(command,
                record("dirty-event", 3, payload("remote undo dirty", at + 3600000L)),
                record("protected-event", 3, payload("remote undo protected", at + 3600000L))));

            JSONObject dirty = repository.get("dirty-event"), protectedDraft = repository.get("protected-event");
            check(DraftState.equal(dirty.getJSONObject("payload"), dirtyBefore.getJSONObject("payload")),
                "Action receipt erased a saved local revision");
            check(!dirty.isNull("conflict") && dirty.getJSONObject("conflict").getJSONObject("record").getLong("version") == 3,
                "Dirty input was not put in conflict with the acknowledged action");
            check(DraftState.equal(protectedDraft.getJSONObject("payload"), displayed.getJSONObject("payload"))
                && !protectedDraft.isNull("conflict"), "Action receipt overwrote the protected editor baseline");
            check(Schedule.reminders(store.records(), now, now + 8 * 3600000L, EPOCH).isEmpty(),
                "Conflicted local schedules still generated reminders");
            JSONObject continued = repository.saveDisplayed("protected-event", payload("input persisted after undo", at), displayed);
            check(continued.getJSONObject("payload").getString("title").equals("input persisted after undo")
                && !continued.isNull("conflict"), "Pending editor text could not be saved after the action");
            store.protectedInputs.remove("protected-event");

            // Preserve an old-scope action, switch to a clone with the same epoch,
            // then deliver the old receipt. It is history, never the new baseline.
            String oldAction = action(store);
            store.resetCache(); store.bindServer(SECOND);
            JSONObject clonePayload = payload("current clone", at + 2 * 3600000L);
            store.applyPage(page(1, record("scope-event", 2, clonePayload)));
            DraftRepository second = new DraftRepository(store, () -> SECOND);
            JSONObject cloneBefore = second.open("scope-event", clonePayload);
            try {
                store.actionReceipt(oldAction, undo(oldAction,
                    record("scope-event", 3, payload("wrong old origin", at + 3 * 3600000L))));
            } catch (Api.Failure expected) {
                if (!expected.code.equals("SYNC_RESET_REQUIRED")) throw expected;
            }
            check(visible(store, "scope-event").getLong("version") == 2
                && visible(store, "scope-event").getString("title").equals("current clone"),
                "Old-scope action receipt leaked into the current server view");
            check(DraftState.equal(second.get("scope-event"), cloneBefore),
                "Old-scope action receipt modified the new server draft");
            for (JSONObject reminder : Schedule.reminders(store.records(), now, now + 8 * 3600000L, EPOCH)) {
                if (reminder.getString("entity_id").equals("scope-event"))
                    check(reminder.getLong("version") == 2, "Wrong-scope reminder version was adopted");
            }
        } finally { store.close(); context.deleteDatabase(database); }
    }
}
