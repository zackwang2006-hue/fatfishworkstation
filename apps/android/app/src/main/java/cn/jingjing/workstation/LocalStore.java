package cn.jingjing.workstation;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.UUID;

/** Server snapshot and original outgoing commands are stored separately. */
final class LocalStore extends SQLiteOpenHelper {
    private volatile String publishedEpoch="";
    String epochSnapshot(){return publishedEpoch;}
    final java.util.Set<String> protectedInputs=java.util.concurrent.ConcurrentHashMap.newKeySet();
    LocalStore(Context context) {
        this(context, "jingjing-foundation.db");
    }
    LocalStore(Context context, String databaseName) {
        super(context, databaseName, null, 9);
        StartupTrace.mark("database_open_start");setWriteAheadLoggingEnabled(true);
        getWritableDatabase().execSQL("UPDATE outbox SET state='pending' WHERE state='syncing'");
        getWritableDatabase().execSQL("CREATE INDEX IF NOT EXISTS records_by_domain_date ON records(COALESCE(json_extract(record_json,'$.type'),CASE WHEN json_type(record_json,'$.event')='object' THEN 'event' ELSE 'basic' END),json_extract(record_json,'$.content.currency'),json_extract(record_json,'$.content.date') DESC,id)");getWritableDatabase().execSQL("CREATE INDEX IF NOT EXISTS records_bill_cover ON records(COALESCE(json_extract(record_json,'$.type'),CASE WHEN json_type(record_json,'$.event')='object' THEN 'event' ELSE 'basic' END),json_extract(record_json,'$.content.currency'),json_extract(record_json,'$.content.date') DESC,id,COALESCE(json_extract(record_json,'$.deleted'),0),json_extract(record_json,'$.content.kind'),json_extract(record_json,'$.content.amount_minor'),json_extract(record_json,'$.content.category'))");getWritableDatabase().execSQL("CREATE INDEX IF NOT EXISTS drafts_by_domain_type ON drafts(COALESCE(json_extract(draft_json,'$.payload.type'),CASE WHEN json_type(draft_json,'$.payload.event')='object' THEN 'event' ELSE 'basic' END))");publishedEpoch=epoch();StartupTrace.mark("database_open_end");
    }
    @Override public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE metadata(name TEXT PRIMARY KEY,value TEXT NOT NULL)");
        db.execSQL("CREATE TABLE records(id TEXT PRIMARY KEY,version INTEGER NOT NULL,title TEXT NOT NULL,deleted INTEGER NOT NULL,updated_at INTEGER NOT NULL,record_json TEXT)");
        db.execSQL("CREATE TABLE outbox(command_id TEXT PRIMARY KEY,entity_id TEXT,kind TEXT NOT NULL,path TEXT NOT NULL,body TEXT NOT NULL,state TEXT NOT NULL,receipt TEXT,error TEXT,created_at INTEGER NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,server_scope TEXT NOT NULL DEFAULT '')");
        setMeta(db, "record_protocol", "4");
        createDrafts(db); createBillingCache(db); ChatRepository.createTables(db); AgentRepository.createTables(db); MemoryRepository.createTables(db);
    }
    @Override public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
        if (oldVersion < 1 || oldVersion > 8 || newVersion != 9) throw new IllegalStateException("不支持的数据版本升级，原数据库已保留");
        ChatRepository.createTables(db); AgentRepository.createTables(db); MemoryRepository.createTables(db);
        if (oldVersion >= 4) { setMeta(db, "record_protocol", "4"); createBillingCache(db); return; }
        if (oldVersion == 1) db.execSQL("ALTER TABLE records ADD COLUMN record_json TEXT");
        // SQLiteOpenHelper wraps this with user_version in one transaction; original queue bytes stay intact.
boolean hasScope=false;try(Cursor columns=db.rawQuery("PRAGMA table_info(outbox)",null)){while(columns.moveToNext())if(columns.getString(1).equals("server_scope"))hasScope=true;}
        if(!hasScope){db.execSQL("ALTER TABLE outbox ADD COLUMN server_scope TEXT NOT NULL DEFAULT ''");
        db.execSQL("UPDATE outbox SET server_scope=COALESCE((SELECT value FROM metadata WHERE name='server'),'')");}
        setMeta(db, "record_protocol", "4");
        createDrafts(db); createBillingCache(db);
    }
    private void createBillingCache(SQLiteDatabase db){db.execSQL("CREATE TABLE IF NOT EXISTS billing_cache(scope TEXT NOT NULL,epoch TEXT NOT NULL,cache_key TEXT NOT NULL,value TEXT NOT NULL,updated_at INTEGER NOT NULL,PRIMARY KEY(scope,epoch,cache_key))");db.execSQL("CREATE TABLE IF NOT EXISTS bill_result_records(command_id TEXT NOT NULL,record_id TEXT NOT NULL,record_json TEXT NOT NULL,PRIMARY KEY(command_id,record_id))");}
    private void createDrafts(SQLiteDatabase db){db.execSQL("CREATE TABLE IF NOT EXISTS drafts(entity_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,updated_at INTEGER NOT NULL,draft_json TEXT NOT NULL)");}
    synchronized JSONObject draft(String entity)throws Exception{try(Cursor row=getReadableDatabase().rawQuery("SELECT draft_json FROM drafts WHERE entity_id=?",new String[]{entity})){return row.moveToFirst()?new JSONObject(row.getString(0)):null;}}
    synchronized List<JSONObject> drafts()throws Exception{return drafts(new String[0]);}
    synchronized List<JSONObject> drafts(String... types)throws Exception{ArrayList<JSONObject> result=new ArrayList<>();String where=types.length==0?"":" WHERE COALESCE(json_extract(draft_json,'$.payload.type'),CASE WHEN json_type(draft_json,'$.payload.event')='object' THEN 'event' ELSE 'basic' END) IN ("+String.join(",",java.util.Collections.nCopies(types.length,"?"))+")";try(Cursor rows=getReadableDatabase().rawQuery("SELECT draft_json FROM drafts"+where+" ORDER BY updated_at DESC",types.length==0?null:types)){while(rows.moveToNext())result.add(new JSONObject(rows.getString(0)));}return result;}
    synchronized void putDraft(String entity,long revision,JSONObject draft){ContentValues value=new ContentValues();value.put("entity_id",entity);value.put("revision",revision);value.put("updated_at",System.currentTimeMillis());value.put("draft_json",draft.toString());if(getWritableDatabase().insertWithOnConflict("drafts",null,value,SQLiteDatabase.CONFLICT_REPLACE)<0)throw new android.database.sqlite.SQLiteException("draft save failed");}
    synchronized String meta(String name, String fallback) {
        try (Cursor cursor = getReadableDatabase().rawQuery("SELECT value FROM metadata WHERE name=?", new String[]{name})) { return cursor.moveToFirst() ? cursor.getString(0) : fallback; }
    }
    private void setMeta(SQLiteDatabase db, String name, String value) { ContentValues item = new ContentValues(); item.put("name", name); item.put("value", value); if (db.insertWithOnConflict("metadata", null, item, SQLiteDatabase.CONFLICT_REPLACE) < 0) throw new android.database.sqlite.SQLiteException("metadata write was not committed"); }
    synchronized String epoch() { return meta("epoch", ""); }
    synchronized long cursor() { return Long.parseLong(meta("cursor", "0")); }
    synchronized boolean sameScope(JSONObject entry){return meta("server","").equals(entry.optString("server_scope"));}
    synchronized boolean identityBlocked(String id){getWritableDatabase().execSQL("CREATE TABLE IF NOT EXISTS identity_quarantine(command_id TEXT PRIMARY KEY)");try(Cursor row=getReadableDatabase().rawQuery("SELECT 1 FROM identity_quarantine WHERE command_id=?",new String[]{id})){return row.moveToFirst();}}
    synchronized void quarantineIdentity(String epoch,String scope)throws Exception{
        SQLiteDatabase db=getWritableDatabase();db.beginTransaction();try{
            db.execSQL("CREATE TABLE IF NOT EXISTS identity_quarantine(command_id TEXT PRIMARY KEY)");
            db.execSQL("INSERT OR IGNORE INTO identity_quarantine SELECT command_id FROM outbox WHERE state!='acked' AND state!='cancelled'");
            for(JSONObject d:drafts())if(DraftState.dirty(d)||!d.isNull("inflight")||!d.isNull("conflict")){
                d.put("conflict",DraftState.object("kind","branch_changed","epoch",epoch,"server_scope",scope,"record",committedRecord(d.getString("entity_id")),"error","DEVICE_IDENTITY_CHANGED"));
                putDraft(d.getString("entity_id"),d.getLong("revision"),DraftState.validate(d));
            }
            db.setTransactionSuccessful();
        }finally{db.endTransaction();}
    }
    synchronized void bindServer(String url) {
        String old = meta("server", "");
        if (!old.isEmpty() && !old.equals(url)) throw new IllegalStateException("当前本地库绑定另一后台。请先在更多中明确重置缓存；旧命令会保留。");
        setMeta(getWritableDatabase(), "server", url);
    }
    private void ensureSnapshots(){getWritableDatabase().execSQL("CREATE TABLE IF NOT EXISTS retained_snapshots(id TEXT PRIMARY KEY,scope TEXT,epoch TEXT,at INTEGER)");getWritableDatabase().execSQL("CREATE TABLE IF NOT EXISTS retained_records(snapshot_id TEXT,id TEXT,record_json TEXT,PRIMARY KEY(snapshot_id,id))");}
    synchronized org.json.JSONArray snapshots()throws Exception{ensureSnapshots();org.json.JSONArray result=new org.json.JSONArray();try(Cursor rows=getReadableDatabase().rawQuery("SELECT id,scope,epoch,at FROM retained_snapshots ORDER BY at DESC",null)){while(rows.moveToNext())result.put(new JSONObject().put("id",rows.getString(0)).put("scope",rows.getString(1)).put("epoch",rows.getString(2)).put("at",rows.getLong(3)));}return result;}
    synchronized List<JSONObject> snapshotRecords(String id)throws Exception{ensureSnapshots();ArrayList<JSONObject> result=new ArrayList<>();try(Cursor rows=getReadableDatabase().rawQuery("SELECT record_json FROM retained_records WHERE snapshot_id=?",new String[]{id})){while(rows.moveToNext())if(rows.getString(0)!=null)result.add(new JSONObject(rows.getString(0)));}return result;}
    synchronized void resetCache() {
        SQLiteDatabase db = getWritableDatabase(); db.beginTransaction();
        try { ensureSnapshots();String batch=java.util.UUID.randomUUID().toString();
            if(!epoch().isEmpty()){db.execSQL("INSERT INTO retained_snapshots VALUES(?,?,?,?)",new Object[]{batch,meta("server",""),epoch(),System.currentTimeMillis()});db.execSQL("INSERT INTO retained_records SELECT ?,id,record_json FROM records",new Object[]{batch});}
            db.delete("records", null, null); db.delete("metadata", null, null); db.setTransactionSuccessful(); } finally { db.endTransaction(); }
        publishedEpoch="";
    }
    synchronized void applyPage(JSONObject page) throws Exception {
        String incoming = page.getString("epoch"), old = epoch();
        if (incoming.isEmpty() || (!old.isEmpty() && !incoming.equals(old))) throw new Api.Failure("SYNC_RESET_REQUIRED", 409);
        long previousCursor = cursor(), nextCursor = page.getLong("cursor");
        JSONArray changes = page.getJSONArray("changes");
        if (nextCursor < previousCursor) throw new Api.Failure("INVALID_RESPONSE", 0);
        SQLiteDatabase db = getWritableDatabase(); db.beginTransaction();
        try {
            long observed = previousCursor;
            for (int i = 0; i < changes.length(); i++) {
                JSONObject change = changes.getJSONObject(i), record = change.getJSONObject("record");
                RecordProtocol.validateRecord(record);
                long sequence = change.getLong("cursor");
                if (sequence <= observed || sequence > nextCursor || record.getLong("version") < 1) throw new Api.Failure("INVALID_RESPONSE", 0);
                observed = sequence;
                try (Cursor current = db.rawQuery("SELECT version FROM records WHERE id=?", new String[]{record.getString("id")})) {
                    if (current.moveToFirst() && current.getLong(0) >= record.getLong("version")) throw new Api.Failure("VERSION_REGRESSION", 0);
                }
                ContentValues values = new ContentValues(); values.put("id", record.getString("id")); values.put("version", record.getLong("version")); values.put("title", record.getString("title")); values.put("deleted", record.getBoolean("deleted") ? 1 : 0); values.put("updated_at", record.getLong("updated_at"));
                values.put("record_json", record.toString());
                if (db.insertWithOnConflict("records", null, values, SQLiteDatabase.CONFLICT_REPLACE) < 0) throw new android.database.sqlite.SQLiteException("record write was not committed");
            }
            if (observed != nextCursor) throw new Api.Failure("INVALID_RESPONSE", 0);
            setMeta(db, "epoch", incoming); setMeta(db, "cursor", Long.toString(nextCursor)); db.setTransactionSuccessful();
        } finally { db.endTransaction(); }
        publishedEpoch=incoming;
    }
    private synchronized LinkedHashMap<String,JSONObject> materialized(boolean pending) throws Exception {return materialized(pending,null);}
    private synchronized LinkedHashMap<String,JSONObject> materialized(boolean pending,String onlyEntity) throws Exception {return materialized(pending,onlyEntity,false);}
    synchronized LinkedHashMap<String,JSONObject> materialized(boolean pending,String onlyEntity,boolean overlayOnly) throws Exception {
        LinkedHashMap<String,JSONObject> items = new LinkedHashMap<>();
        try (Cursor cursor = getReadableDatabase().rawQuery("SELECT * FROM records"+(onlyEntity==null?(overlayOnly?" WHERE id IN (SELECT id FROM query_ids)":""):" WHERE id=?")+" ORDER BY updated_at DESC",onlyEntity==null?null:new String[]{onlyEntity})) {
            while (cursor.moveToNext()) { JSONObject item = cursor.isNull(5) ? new JSONObject() : new JSONObject(cursor.getString(5)); item.put("id", cursor.getString(0)); item.put("version", cursor.getLong(1)); item.put("title", cursor.getString(2)); item.put("deleted", cursor.getInt(3) != 0); item.put("updated_at", cursor.getLong(4)); RecordProtocol.validateRecord(item); item.put("state", "synced"); items.put(cursor.getString(0), item); }
        }
        try(Cursor result=getReadableDatabase().rawQuery("SELECT b.record_json,o.body FROM bill_result_records b JOIN outbox o ON o.command_id=b.command_id WHERE o.state='acked' AND o.server_scope=? "+(overlayOnly?" AND NOT EXISTS(SELECT 1 FROM records r WHERE r.id=b.record_id AND r.version>=json_extract(b.record_json,'$.version')) ":"")+(onlyEntity==null?"":" AND b.record_id=?")+" ORDER BY o.created_at,o.rowid",onlyEntity==null?new String[]{meta("server","")}:new String[]{meta("server",""),onlyEntity})){
            while(result.moveToNext()){if(!epoch().equals(new JSONObject(result.getString(1)).optString("epoch")))continue;JSONObject r=new JSONObject(result.getString(0));JSONObject current=items.get(r.getString("id"));if(current==null||r.getLong("version")>current.getLong("version"))items.put(r.getString("id"),r.put("state","synced"));}
        }
        // A committed push remains authoritative even when its following pull fails.
        // Keep receipt records separate from the server cursor so a later pull still sees every change.
        for (JSONObject entry : (overlayOnly?projectionOutbox():outbox(true))) {
            if (!sameScope(entry) || !"acked".equals(entry.getString("state")) || !epoch().equals(entry.getJSONObject("body").optString("epoch"))) continue;
            JSONObject receipt = entry.optJSONObject("receipt"); if (receipt == null) continue;
            RecordProtocol.validateReceipt(receipt);
            JSONArray records = receipt.optJSONArray("records"); if (records == null) records = new JSONArray(); else records = new JSONArray(records.toString());
            if (receipt.optJSONObject("record") != null) records.put(receipt.getJSONObject("record"));
            for (int i = 0; i < records.length(); i++) { JSONObject record = records.getJSONObject(i);if(onlyEntity!=null&&!onlyEntity.equals(record.getString("id")))continue;JSONObject current = items.get(record.getString("id")); if (receipt.optBoolean("undone")) { if (current != null && current.getLong("version") <= record.getLong("version")) current.put("state", "awaiting_refresh"); continue; } if (current == null || record.getLong("version") > current.getLong("version")) { JSONObject committed = new JSONObject(record.toString()).put("state", "synced"); items.put(record.getString("id"), committed); } }
        }
        if(pending)for (JSONObject entry : outbox(false)) {
            if (!"write".equals(entry.getString("kind"))) continue;
            String state = entry.getString("state"); JSONObject body = entry.getJSONObject("body"); String id = body.getString("entity_id");if(onlyEntity!=null&&!onlyEntity.equals(id))continue;
            if (!sameScope(entry) || !epoch().equals(body.getString("epoch")) || state.equals("conflict") || state.equals("failed")) { JSONObject current = items.get(id); if (current != null) current.put("state", state.equals("failed") ? "failed" : "conflict"); continue; }
            if (!state.equals("pending") && !state.equals("syncing")) continue;
            if ("delete".equals(body.getString("action"))) { JSONObject old = items.get(id); if (old != null) old.put("state", "pending_delete"); }
            else { JSONObject item = new JSONObject(body.getJSONObject("payload").toString()); item.put("id", id); item.put("version", body.getLong("base_version")); item.put("deleted", false); item.put("state", "pending"); items.put(id, item); }
        }
        markAwaitingBillUndo(items.values());return items;
    }
    synchronized void pendingUndoneReceipt(String command,JSONObject receipt)throws Exception{ContentValues value=new ContentValues();value.put("state","pending");value.put("receipt",receipt.toString());value.put("error","这批账目已由另一端撤销，等待完整同步核对");getWritableDatabase().update("outbox",value,"command_id=?",new String[]{command});getWritableDatabase().delete("bill_result_records","command_id=?",new String[]{command});}
    private void markAwaitingBillUndo(Iterable<JSONObject> records)throws Exception{java.util.Set<String> imports=new HashSet<>();for(JSONObject entry:outbox(false)){JSONObject receipt=entry.optJSONObject("receipt");if(sameScope(entry)&&epoch().equals(entry.getJSONObject("body").optString("epoch"))&&receipt!=null&&receipt.optBoolean("undone")&&receipt.optJSONObject("bill_batch")!=null)imports.add(receipt.getJSONObject("bill_batch").getString("import_id"));}if(imports.isEmpty())return;for(JSONObject r:records)if(r.optString("type").equals("bill_entry")&&!r.optBoolean("deleted")){JSONArray sources=r.getJSONObject("content").getJSONArray("sources");for(int i=0;i<sources.length();i++)if(imports.contains(sources.getJSONObject(i).getString("import_id")))r.put("state","awaiting_refresh");}}
    synchronized List<JSONObject> committedRecords()throws Exception{List<JSONObject> rows=new ArrayList<>();for(JSONObject source:materialized(false).values()){if(source.optString("state").equals("awaiting_refresh"))continue;JSONObject row=new JSONObject(source.toString());row.remove("state");rows.add(row);}return rows;}
    synchronized JSONObject committedRecord(String entity)throws Exception{JSONObject result=materialized(false,entity).get(entity);if(result==null)return null;result=new JSONObject(result.toString());result.remove("state");return result;}
    synchronized List<JSONObject> records()throws Exception{return records(false);}
    synchronized List<JSONObject> records(boolean includeDeleted)throws Exception{LinkedHashMap<String,JSONObject> items=materialized(true);overlayDrafts(items);markAwaitingBillUndo(items.values());ArrayList<JSONObject> visible=new ArrayList<>();for(JSONObject item:items.values())if(includeDeleted||!item.optBoolean("deleted"))visible.add(item);return visible;}
    void overlayDrafts(LinkedHashMap<String,JSONObject> items)throws Exception{overlayDrafts(items,drafts());}
    void overlayDrafts(LinkedHashMap<String,JSONObject> items,List<JSONObject> sources)throws Exception{for(JSONObject source:sources){JSONObject draft=DraftState.validate(source),item=new JSONObject(draft.getJSONObject("payload").toString());String state=(!draft.isNull("epoch")&&(!epoch().equals(draft.optString("epoch"))||!meta("server","").equals(draft.optString("server_scope"))))||!draft.isNull("conflict")?"conflict":!draft.isNull("validation_error")?"failed":DraftState.dirty(draft)?"pending":"synced";item.put("id",draft.getString("entity_id")).put("version",draft.getLong("base_version")).put("updated_at",draft.getLong("updated_at")).put("deleted",draft.getBoolean("deleted")).put("state",state);items.put(draft.getString("entity_id"),item);}markAwaitingBillUndo(items.values());}
    synchronized JSONObject visibleRecord(String id)throws Exception{LinkedHashMap<String,JSONObject> rows=materialized(true,id);JSONObject draft=draft(id);if(draft!=null){/* Apply exactly the normal draft precedence without scanning other records. */LinkedHashMap<String,JSONObject> projected=new LinkedHashMap<>();overlayDrafts(projected);if(projected.containsKey(id))rows.put(id,projected.get(id));}return rows.get(id);}
    synchronized String recordName(String id)throws Exception{JSONObject r=visibleRecord(id);return r==null?"关联记录尚未缓存":r.optString("title","未命名账户");}
    synchronized boolean hasUnresolved(String entity) {
        try (Cursor cursor = getReadableDatabase().rawQuery("SELECT 1 FROM outbox WHERE entity_id=? AND state IN ('pending','syncing','conflict','failed') LIMIT 1", new String[]{entity})) { return cursor.moveToFirst(); }
    }
    synchronized String enqueueWrite(String action, String entity, long version, String title) throws Exception {
        return enqueueWrite(action, entity, version, new JSONObject().put("title", title));
    }
    synchronized String enqueueWrite(String action, String entity, long version, JSONObject payload) throws Exception {
        if (epoch().isEmpty()) throw new IllegalStateException("请先在线同步一次，建立本地数据快照后即可离线编辑。");
        if (hasUnresolved(entity)) throw new IllegalStateException("这条记录有未完成命令。请先同步或到更多处理中，避免覆盖未确认的内容。");
        if (!action.equals("delete")) RecordProtocol.validatePayload(payload);
        for (JSONObject existing : records()) if (entity.equals(existing.optString("id")) && RecordProtocol.typed(existing) && (!RecordProtocol.typed(payload) || !existing.getString("type").equals(payload.getString("type")))) throw new IllegalStateException("笔记或资料关联不能用普通标题操作覆盖或删除。");
        String title = payload.optString("title", "");
        if (!action.equals("delete") && (title.trim().isEmpty() || title.length() > 500)) throw new IllegalArgumentException("标题需为 1–500 字符");
        if (!action.equals("delete") && payload.has("event")) Schedule.validate(payload.getJSONObject("event"));
        String id = UUID.randomUUID().toString();
        JSONObject body = new JSONObject().put("epoch", epoch()).put("command_id", id).put("entity_id", entity).put("base_version", version).put("action", action).put("payload", action.equals("delete") ? new JSONObject() : new JSONObject(payload.toString()));
        insert(id, entity, "write", "/v1/sync/push", body); return id;
    }
    synchronized String enqueueAction(String path, JSONObject body) throws Exception {
        if (epoch().isEmpty()) throw new IllegalStateException("请先同步");
        String id = UUID.randomUUID().toString(); body.put("epoch", epoch()).put("command_id", id);
        insert(id, null, "action", path, body); return id;
    }
    void insert(String id, String entity, String kind, String path, JSONObject body) {
        ContentValues values = new ContentValues(); values.put("command_id", id); values.put("entity_id", entity); values.put("kind", kind); values.put("path", path); values.put("body", body.toString()); values.put("state", "pending"); values.put("created_at", System.currentTimeMillis()); values.put("server_scope",meta("server","")); if (getWritableDatabase().insertOrThrow("outbox", null, values) < 0) throw new android.database.sqlite.SQLiteException("outbox write was not committed");
    }
    synchronized List<JSONObject> outbox(boolean includeDone) throws Exception {return readOutbox(includeDone ? "" : "WHERE state NOT IN ('acked','cancelled') ",null);}
    synchronized List<JSONObject> projectionOutbox()throws Exception{
        return readOutbox("WHERE state NOT IN ('acked','cancelled') OR (state='acked' AND server_scope=? AND json_extract(body,'$.epoch')=? AND (json_extract(receipt,'$.undone')=1 OR EXISTS(SELECT 1 FROM json_each(COALESCE(json_extract(receipt,'$.records'),'[]')) r LEFT JOIN records b ON b.id=json_extract(r.value,'$.id') WHERE b.id IS NULL OR b.version<json_extract(r.value,'$.version')) OR (json_type(receipt,'$.record')='object' AND NOT EXISTS(SELECT 1 FROM records b WHERE b.id=json_extract(receipt,'$.record.id') AND b.version>=json_extract(receipt,'$.record.version'))))) ",new String[]{meta("server",""),epoch()});
    }
    private List<JSONObject> readOutbox(String where,String[] args)throws Exception {
        List<JSONObject> result = new ArrayList<>();
        try (Cursor cursor = getReadableDatabase().rawQuery("SELECT command_id,kind,path,body,state,receipt,error,created_at,attempts,server_scope,rowid FROM outbox " + where + "ORDER BY created_at DESC,rowid DESC", args)) {
            while (cursor.moveToNext()) { JSONObject item = new JSONObject().put("command_id", cursor.getString(0)).put("kind", cursor.getString(1)).put("path", cursor.getString(2)).put("body", new JSONObject(cursor.getString(3))).put("state", cursor.getString(4)).put("created_at", cursor.getLong(7)).put("attempts", cursor.getLong(8)).put("server_scope",cursor.getString(9)).put("local_order",cursor.getLong(10)); if (!cursor.isNull(5)) item.put("receipt", new JSONObject(cursor.getString(5))); if (!cursor.isNull(6)) item.put("error", cursor.getString(6)); result.add(item); }
        }
        return result;
    }
    synchronized void state(String id, String state, String error) { ContentValues value = new ContentValues(); value.put("state", state); if (error != null) value.put("error", error); getWritableDatabase().update("outbox", value, "command_id=?", new String[]{id}); }
    synchronized void sending(String id) { getWritableDatabase().execSQL("UPDATE outbox SET state='syncing',attempts=attempts+1 WHERE command_id=? AND state='pending'", new String[]{id}); }
    synchronized void recoverSending() { getWritableDatabase().execSQL("UPDATE outbox SET state='pending',error='响应未确认，请重试同步' WHERE state='syncing'"); }
    synchronized void cancel(String id) {
        ContentValues value = new ContentValues(); value.put("state", "cancelled");
        int changed = getWritableDatabase().update("outbox", value, "command_id=? AND ((state='pending' AND attempts=0) OR state IN ('failed','conflict'))", new String[]{id});
        if (changed != 1) throw new IllegalStateException("命令正在提交或已完成，不能本地取消");
    }
    synchronized void retry(String id) {
        ContentValues value = new ContentValues(); value.put("state", "pending"); value.putNull("error");
        int changed = getWritableDatabase().update("outbox", value, "command_id=? AND state='failed'", new String[]{id});
        if (changed != 1) throw new IllegalStateException("冲突需要放弃原命令后，以最新版本明确重新编辑");
    }
    synchronized void receipt(String id, JSONObject receipt) throws Exception {
        RecordProtocol.validateReceipt(receipt);
        String status = receipt.getString("status");
        if (!id.equals(receipt.getString("command_id")) || !(status.equals("completed") || status.equals("conflict") || status.equals("failed") || status.equals("cancelled") || status.equals("undone"))) throw new Api.Failure("INVALID_RESPONSE", 0);
        SQLiteDatabase db=getWritableDatabase();boolean own=!db.inTransaction();if(own)db.beginTransaction();try{
            String entity=null;try(Cursor row=db.rawQuery("SELECT entity_id FROM outbox WHERE command_id=?",new String[]{id})){if(row.moveToFirst())entity=row.getString(0);}
            JSONObject draft=entity==null?null:draft(entity);if(draft!=null&&draft.optJSONObject("inflight")!=null&&id.equals(draft.getJSONObject("inflight").getJSONObject("command").getString("command_id"))){if(protectedInputs.contains(entity)&&draft.getLong("revision")==draft.getJSONObject("inflight").getLong("revision"))draft=DraftState.edit(draft,DraftState.object("now",System.currentTimeMillis()));draft=DraftState.ack(draft,DraftState.object("receipt",receipt,"now",System.currentTimeMillis()));putDraft(entity,draft.getLong("revision"),draft);}
            ContentValues value = new ContentValues(); value.put("state", status.equals("conflict") || status.equals("failed") ? status : "acked"); value.put("receipt", receipt.toString()); value.put("error", receipt.optString("error", "")); db.update("outbox", value, "command_id=?", new String[]{id});
            if(own)db.setTransactionSuccessful();
        }finally{if(own)db.endTransaction();}
    }
    synchronized void actionReceipt(String id, JSONObject receipt) throws Exception {
        RecordProtocol.validateReceipt(receipt);
        SQLiteDatabase db=getWritableDatabase();db.beginTransaction();try{
        // A repeated proposal confirmation may refer to the original successful command.
        if (!id.equals(receipt.optString("command_id")) && receipt.optBoolean("repeated") && "completed".equals(receipt.optString("status"))) {
            ContentValues value = new ContentValues(); value.put("state", "acked"); value.put("receipt", receipt.toString()); value.put("error", ""); getWritableDatabase().update("outbox", value, "command_id=?", new String[]{id});
        } else receipt(id, receipt);
        if(!receipt.optBoolean("undone")&&(receipt.optString("status").equals("completed")||receipt.optString("status").equals("undone"))){
            String scope=null,commandEpoch=null;try(Cursor row=db.rawQuery("SELECT server_scope,body FROM outbox WHERE command_id=?",new String[]{id})){if(row.moveToFirst()){scope=row.getString(0);commandEpoch=new JSONObject(row.getString(1)).optString("epoch");}}
            if(scope!=null&&scope.equals(meta("server",""))&&epoch().equals(commandEpoch)){
                java.util.HashSet<String> ids=new java.util.HashSet<>();JSONArray records=receipt.optJSONArray("records");if(records!=null)for(int i=0;i<records.length();i++)ids.add(records.getJSONObject(i).getString("id"));if(receipt.optJSONObject("record")!=null)ids.add(receipt.getJSONObject("record").getString("id"));
                for(String entity:ids){JSONObject draft=draft(entity);if(draft==null)continue;if(protectedInputs.contains(entity)&&!DraftState.dirty(draft))draft=DraftState.edit(draft,DraftState.object("now",System.currentTimeMillis()));JSONObject current=committedRecord(entity);draft=DraftState.reconcile(draft,DraftState.object("epoch",commandEpoch,"server_scope",scope,"record",current,"now",System.currentTimeMillis()));putDraft(entity,draft.getLong("revision"),draft);}
            }
        }
        db.setTransactionSuccessful();}finally{db.endTransaction();}
    }
    synchronized void receipts(List<JSONObject> entries, JSONObject result) throws Exception {
        JSONArray receipts = result.getJSONArray("results"); HashSet<String> expected = new HashSet<>(), seen = new HashSet<>();
        for (JSONObject entry : entries) expected.add(entry.getString("command_id"));
        if (receipts.length() != expected.size()) throw new Api.Failure("INVALID_RESPONSE", 0);
        SQLiteDatabase db = getWritableDatabase(); db.beginTransaction();
        try { for (int i = 0; i < receipts.length(); i++) { JSONObject receipt = receipts.getJSONObject(i); String id = receipt.getString("command_id"); if (!expected.contains(id) || !seen.add(id)) throw new Api.Failure("INVALID_RESPONSE", 0); receipt(id, receipt); } db.setTransactionSuccessful(); } finally { db.endTransaction(); }
    }
}
