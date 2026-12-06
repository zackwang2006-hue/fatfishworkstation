package cn.jingjing.workstation;

import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.util.AtomicFile;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.UUID;

/** Private immutable files. A .part file never counts as a cached attachment. */
final class AttachmentCache {
    static final long LIMIT = 20L * 1024 * 1024;
    private final Context context;
    private final File directory;
    private final AtomicFile manifest;
    AttachmentCache(Context context) throws Exception { this(context, new File(context.getFilesDir(), "attachments")); }
    AttachmentCache(Context context, File directory) throws Exception {
        this.context = context; this.directory = directory;
        if (!directory.isDirectory() && !directory.mkdirs()) throw new java.io.IOException("cache directory unavailable");
        manifest = new AtomicFile(new File(directory, "index.json"));
    }
    private String hash(byte[] digest) { StringBuilder value = new StringBuilder(); for (byte item : digest) value.append(String.format(java.util.Locale.ROOT, "%02x", item & 255)); return value.toString(); }
    synchronized JSONArray items() throws Exception {
        if (!manifest.getBaseFile().exists()) return new JSONArray();
        return new JSONArray(new String(manifest.readFully(), StandardCharsets.UTF_8));
    }
    synchronized JSONObject item(String id) throws Exception { JSONArray entries = items(); for (int i = 0; i < entries.length(); i++) if (id.equals(entries.getJSONObject(i).getString("id"))) return entries.getJSONObject(i); return null; }
    private synchronized void save(JSONObject item) throws Exception {
        JSONArray items = items(); boolean replaced = false;
        for (int i = 0; i < items.length(); i++) if (item.getString("id").equals(items.getJSONObject(i).getString("id"))) { items.put(i, item); replaced = true; break; }
        if (!replaced) items.put(item);
        FileOutputStream output = null;
        try { output = manifest.startWrite(); output.write(items.toString().getBytes(StandardCharsets.UTF_8)); manifest.finishWrite(output); }
        catch (Exception error) { if (output != null) manifest.failWrite(output); throw error; }
    }
    File file(String id) throws Exception { if (!id.matches("[a-f0-9]{64}")) throw new IllegalArgumentException("附件编号不正确"); return new File(directory, id); }
    synchronized boolean cached(JSONObject item) throws Exception { File file = file(item.getString("id")); return file.isFile() && file.length() == item.optLong("size", -1); }
    private JSONObject ingest(InputStream stream, String expectedHash, long expectedSize, String filename, String mime, String epoch, String scope) throws Exception {
        File temporary = new File(directory, UUID.randomUUID() + ".part"); MessageDigest digest = MessageDigest.getInstance("SHA-256"); long size = 0;
        try {
            try (InputStream input = stream; FileOutputStream output = new FileOutputStream(temporary)) {
                byte[] buffer = new byte[65536]; int count;
                while ((count = input.read(buffer)) != -1) { size += count; if (size > LIMIT) throw new IllegalArgumentException("单个附件不能超过 20 MiB"); digest.update(buffer, 0, count); output.write(buffer, 0, count); }
                output.getFD().sync();
            }
            String id = hash(digest.digest());
            if ((expectedHash != null && !expectedHash.equals(id)) || (expectedSize >= 0 && expectedSize != size)) throw new Api.Failure("ATTACHMENT_CHECKSUM_MISMATCH", 422);
            File target = file(id);
            synchronized(this){
                if(target.exists()&&!verify(id,size)){File quarantine=new File(directory,id+".corrupt-"+UUID.randomUUID());if(!target.renameTo(quarantine))throw new java.io.IOException("cannot isolate corrupt cached file");if(!temporary.renameTo(target)){quarantine.renameTo(target);throw new java.io.IOException("cannot publish repaired cached file");}}
                else if(!target.exists()&&!temporary.renameTo(target))throw new java.io.IOException("cannot publish cached file");
            }
            JSONObject item = item(id); if (item == null) item = new JSONObject();
            if(epoch!=null&&item.has("upload_epoch")&&(!epoch.equals(item.optString("upload_epoch"))||!scope.equals(item.optString("upload_scope")))){JSONArray history=item.optJSONArray("upload_history");if(history==null)history=new JSONArray();history.put(DraftState.object("upload_epoch",item.optString("upload_epoch"),"upload_scope",item.optString("upload_scope"),"upload_state",item.optString("upload_state")));item.put("upload_history",history);}
            item.put("id", id).put("filename", filename).put("mime", mime).put("size", size).put("status", epoch == null ? "complete" : "local");
            if (epoch != null && !("complete".equals(item.optString("upload_state")) && epoch.equals(item.optString("upload_epoch")) && scope.equals(item.optString("upload_scope"))) && !("complete".equals(item.optString("remote_status")) && epoch.equals(item.optString("remote_epoch")) && scope.equals(item.optString("remote_scope")))) item.put("upload_epoch", epoch).put("upload_scope",scope).put("upload_state", "pending");
            if(epoch!=null&&epoch.isEmpty())item.put("unbound_local",true);
            save(item); return item;
        } finally { if (temporary.exists()) temporary.delete(); }
    }
    synchronized JSONObject stage(Uri uri, String epoch, String scope) throws Exception {
        
        String mime = context.getContentResolver().getType(uri);
        if (mime == null || !(mime.startsWith("image/") || mime.equals("application/pdf"))) throw new IllegalArgumentException("本阶段仅支持图片与 PDF");
        String filename = "attachment";
        try (Cursor cursor = context.getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) { if (cursor != null && cursor.moveToFirst() && cursor.getString(0) != null) filename = cursor.getString(0); }
        filename = filename.replaceAll("[\\p{Cntrl}]", "_"); if (filename.length() > 255) filename = filename.substring(0, 255); if (filename.trim().isEmpty()) filename = "attachment";
        InputStream stream = context.getContentResolver().openInputStream(uri); if (stream == null) throw new java.io.IOException("cannot open selected file");
        return ingest(stream, null, -1, filename, mime, epoch,scope);
    }
    synchronized JSONObject stageBillBytes(InputStream stream,String filename,String mime,String epoch,String scope)throws Exception{
        if(!java.util.Arrays.asList("text/csv","text/tab-separated-values","application/vnd.ms-excel","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","application/pdf").contains(mime)||!filename.toLowerCase(java.util.Locale.ROOT).matches(".+\\.(csv|tsv|xls|xlsx|pdf)"))throw new IllegalArgumentException("请选择支持的账单文件");
        return ingest(stream,null,-1,filename,mime,epoch,scope);
    }
    synchronized boolean verify(String id, long size) throws Exception {
        File file = file(id); if (!file.isFile() || file.length() != size) return false;
        MessageDigest digest = MessageDigest.getInstance("SHA-256"); try (InputStream input = new FileInputStream(file)) { byte[] buffer = new byte[65536]; int count; while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count); }
        return hash(digest.digest()).equals(id);
    }
    synchronized JSONObject stageBill(Uri uri, String epoch, String scope) throws Exception {
        String filename = "";
        try (Cursor cursor = context.getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst() && cursor.getString(0) != null) filename = cursor.getString(0);
        }
        filename = filename.replaceAll("[\\p{Cntrl}]", "_");
        if (filename.length() > 255) filename = filename.substring(0, 255);
        String extension = filename.substring(filename.lastIndexOf('.') + 1).toLowerCase(java.util.Locale.ROOT);
        String mime;
        switch(extension) {
            case "csv": mime="text/csv"; break;
            case "tsv": mime="text/tab-separated-values"; break;
            case "xls": mime="application/vnd.ms-excel"; break;
            case "xlsx": mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"; break;
            case "pdf": mime="application/pdf"; break;
            default: throw new IllegalArgumentException("请选择 CSV、TSV、XLS、XLSX 或 PDF 流水文件");
        }
        InputStream stream = context.getContentResolver().openInputStream(uri);
        if(stream==null) throw new java.io.IOException("无法读取所选账单");
        return ingest(stream,null,-1,filename,mime,epoch,scope);
    }
    void refresh(Api api, String epoch) throws Exception {
        JSONArray pending = items();Exception firstFailure=null;
        for (int i = 0; i < pending.length(); i++) {
            JSONObject item = pending.getJSONObject(i); if (!"pending".equals(item.optString("upload_state"))) continue;try{
            if(item.optBoolean("unbound_local")&&item.optString("upload_epoch").isEmpty()&&api.base.equals(item.optString("upload_scope"))){item.put("upload_epoch",epoch).remove("unbound_local");save(item);}
            if (!uploadAllowed(item,epoch,api.base)) { item.put("upload_state", "failed").put("error", "SYNC_RESET_REQUIRED：旧上传保留供核对，请重新选择文件以确认上传到当前后台"); save(item); continue; }
            if (!verify(item.getString("id"), item.getLong("size"))) throw new Api.Failure("ATTACHMENT_CACHE_CORRUPT", 409);
            JSONObject result = api.upload(file(item.getString("id")), item, item.getString("upload_epoch"));
            if (!result.getString("id").equals(item.getString("id")) || !"complete".equals(result.getString("status")) || result.getLong("size") != item.getLong("size")) throw new Api.Failure("INVALID_RESPONSE", 0);
            item.put("upload_state", "complete").put("status", "complete").put("remote_epoch", epoch).put("remote_scope",api.base).put("remote_status", "complete").remove("error"); save(item);
            }catch(Exception failure){if(firstFailure==null)firstFailure=failure;item.put("error",SyncEngine.readable(failure));save(item);}
        }
        JSONArray remote = api.call("/v1/attachments", null).getJSONArray("attachments");
        for (int i = 0; i < remote.length(); i++) {
            mergeRemote(remote.getJSONObject(i), epoch,api.base);
        }
        if(firstFailure!=null)throw firstFailure;
    }
    synchronized void mergeRemote(JSONObject item, String epoch) throws Exception {mergeRemote(item,epoch,"");}
    synchronized void mergeRemote(JSONObject item, String epoch,String scope) throws Exception {
        file(item.getString("id")); JSONObject previous = item(item.getString("id")); String remoteStatus = item.getString("status");
        if (previous != null && cached(previous) && !remoteStatus.equals("complete")) { previous.put("remote_status", remoteStatus).put("remote_epoch", epoch).put("remote_scope",scope); save(previous); return; }
        if(previous!=null&&previous.has("upload_history"))item.put("upload_history",previous.getJSONArray("upload_history"));
        if(previous!=null&&previous.has("unbound_local"))item.put("unbound_local",previous.getBoolean("unbound_local"));
        if (previous != null && previous.has("upload_epoch")) item.put("upload_epoch", previous.getString("upload_epoch")).put("upload_scope",previous.optString("upload_scope")).put("upload_state", remoteStatus.equals("complete") && scope.equals(previous.optString("upload_scope")) && epoch.equals(previous.optString("upload_epoch")) ? "complete" : previous.optString("upload_state"));
        item.put("remote_status", remoteStatus).put("remote_epoch", epoch).put("remote_scope",scope); save(item);
    }
    void download(Api api, JSONObject item) throws Exception {
        HttpURLConnection connection = api.binaryConnection("/v1/attachments/" + item.getString("id") + "/content");
        try {
            int status = connection.getResponseCode(); if (status != 200) throw new Api.Failure("ATTACHMENT_HTTP_" + status, status);
            ingest(connection.getInputStream(), item.getString("id"), item.getLong("size"), item.getString("filename"), item.getString("mime"), null,api.base);
        } finally { connection.disconnect(); }
    }
    synchronized boolean remoteReady(String id,String epoch,String scope)throws Exception{JSONObject item=item(id);return item!=null&&!epoch.isEmpty()&&scope.equals(item.optString("remote_scope"))&&epoch.equals(item.optString("remote_epoch"))&&"complete".equals(item.optString("remote_status"));}
    synchronized boolean ready(JSONObject payload,String epoch,String scope)throws Exception{for(String id:RichNote.images(payload))if(!remoteReady(id,epoch,scope))return false;if("relation".equals(payload.optString("type"))){JSONObject target=payload.getJSONObject("content").getJSONObject("target");if("attachment".equals(target.getString("kind"))&&!remoteReady(target.getString("id"),epoch,scope))return false;}return true;}
    void cacheReferenced(Api api,java.util.List<JSONObject> records,String epoch)throws Exception{java.util.LinkedHashSet<String> ids=new java.util.LinkedHashSet<>();for(JSONObject record:records)ids.addAll(RichNote.images(record));Exception failure=null;for(String id:ids){try{JSONObject item=item(id);if(item!=null&&remoteReady(id,epoch,api.base)&&!verify(id,item.getLong("size")))download(api,item);}catch(Exception e){if(failure==null)failure=e;}}if(failure!=null)throw failure;}
    JSONObject stageBytes(InputStream input,String name,String mime,String epoch,String scope)throws Exception{if(!(mime.startsWith("image/")||mime.equals("application/pdf")))throw new IllegalArgumentException("仅支持图片或PDF");return ingest(input,null,-1,name,mime,epoch,scope);}
    // Instrumentation exercises the same publication path with synthetic streams.
    static boolean uploadAllowed(JSONObject item,String epoch,String scope){return !scope.isEmpty()&&epoch.equals(item.optString("upload_epoch"))&&scope.equals(item.optString("upload_scope"));}
    JSONObject ingestTest(InputStream input, String expected, long size) throws Exception { return ingest(input, expected, size, "test.pdf", "application/pdf", null,""); }
    JSONObject stageTest(InputStream input,String epoch,String scope)throws Exception{return ingest(input,null,-1,"test.pdf","application/pdf",epoch,scope);}
    JSONObject stageTest(InputStream input, String epoch) throws Exception { return ingest(input, null, -1, "test.pdf", "application/pdf", epoch,""); }
}
