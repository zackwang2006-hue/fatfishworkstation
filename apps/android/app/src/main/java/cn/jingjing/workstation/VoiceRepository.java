package cn.jingjing.workstation;

import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.List;

/** Dedicated voice namespace in existing metadata; it never enters chat's change feed or request queue. */
final class VoiceRepository {
    final LocalStore store;
    private final ChatRepository metadata;
    VoiceRepository(LocalStore store) { this.store = store; metadata = new ChatRepository(store); }
    String meta(String scope, String epoch, String name, String fallback) { return metadata.meta(scope, epoch, "voice:" + name, fallback); }
    void setMeta(String scope, String epoch, String name, String value) { metadata.setMeta(scope, epoch, "voice:" + name, value); }
    JSONObject session(String scope, String epoch, String device, String id) throws Exception {
        String json = meta(scope, epoch, "session:" + device + ":" + id, "");
        return json.isEmpty() ? null : new JSONObject(json);
    }
    void save(String scope, String epoch, String device, JSONObject session) throws Exception {
        if (device.isEmpty() || !device.equals(session.getString("device_id")) || !scope.equals(session.getString("scope")) || !epoch.equals(session.getString("epoch")))
            throw new IllegalStateException("语音草稿来源不一致，未改写原内容。");
        setMeta(scope, epoch, "session:" + device + ":" + session.getString("id"), session.toString());
    }
    JSONObject active(String scope, String epoch, String device, String conversation) throws Exception {
        String id = meta(scope, epoch, "active:" + device + ":" + conversation, "");
        return id.isEmpty() ? null : session(scope, epoch, device, id);
    }
    void activate(String scope, String epoch, String device, JSONObject session) throws Exception {
        synchronized (store) {
            SQLiteDatabase db = store.getWritableDatabase();
            db.beginTransaction();
            try { save(scope, epoch, device, session); setMeta(scope, epoch, "active:" + device + ":" + session.getString("conversation_id"), session.getString("id")); db.setTransactionSuccessful(); }
            finally { db.endTransaction(); }
        }
    }
    List<JSONObject> sessions(String scope, String epoch, String device) throws Exception {
        String prefix = "voice:session:" + device + ":";
        synchronized (store) {
            List<JSONObject> result = new ArrayList<>();
            try (Cursor rows = store.getReadableDatabase().rawQuery("SELECT value FROM chat_meta WHERE scope=? AND epoch=? AND substr(name,1,length(?))=? ORDER BY rowid DESC", new String[]{scope, epoch, prefix, prefix})) {
                while (rows.moveToNext()) result.add(new JSONObject(rows.getString(0)));
            }
            return result;
        }
    }
    /** Both the original compose message ID and the voice applied marker commit together. */
    JSONObject apply(String scope, String epoch, String device, String id, String credential) throws Exception {
        synchronized (store) {
            SQLiteDatabase db = store.getWritableDatabase();
            db.beginTransaction();
            try {
                JSONObject session = session(scope, epoch, device, id);
                if (session == null || !credential.equals(session.getString("credential_sha256"))) throw new IllegalStateException("语音来源身份已变化，原文字仍保留。");
                if (session.optBoolean("applied")) { db.setTransactionSuccessful(); return session; }
                if (!session.getString("state").equals("completed") || session.optBoolean("cancelled")) throw new IllegalStateException("转写尚未完整完成，不能填入聊天。");
                String text = session.getString("text");
                if(text.getBytes(java.nio.charset.StandardCharsets.UTF_8).length>16384)throw new IllegalStateException("完整转写超过聊天 16 KiB 上限，原文已保存在本机，暂不能填入。请缩短文字后重新核对。");
                ChatProtocol.text(session, "text", 16384);
                if (text.isBlank()) throw new IllegalStateException("请先检查转写文字，不能填入空内容。");
                String conversation = session.getString("conversation_id");
                JSONObject base = session.getJSONObject("base_draft"), current = metadata.draft(scope, epoch, "compose:" + conversation);
                if (current == null || !DraftState.equal(base, current)) throw new IllegalStateException("原聊天草稿已改变；文字和附件都已保留，请先重新核对当前草稿。");
                JSONObject filled = DraftState.copy(base);
                filled.put("text", combine(base.getString("text"), text));
                if(filled.getString("text").getBytes(java.nio.charset.StandardCharsets.UTF_8).length>16384)throw new IllegalStateException("合并后的文字超过聊天 16 KiB 上限，原草稿和转写均已完整保留，暂不能填入。请缩短文字后重新核对。");
                ChatProtocol.text(filled, "text", 16384);
                metadata.saveDraft(scope, epoch, "compose:" + conversation, filled);
                session.put("applied", true).put("applied_message_id", filled.getString("message_id")).put("applied_text", filled.getString("text"));
                save(scope, epoch, device, session);
                db.setTransactionSuccessful();
                return session;
            } finally { db.endTransaction(); }
        }
    }
    static String combine(String original, String transcript) { return original.isEmpty() ? transcript : original + "\n" + transcript; }
}
