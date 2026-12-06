package cn.jingjing.workstation;

import android.app.Instrumentation;
import android.content.Context;
import android.os.Bundle;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.UUID;

/** Dependency-free device tests. Uses a unique database, never the user's database. */
public final class FoundationInstrumentation extends VoiceInstrumentation {
    private int passed;
    private Bundle arguments;
    private interface Check { void run() throws Exception; }
    protected void check(boolean condition, String message) { if (!condition) throw new AssertionError(message); }
    private void test(String name, Check check) throws Exception {
        check.run(); passed++; Bundle report = new Bundle(); report.putString("stream", "PASS " + name + "\n"); sendStatus(0, report);
    }
    private JSONObject record(String id, long version, String title, boolean deleted) throws Exception { return new JSONObject().put("id", id).put("version", version).put("title", title).put("deleted", deleted).put("updated_at", 1000); }
    private JSONObject page(String epoch, long cursor, JSONObject... changes) throws Exception { JSONArray items = new JSONArray(); for (JSONObject change : changes) items.put(change); return new JSONObject().put("epoch", epoch).put("cursor", cursor).put("has_more", false).put("changes", items); }
    private JSONObject change(long cursor, JSONObject record) throws Exception { return new JSONObject().put("cursor", cursor).put("command_id", "server-" + cursor).put("record", record); }
    @Override public void onCreate(Bundle arguments) { this.arguments = arguments; super.onCreate(arguments); }
    @Override public void onStart() {
        if(arguments!=null&&arguments.getString("suite","").equals("query")){QueryChecks.execute(this);return;}
        if(arguments!=null&&arguments.getString("suite","").startsWith("scale_")){ScaleChecks.execute(this,arguments);return;}
        if(arguments!=null&&arguments.getString("suite", "").equals("business")){try{finish(-1,new BusinessChecks(this).run());}catch(Throwable e){Bundle result=new Bundle();result.putString("stream","FAIL business "+android.util.Log.getStackTraceString(e));finish(0,result);}return;}
        if(arguments!=null&&arguments.getString("suite", "").equals("workspace")){try{finish(-1,new WorkspaceChecks(this).run());}catch(Throwable e){Bundle result=new Bundle();result.putString("stream","FAIL workspace "+android.util.Log.getStackTraceString(e));finish(0,result);}return;}

        if(arguments!=null&&arguments.getString("suite", "").equals("shell")){try{finish(-1,new ShellChecks(this).run(arguments));}catch(Throwable e){Bundle result=new Bundle();result.putString("stream","FAIL shell "+android.util.Log.getStackTraceString(e));finish(0,result);}return;}

        if(arguments!=null&&arguments.getString("suite", "").equals("companion")){try{finish(-1,new CompanionChecks(this).run());}catch(Throwable e){Bundle result=new Bundle();result.putString("stream","FAIL companion "+android.util.Log.getStackTraceString(e));finish(0,result);}return;}
        if (arguments != null && (arguments.getString("suite", "").startsWith("voice") || arguments.getString("suite", "").startsWith("integration") || arguments.getString("suite", "").startsWith("memory") || arguments.getString("suite", "").startsWith("agent") || arguments.getString("suite", "").startsWith("chat") || arguments.getString("suite", "").startsWith("schedule") || arguments.getString("suite", "").startsWith("protocol") || arguments.getString("suite", "").startsWith("draft") || arguments.getString("suite", "").startsWith("life") || arguments.getString("suite", "").startsWith("billing"))) { super.onStart(); return; }
        Context context = getTargetContext(); String name = "test-" + UUID.randomUUID() + ".db"; LocalStore store = new LocalStore(context, name); Bundle output = new Bundle();
        try {
            test("first offline write requires an established epoch", () -> { try { store.enqueueWrite("create", "a", 0, "first"); throw new AssertionError("unexpected write"); } catch (IllegalStateException expected) {} });
            store.applyPage(page("epoch-a", 0));
            final String created = store.enqueueWrite("create", "a", 0, "offline title");
            test("a second dependent offline edit is rejected even after reopening", () -> {
                LocalStore reopened = new LocalStore(context, name);
                try { try { reopened.enqueueWrite("update", "a", 1, "must not bypass first edit"); throw new AssertionError("dependent command queued"); } catch (IllegalStateException expected) {} check(reopened.outbox(false).size() == 1, "dependent command survived"); }
                finally { reopened.close(); }
            });
            test("pending command and overlay survive closing/reopening SQLite", () -> {
                LocalStore reopened = new LocalStore(context, name); try { check(reopened.outbox(false).size() == 1, "pending lost"); check(reopened.records().get(0).getString("title").equals("offline title"), "overlay lost"); } finally { reopened.close(); }
            });
            test("unacknowledged attempted send cannot be discarded", () -> {
                store.sending(created); store.recoverSending();
                try { store.cancel(created); throw new AssertionError("discarded uncertain send"); } catch (IllegalStateException expected) {}
                check(store.outbox(false).get(0).getString("state").equals("pending"), "not retryable");
            });
            store.receipt(created, new JSONObject().put("command_id", created).put("status", "completed"));
            store.applyPage(page("epoch-a", 1, change(1, record("a", 1, "offline title", false))));
            test("acknowledgement exposes pulled snapshot", () -> { check(store.records().get(0).getLong("version") == 1, "wrong version"); check(store.outbox(false).isEmpty(), "acked still pending"); });
            test("bad page rolls back records and cursor atomically", () -> {
                try { store.applyPage(page("epoch-a", 3, change(2, record("b", 1, "should rollback", false)), change(3, record("a", 1, "regression", false)))); throw new AssertionError("invalid page applied"); }
                catch (Api.Failure expected) {}
                check(store.cursor() == 1 && store.records().size() == 1, "partial page leaked");
            });
            test("SQLite ignored insert cannot advance the sync cursor", () -> {
                store.getWritableDatabase().execSQL("CREATE TRIGGER test_ignore BEFORE INSERT ON records WHEN NEW.id='ignored' BEGIN SELECT RAISE(IGNORE); END");
                try { try { store.applyPage(page("epoch-a", 2, change(2, record("ignored", 1, "not stored", false)))); throw new AssertionError("ignored insert accepted"); } catch (android.database.sqlite.SQLiteException expected) {} check(store.cursor() == 1 && store.epoch().equals("epoch-a"), "cursor advanced after missing record"); }
                finally { store.getWritableDatabase().execSQL("DROP TRIGGER test_ignore"); }
            });
            test("restored epoch never silently replaces current history", () -> {
                try { store.applyPage(page("epoch-b", 0)); throw new AssertionError("epoch accepted"); } catch (Api.Failure expected) { check(expected.code.equals("SYNC_RESET_REQUIRED"), "wrong rejection"); }
                check(store.epoch().equals("epoch-a") && store.cursor() == 1, "history mutated");
            });
            final String update = store.enqueueWrite("update", "a", 1, "my conflicting edit");
            test("conflict retains original command and server receipt", () -> {
                store.receipt(update, new JSONObject().put("command_id", update).put("status", "conflict").put("error", "VERSION_CONFLICT").put("details", new JSONObject().put("current", record("a", 2, "server edit", false))));
                JSONObject row = store.outbox(false).get(0); check(row.getString("state").equals("conflict"), "missing conflict"); check(row.getJSONObject("body").getJSONObject("payload").getString("title").equals("my conflicting edit"), "original lost"); check(row.getJSONObject("receipt").has("details"), "server side lost");
            });
            test("unresolved conflict prevents silent second edit", () -> { try { store.enqueueWrite("update", "a", 1, "overwrite"); throw new AssertionError("conflict overwritten"); } catch (IllegalStateException expected) {} });
            store.cancel(update);
            store.applyPage(page("epoch-a", 2, change(2, record("a", 2, "server edit", false))));
            final String pending = store.enqueueWrite("create", "c", 0, "keep after reset");
            test("explicit reset keeps all commands with original epoch", () -> { store.resetCache(); check(store.cursor() == 0 && store.epoch().isEmpty(), "reset failed"); JSONObject row = store.outbox(false).get(0); check(row.getString("command_id").equals(pending) && row.getJSONObject("body").getString("epoch").equals("epoch-a"), "command retagged"); });
            store.applyPage(page("epoch-b", 1, change(1, record("a", 4, "deleted", true))));
            test("delete tombstone is retained without showing a live record", () -> { check(store.records().stream().noneMatch(r -> r.optString("id").equals("a")), "deleted shown"); check(store.cursor() == 1, "cursor wrong"); });
            test("100 offline commands survive database reopen", () -> {
                for (int i = 0; i < 100; i++) store.enqueueWrite("create", "bulk-" + i, 0, "offline " + i);
                LocalStore reopened = new LocalStore(context, name); try { check(reopened.outbox(false).size() == 101, "offline commands lost"); } finally { reopened.close(); }
            });
            test("server URL parser rejects embedded credentials and paths", () -> {
                check(Api.validateUrl("http://127.0.0.1:4180/").equals("http://127.0.0.1:4180"), "normal URL rejected");
                for (String value : new String[]{"http://user:secret@localhost", "http://localhost/path", "file:///data"}) { try { Api.validateUrl(value); throw new AssertionError("unsafe URL accepted"); } catch (IllegalArgumentException expected) {} }
            });
            final String secretNamespace = "test-" + UUID.randomUUID();
            test("device token is encrypted by Android Keystore and survives a new settings instance", () -> {
                SecureSettings settings = new SecureSettings(context, secretNamespace); String secret = "synthetic-token-" + UUID.randomUUID(); settings.token(secret);
                check(new SecureSettings(context, secretNamespace).token().equals(secret), "token roundtrip failed");
                String ciphertext = context.getSharedPreferences("secure-settings." + secretNamespace, Context.MODE_PRIVATE).getString("token", ""); check(!ciphertext.contains(secret) && !ciphertext.isEmpty(), "plaintext token stored");
                java.security.KeyStore keys = java.security.KeyStore.getInstance("AndroidKeyStore"); keys.load(null); keys.deleteEntry("jingjing." + secretNamespace); context.deleteSharedPreferences("secure-settings." + secretNamespace);
            });
            java.io.File attachmentDirectory = new java.io.File(context.getCacheDir(), "test-attachments-" + UUID.randomUUID());
            AttachmentCache attachments = new AttachmentCache(context, attachmentDirectory);
            byte[] sample = "%PDF-1.4\nSynthetic Android test\n%%EOF".getBytes(java.nio.charset.StandardCharsets.UTF_8);
            JSONObject cached = attachments.ingestTest(new java.io.ByteArrayInputStream(sample), null, sample.length);
            test("attachment bytes and metadata survive reopen and verify offline", () -> { AttachmentCache reopened = new AttachmentCache(context, attachmentDirectory); check(reopened.items().length() == 1 && reopened.verify(cached.getString("id"), sample.length), "cache not durable"); });
            test("checksum mismatch never publishes a completed attachment", () -> {
                try { attachments.ingestTest(new java.io.ByteArrayInputStream(sample), "0".repeat(64), sample.length); throw new AssertionError("bad checksum accepted"); } catch (Api.Failure expected) { check(expected.code.equals("ATTACHMENT_CHECKSUM_MISMATCH"), "wrong checksum rejection"); }
                check(attachments.items().length() == 1 && !attachments.file("0".repeat(64)).exists(), "invalid file published");
            });
            test("interrupted attachment stream leaves no complete file or metadata", () -> {
                java.io.InputStream broken = new java.io.InputStream() { int count; public int read() throws java.io.IOException { if (++count > 10) throw new java.io.IOException("synthetic interruption"); return 1; } };
                try { attachments.ingestTest(broken, null, -1); throw new AssertionError("interrupted stream accepted"); } catch (java.io.IOException expected) {}
                check(attachments.items().length() == 1, "partial metadata leaked");
            });
            test("remote incomplete metadata never disables a complete local file", () -> {
                JSONObject incomplete = new JSONObject(cached.toString()).put("status", "incomplete").put("size", JSONObject.NULL); attachments.mergeRemote(incomplete, "restored-epoch");
                check(attachments.cached(attachments.item(cached.getString("id"))), "local complete metadata lost");
            });
            test("explicitly selecting an old attachment for a new epoch creates a fresh pending upload", () -> {
                JSONObject complete = new JSONObject(cached.toString()).put("status", "complete"); attachments.mergeRemote(complete, "old-epoch");
                JSONObject staged = attachments.stageTest(new java.io.ByteArrayInputStream(sample), "new-epoch"); check(staged.getString("upload_epoch").equals("new-epoch") && staged.getString("upload_state").equals("pending"), "old server completion incorrectly reused");
            });
            if (arguments != null && arguments.containsKey("token")) {
                Api api = new Api(arguments.getString("url"), arguments.getString("token"));
                store.resetCache(); SyncEngine.pullPages(api,store);
                String entity = "android-" + UUID.randomUUID(), id = store.enqueueWrite("create", entity, 0, "Android HTTP test");
                JSONObject command = store.outbox(false).stream().filter(r -> r.optString("command_id").equals(id)).findFirst().get().getJSONObject("body");
                test("Android HTTP pushes once and idempotently repeats the command", () -> {
                    JSONObject first = api.call("/v1/sync/push", new JSONObject().put("commands", new JSONArray().put(command)));
                    JSONObject repeat = api.call("/v1/sync/push", new JSONObject().put("commands", new JSONArray().put(command)));
                    check(first.getJSONArray("results").getJSONObject(0).getString("status").equals("completed"), "push failed");
                    check(repeat.getJSONArray("results").getJSONObject(0).getJSONObject("record").getLong("version") == 1, "duplicate write");
                    store.receipt(id, first.getJSONArray("results").getJSONObject(0));
                });
                test("Android pulls the HTTP result into durable SQLite", () -> {
                    SyncEngine.pullPages(api,store);
                    LocalStore reopened = new LocalStore(context, name); try { check(reopened.records().stream().anyMatch(r -> r.optString("id").equals(entity) && r.optLong("version") == 1), "server result absent"); } finally { reopened.close(); }
                });
                test("Android HTTP undo creates a new tombstone version", () -> {
                    JSONObject result = api.call("/v1/commands/" + id + "/undo", new JSONObject().put("command_id", UUID.randomUUID().toString()).put("epoch", store.epoch()));
                    check(result.getString("status").equals("undone"), "undo failed");
                    SyncEngine.pullPages(api,store);
                    check(store.records().stream().noneMatch(r -> r.optString("id").equals(entity)), "undo not reflected");
                });
                test("Android HTTP uploads then verifies a full downloaded attachment", () -> {
                    JSONObject result = api.upload(attachments.file(cached.getString("id")), cached, store.epoch());
                    check(result.getString("status").equals("complete"), "attachment upload failed");
                    java.io.File downloadDirectory = new java.io.File(context.getCacheDir(), "test-download-" + UUID.randomUUID()); AttachmentCache downloads = new AttachmentCache(context, downloadDirectory);
                    downloads.download(api, result); check(downloads.verify(result.getString("id"), sample.length), "download checksum wrong");
                    for (java.io.File file : downloadDirectory.listFiles()) file.delete(); downloadDirectory.delete();
                });
            }
            for (java.io.File file : attachmentDirectory.listFiles()) file.delete(); attachmentDirectory.delete();
            output.putString("stream", "PASS " + passed + " Android SQLite/protocol tests\n"); finish(ActivityResult.OK, output);
        } catch (Throwable error) { output.putString("stream", "FAIL after " + passed + " tests: " + error.getClass().getSimpleName() + ": " + error.getMessage() + "\n"); finish(ActivityResult.FAIL, output); }
        finally { store.close(); context.deleteDatabase(name); }
    }
    private static final class ActivityResult { static final int OK = -1, FAIL = 0; }
}
