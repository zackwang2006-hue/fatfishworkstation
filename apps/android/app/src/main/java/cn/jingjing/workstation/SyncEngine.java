package cn.jingjing.workstation;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import org.json.JSONArray;
import org.json.JSONObject;
import java.net.URLEncoder;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/** One process-wide worker prevents two activities from draining one queue concurrently. */
final class SyncEngine {
    private static SyncEngine instance;
    static synchronized SyncEngine get(Context context) { if (instance == null) instance = new SyncEngine(context.getApplicationContext()); return instance; }
    final LocalStore store; final SecureSettings settings; final AttachmentCache attachments; final ReminderManager reminders;final DraftRepository drafts;
    final AtomicBoolean busy = new AtomicBoolean();
    final List<Runnable> listeners = new CopyOnWriteArrayList<>();
    final ExecutorService executor = Executors.newSingleThreadExecutor();
    final ExecutorService queryExecutor=Executors.newSingleThreadExecutor();
    final ExecutorService localExecutor=Executors.newSingleThreadExecutor();
    final Handler main = new Handler(Looper.getMainLooper());
    volatile long dataRevision;
    volatile String message = "离线缓存已就绪";
    volatile JSONArray proposals = new JSONArray();
    volatile long lastSuccessAt,lastLocalSavedAt,nextAttemptAt,failureRecoveryGeneration;volatile String automaticPause="";private volatile int failureCount;private boolean savedDuringFlight;private volatile boolean recoveryPending;
    private final SyncScheduler scheduler;
    private SyncEngine(Context context) { StartupTrace.mark("engine_start");store = new LocalStore(context); settings = new SecureSettings(context);drafts=new DraftRepository(store,settings::url); reminders = new ReminderManager(context, store); try { attachments = new AttachmentCache(context); } catch (Exception error) { throw new IllegalStateException("无法建立附件缓存", error); }
        StartupTrace.mark("engine_components_ready");scheduler=new SyncScheduler(new SyncScheduler.Timer(){public void post(Runnable task,long delay){main.postDelayed(task,delay);}public void cancel(Runnable task){main.removeCallbacks(task);}},System::currentTimeMillis,()->nextAttemptAt,()->automaticPause.isEmpty()&&settings.hasToken(),busy::get,()->runSync(false));
        try{android.net.ConnectivityManager network=context.getSystemService(android.net.ConnectivityManager.class);network.registerDefaultNetworkCallback(new android.net.ConnectivityManager.NetworkCallback(){@Override public void onAvailable(android.net.Network value){requestAuto(true);}});}catch(Exception ignored){}StartupTrace.mark("engine_ready");
    }
    void enterForeground(){scheduler.enter();}
    void leaveForeground(){scheduler.leave();}
    void requestAuto(boolean networkChanged){main.post(()->{if(networkChanged&&automaticPause.isEmpty())nextAttemptAt=0;scheduler.request();});}
    void localSaved(){lastLocalSavedAt=System.currentTimeMillis();notifyUi();main.post(()->{savedDuringFlight=true;if(failureCount==0&&automaticPause.isEmpty())nextAttemptAt=0;requestAuto(false);});}
    void changeConnection(String address,String secret)throws Exception{if(!busy.compareAndSet(false,true))throw new IllegalStateException("正在同步，请稍后保存连接设置。");try{synchronized(store){store.bindServer(address);if(!secret.isEmpty())settings.token(secret);settings.url(address);}automaticPause="";failureCount=0;nextAttemptAt=0;}finally{busy.set(false);}requestAuto(true);}
    void resetSnapshot(){if(!busy.compareAndSet(false,true))throw new IllegalStateException("正在同步，请稍后重置缓存。");try{synchronized(store){store.resetCache();proposals=new JSONArray();}automaticPause="";failureCount=0;nextAttemptAt=0;message="缓存已重置，离线草稿和原始命令均已保留，接下来将核对后台历史。";}finally{busy.set(false);}requestAuto(true);}
    void scheduleReminders() { executor.execute(() -> { try { reminders.reconcile(false); } catch (Exception error) { message = "日程已保存，但本地提醒暂未重排，请检查权限或重试。"; } notifyUi(false); }); }
    void notifyUi() { notifyUi(true); }
    void notifyUi(boolean changed) { main.post(() -> { if(changed)dataRevision++;for (Runnable listener : listeners) listener.run(); }); }
    void pull(Api api) throws Exception {
        pullPages(api,store);
    }
    static void pullPages(Api api,LocalStore store) throws Exception {
        store.bindServer(api.base);int limit=100;
        for (int page = 0; page < 10000; page++) {
            String epoch = store.epoch(); long before = store.cursor();
            JSONObject result;
            while(true){try{result=api.call("/v1/sync/pull?cursor=" + before + "&limit="+limit + (epoch.isEmpty() ? "" : "&epoch=" + URLEncoder.encode(epoch, "UTF-8")), null);break;}catch(Api.Failure error){if(!error.code.equals("RESPONSE_TOO_LARGE")||limit==1)throw error;limit=Math.max(1,limit/2);}}
            store.applyPage(result);
            if (!result.getBoolean("has_more")) return;
            if (store.cursor() <= before) throw new Api.Failure("INVALID_RESPONSE", 0);
        }
        throw new Api.Failure("TOO_MANY_PAGES", 0);
    }
    void sync() { automaticPause="";failureCount=0;nextAttemptAt=0;runSync(true); }
    private void runSync(boolean manual) {
        if (!busy.compareAndSet(false, true)) return;
        scheduler.cancel();
        savedDuringFlight=false;
        message = "正在同步，离线内容仍保存在本机"; notifyUi(false);
        executor.execute(() -> {
            try {
                String token = settings.token(); if (token.isEmpty()) throw new IllegalStateException("请在更多中配置设备凭据");
                Api api = new Api(settings.url(), token); store.bindServer(api.base);
                pull(api); // Detect restored history before replaying any offline commands.
                Exception attachmentFailure=null;try{attachments.refresh(api,store.epoch());}catch(Exception failure){if(permanent(failure))throw failure;attachmentFailure=failure;}
                drafts.reconcileAll(store.epoch(),api.base);drafts.prepareAll(store.epoch(),api.base,payload->dependenciesReady(payload,api.base));
                List<JSONObject> pending = store.outbox(false); Collections.reverse(pending);
                List<JSONObject> writes = new ArrayList<>();
                for (JSONObject entry : pending) {
                    if (!"pending".equals(entry.getString("state"))) continue;
                    if (store.identityBlocked(entry.getString("command_id")) || !api.base.equals(entry.optString("server_scope")) || !store.epoch().equals(entry.getJSONObject("body").getString("epoch"))) { store.state(entry.getString("command_id"), "failed", "SYNC_RESET_REQUIRED：旧命令已保留，请核对后重新编辑"); continue; }
                    if ("write".equals(entry.getString("kind"))) {
                        writes.add(entry); if (writes.size() == 100) { push(api, writes); writes.clear(); }
                    } else {
                        if (!writes.isEmpty()) { push(api, writes); writes.clear(); }
                        String id = entry.getString("command_id"); store.sending(id);
                        try { guardAction(api, entry); JSONObject response=api.call(entry.getString("path"), entry.getJSONObject("body")); if(response.has("bill_batch")) BillingService.materialize(this,api,id,response); else store.actionReceipt(id,response); }
                        catch (Api.Failure failure) {
                            if (failure.status >= 400 && failure.status < 500 && failure.status != 401 && failure.status != 403 && failure.status != 429) store.state(id, "failed", failure.code);
                            else throw failure;
                        }
                    }
                }
                if (!writes.isEmpty()) push(api, writes);
                pull(api);
                drafts.reconcileAll(store.epoch(),api.base);
                try{attachments.cacheReferenced(api,RecordQuery.activeTypes(store,"note","life_node","achievement"),store.epoch());}catch(Exception failure){if(permanent(failure))throw failure;if(attachmentFailure==null)attachmentFailure=failure;}
                proposals = loadProposals(api,store.epoch());
                if(attachmentFailure!=null)throw attachmentFailure;
                message = "同步完成 · " + new java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.CHINA).format(new java.util.Date());
                lastSuccessAt=System.currentTimeMillis();if(recoveryPending){failureRecoveryGeneration++;recoveryPending=false;}failureCount=0;nextAttemptAt=lastSuccessAt+2000;
            } catch (Exception error) {
                message = readable(error);
                recoveryPending=true;failureRecoveryGeneration++;if(permanent(error))automaticPause=message;else{failureCount=Math.min(6,failureCount+1);nextAttemptAt=System.currentTimeMillis()+Math.min(60000,1000L*(1L<<failureCount));}
                store.recoverSending();
            } finally { try { reminders.reconcile(false); } catch (Exception error) { message += " · 提醒重排未完成"; } busy.set(false); notifyUi();main.post(()->{if(savedDuringFlight&&failureCount==0&&automaticPause.isEmpty())nextAttemptAt=0;scheduler.request();}); }
        });
    }
    boolean dependenciesReady(JSONObject payload,String scope)throws Exception{if(!attachments.ready(payload,store.epoch(),scope))return false;if("life_node".equals(payload.optString("type"))&&!payload.getJSONObject("content").isNull("parent_id")){JSONObject parent=store.committedRecord(payload.getJSONObject("content").getString("parent_id"));if(parent==null||parent.optBoolean("deleted")||!"life_node".equals(parent.optString("type")))return false;}if("bill_entry".equals(payload.optString("type"))){JSONObject c=payload.getJSONObject("content");for(String key:new String[]{"account_id","counter_account_id","related_entry_id"})if(!c.isNull(key)){JSONObject target=store.committedRecord(c.getString(key));if(target==null||target.optBoolean("deleted"))return false;}}if("relation".equals(payload.optString("type"))){JSONObject c=payload.getJSONObject("content"),source=store.committedRecord(c.getString("source_id"));if(source==null||source.optBoolean("deleted")||"relation".equals(source.optString("type")))return false;JSONObject target=c.getJSONObject("target");if("record".equals(target.getString("kind"))){JSONObject row=store.committedRecord(target.getString("id"));if(row==null||row.optBoolean("deleted")||"relation".equals(row.optString("type")))return false;}}return true;}
    private static boolean permanent(Exception error){if(error instanceof DraftState.Failure||error instanceof org.json.JSONException)return true;if(error instanceof Api.Failure){Api.Failure failure=(Api.Failure)error;return failure.status==401||failure.status==403||failure.status==426||java.util.Arrays.asList("UNSUPPORTED_PROTOCOL","RECORD_TYPE_UNSUPPORTED","CONTENT_VERSION_UNSUPPORTED","INVALID_SERVER_RECORD","INVALID_RESPONSE","SYNC_RESET_REQUIRED","CURSOR_AHEAD").contains(failure.code);}return false;}
    interface AttachmentTask { void run() throws Exception; }
    void attachmentTask(String progress, AttachmentTask task) {
        if (!busy.compareAndSet(false, true)) return;
        message = progress; notifyUi();
        executor.execute(() -> { try { task.run(); message = "附件操作完成，完整文件已保存在本机。"; } catch (Exception error) { message = readable(error); } finally { busy.set(false); notifyUi();requestAuto(false); } });
    }
    private void push(Api api, List<JSONObject> entries) throws Exception {
        pushEntries(api,store,entries);
    }
    static void pushEntries(Api api,LocalStore store,List<JSONObject> entries)throws Exception{
        for (JSONObject entry : entries) { JSONObject body=entry.getJSONObject("body");RecordProtocol.validateMutationPayload(body.getJSONObject("payload"),body.getString("action")); }
        // Each reply may contain a complete conflicting document much larger than the outgoing edit.
        for(JSONObject entry:entries){if(store.identityBlocked(entry.getString("command_id"))||!api.base.equals(entry.optString("server_scope")))throw new Api.Failure("SYNC_RESET_REQUIRED",409);boolean blocked=false;for(JSONObject older:store.outbox(false)){if(older.getString("command_id").equals(entry.getString("command_id")))continue;if(older.getLong("local_order")<entry.getLong("local_order")&&older.getJSONObject("body").optString("entity_id").equals(entry.getJSONObject("body").optString("entity_id"))){blocked=true;break;}}if(blocked){store.state(entry.getString("command_id"),"failed","DEPENDENCY_BLOCKED");continue;}store.sending(entry.getString("command_id"));store.receipts(java.util.List.of(entry),api.call("/v1/sync/push",new JSONObject().put("commands",new JSONArray().put(entry.getJSONObject("body")))));}
    }
    interface ProposalPages { JSONObject load(String path)throws Exception; }
    static JSONArray loadProposals(Api api,String epoch)throws Exception{return loadProposals(path->api.call(path,null),epoch);}
    static JSONArray loadProposals(ProposalPages source,String epoch)throws Exception{
        JSONArray collected=new JSONArray();java.util.HashSet<String> seen=new java.util.HashSet<>();long cursor=0;int limit=100;
        for(int page=0;page<10000;page++){
            JSONObject result;
            while(true){try{result=source.load("/v1/proposals?cursor="+cursor+"&limit="+limit+"&epoch="+URLEncoder.encode(epoch,"UTF-8"));break;}catch(Api.Failure error){if(!error.code.equals("RESPONSE_TOO_LARGE")||limit==1)throw error;limit=Math.max(1,limit/2);}}
            if(!epoch.equals(result.getString("epoch")))throw new Api.Failure("SYNC_RESET_REQUIRED",409);
            Object nextValue=result.get("cursor");if(!(nextValue instanceof Number)||((Number)nextValue).doubleValue()!=Math.rint(((Number)nextValue).doubleValue()))throw new Api.Failure("INVALID_RESPONSE",0);long next=((Number)nextValue).longValue();
            JSONArray values=result.getJSONArray("proposals");if(next<cursor||(values.length()>0&&next<=cursor)||!(result.get("has_more") instanceof Boolean)||(result.getBoolean("has_more")&&values.length()==0))throw new Api.Failure("INVALID_RESPONSE",0);
            for(int i=0;i<values.length();i++){JSONObject proposal=values.getJSONObject(i);RecordProtocol.validateProposal(proposal);if(!seen.add(proposal.getString("id")))throw new Api.Failure("INVALID_RESPONSE",0);collected.put(proposal);}
            cursor=next;if(!result.getBoolean("has_more"))return collected;
        }throw new Api.Failure("TOO_MANY_PAGES",0);
    }
    private void guardAction(Api api,JSONObject entry)throws Exception {
        String path=entry.getString("path");JSONObject body=entry.getJSONObject("body");
        if(path.startsWith("/v1/proposals/")&&path.endsWith("/decision")&&"confirm".equals(body.optString("decision"))){
            String proposalId=path.substring("/v1/proposals/".length(),path.length()-"/decision".length());JSONArray current=loadProposals(api,store.epoch());
            for(int i=0;i<current.length();i++){JSONObject proposal=current.getJSONObject(i);if(proposalId.equals(proposal.getString("id"))){if(!RecordProtocol.canConfirm(proposal,store.records()))throw new Api.Failure("READ_ONLY_RECORD_TYPE",409);return;}}
            throw new Api.Failure("PROPOSAL_NOT_AVAILABLE",409);
        }
    }
    static String readable(Exception error) {
        if (error instanceof Api.Failure) {
            Api.Failure failure = (Api.Failure) error;
            if(failure.code.equals("OCR_REQUIRED"))return "这是扫描PDF，尚需OCR识别后核对；原文件已保留。";
            if(failure.code.equals("BILL_REVISION_CONFLICT")||failure.code.equals("BILL_LEDGER_CHANGED"))return "账单草案或账目版本已变化，请读取最新摘要重新核对。旧确认不会覆盖新内容。";
            if (failure.code.equals("LIFE_BRANCH_TOO_LARGE")) return "分支内容过大，尚未更改任何记录。请选择更小的分支重新预览；不会截断确认内容。";
            if (failure.status == 426 || failure.code.equals("UNSUPPORTED_PROTOCOL") || failure.code.equals("RECORD_TYPE_UNSUPPORTED") || failure.code.equals("CONTENT_VERSION_UNSUPPORTED")) return "当前版本无法完整理解后台内容，请升级应用后重试。原缓存、游标和待同步命令均已保留。";
            if (failure.code.equals("SYNC_RESET_REQUIRED") || failure.code.equals("CURSOR_AHEAD")) return "后台历史已改变；旧缓存和命令已保留。请在更多中核对并重新拉取。";
            if (failure.status == 401) return "设备凭据失效或已撤销，请在更多中重新配置。待同步内容已保留。";
            return "服务返回 " + failure.code + "；本地内容已保留。";
        }
        if (error instanceof IllegalArgumentException || error instanceof IllegalStateException) return error.getMessage();
        if (error instanceof java.io.IOException) return "无法连接后台。可以继续查看和编辑本地内容，稍后再同步。";
        return "同步未完成，本地内容已保留；请检查设置后重试。";
    }
}
