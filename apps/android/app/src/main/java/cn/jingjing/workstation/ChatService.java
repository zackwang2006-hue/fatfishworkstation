package cn.jingjing.workstation;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import org.json.*;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Durable event polling is chat v1's resumable streaming transport. */
final class ChatService {
    private static ChatService instance;
    static synchronized ChatService get(Context c){if(instance==null)instance=new ChatService(SyncEngine.get(c));return instance;}
    final SyncEngine engine;final ChatRepository repo;final AgentService agent;final MemoryService memory;final Handler main=new Handler(Looper.getMainLooper());
    final List<Runnable> listeners=new CopyOnWriteArrayList<>();final ExecutorService executor=Executors.newSingleThreadExecutor();
    final AtomicBoolean busy=new AtomicBoolean();volatile String message="聊天历史保存在本机";volatile String paused="";
    private final Set<String> verifiedAttachments=new HashSet<>();private int foreground,failures;private long nextAttempt;private String lastScope="",lastEpoch="";private final Runnable tick=()->sync(false);
    ChatService(SyncEngine e){engine=e;repo=new ChatRepository(e.store);agent=new AgentService(this);memory=new MemoryService(this);}
    String scope(){return engine.settings.url();}String epoch(){return engine.store.meta("server","").equals(scope())?engine.store.epoch():"";}
    void enter(){if(foreground==0)agent.foregroundEntered();foreground++;request();}void leave(){foreground=Math.max(0,foreground-1);if(foreground==0)main.removeCallbacks(tick);}
    void notifyUi(){main.post(()->{for(Runnable l:listeners)l.run();});}
    void request(){main.post(()->{main.removeCallbacks(tick);if(foreground>0&&!busy.get())main.postDelayed(tick,Math.max(0,nextAttempt-System.currentTimeMillis()));});}
    void refresh(){paused="";agent.resetPause();memory.resetPause();failures=0;nextAttempt=0;request();}
    private boolean current(String scope,String epoch){return scope.equals(scope())&&epoch.equals(epoch());}
    static String q(String x)throws Exception{return URLEncoder.encode(x,"UTF-8");}
    private void requireCapabilities(Api api,String epoch)throws Exception{JSONObject c=api.call("/v1/capabilities",null);JSONObject value=c.optJSONObject("chat");double version=value==null?0:value.optDouble("version",0);if(value==null||!(value.opt("version") instanceof Number)||(version!=1&&version!=2))throw new Api.Failure("CHAT_UNSUPPORTED",426);agent.capabilities(api.base,epoch,c);memory.capabilities(c);}
    void pull(Api api,String epoch)throws Exception{
        for(int i=0;i<100000;i++){String cursor=repo.meta(api.base,epoch,"cursor","0");JSONObject p=api.call("/v1/chat/changes?epoch="+q(epoch)+"&cursor="+cursor+"&limit=100",null);repo.changes(api.base,epoch,p);notifyUi();if(!p.getBoolean("has_more"))return;}throw new Api.Failure("CHAT_HISTORY_TOO_LARGE",0);
    }
    private void pollRuns(Api api,String epoch)throws Exception{
        for(JSONObject run:repo.items(api.base,epoch,"run")){if(ChatProtocol.terminal(run.getString("status"))&&Long.parseLong(repo.meta(api.base,epoch,"event:"+run.getString("id"),"0"))>=run.getLong("last_event_seq"))continue;String id=run.getString("id");for(int i=0;i<10000;i++){JSONObject p=api.call("/v1/chat/runs/"+id+"/events?epoch="+q(epoch)+"&cursor="+repo.meta(api.base,epoch,"event:"+id,"0")+"&limit=100",null);repo.events(api.base,epoch,id,p);if(!p.getBoolean("has_more"))break;if(i==9999)throw new Api.Failure("CHAT_EVENTS_TOO_LARGE",0);}}
    }
    private void providers(Api api,String epoch)throws Exception{JSONObject result=api.call("/v1/chat/providers?epoch="+q(epoch),null);if(!epoch.equals(result.getString("epoch")))throw new Api.Failure("SYNC_RESET_REQUIRED",409);JSONArray providers=result.getJSONArray("providers");for(int i=0;i<providers.length();i++){JSONObject p=providers.getJSONObject(i);ChatProtocol.id(p,"id");ChatProtocol.text(p,"name",500);if(!(p.get("configured") instanceof Boolean)||!(p.getJSONObject("capabilities").get("text") instanceof Boolean))ChatProtocol.invalid();}repo.setMeta(api.base,epoch,"providers",providers.toString());}
    JSONArray providers()throws Exception{return new JSONArray(repo.meta(scope(),epoch(),"providers","[]"));}
    private String conversation(JSONObject request){String path=request.optString("path");String[] bits=path.split("/");return path.startsWith("/v1/chat/conversations/")&&bits.length>=5?bits[4]:request.optJSONObject("body").optString("conversation_id","");}
    private boolean dependencyReady(String scope,String epoch,JSONObject request)throws Exception{String path=request.getString("path"),id=conversation(request);if(path.endsWith("/messages")){JSONObject c=repo.item(scope,epoch,"conversation",id);if(c==null)return false;if(repo.item(scope,epoch,"message",request.getJSONObject("body").getString("message_id"))!=null)return true;if(!c.isNull("active_run_id")){JSONObject run=repo.item(scope,epoch,"run",c.getString("active_run_id"));if(run==null||!ChatProtocol.terminal(run.getString("status")))return false;}JSONArray files=request.getJSONObject("body").getJSONArray("attachments");for(int i=0;i<files.length();i++)if(!engine.attachments.remoteReady(files.getString(i),epoch,scope))return false;}return true;}
    private static boolean pause(Exception error){if(error instanceof JSONException)return true;if(!(error instanceof Api.Failure))return false;Api.Failure e=(Api.Failure)error;return e.status==401||e.status==403||e.status==426||Arrays.asList("SYNC_RESET_REQUIRED","EPOCH_REQUIRED","CURSOR_AHEAD","INVALID_CHAT_RESPONSE","INVALID_RESPONSE").contains(e.code);}
    void sync(boolean manual){
        final String scope=scope(),epoch=epoch();if(!scope.equals(lastScope)||!epoch.equals(lastEpoch)){paused="";failures=0;nextAttempt=0;lastScope=scope;lastEpoch=epoch;}
        if(foreground<=0&&!manual)return;if(!paused.isEmpty()||epoch.isEmpty()||!engine.settings.hasToken()){message=epoch.isEmpty()?"请先在更多中配置设备并完成首次同步；本机聊天草稿仍保留。":paused.isEmpty()?"设备未登录，离线历史仍可查看。":paused;notifyUi();nextAttempt=System.currentTimeMillis()+2000;request();return;}
        if(!busy.compareAndSet(false,true))return;
        executor.execute(()->{try{Api api;synchronized(engine.store){if(!current(scope,epoch))return;api=new Api(scope,engine.settings.token());}requireCapabilities(api,epoch);pull(api,epoch);providers(api,epoch);if(!current(scope,epoch))return;
            Exception attachmentError=null;try{engine.attachments.refresh(api,epoch);}catch(Exception e){if(pause(e))throw e;attachmentError=e;}
            for(JSONObject request:repo.requests(scope,epoch,false)){
                if(!current(scope,epoch))break;if(!dependencyReady(scope,epoch,request))continue;
                String id=request.getString("request_id");repo.attempt(scope,epoch,id);
                try{JSONObject receipt=api.call(request.getString("path"),request.getJSONObject("body"));repo.result(scope,epoch,id,"acked",receipt,"");pull(api,epoch);}
                catch(Api.Failure e){if(pause(e))throw e;if(e.code.equals("CHAT_BUSY")){repo.result(scope,epoch,id,"pending",null,e.code);continue;}if(e.status>=400&&e.status<500&&e.status!=408&&e.status!=429){repo.result(scope,epoch,id,"needs_review",null,e.code);notifyUi();continue;}throw e;}
            }
            pollRuns(api,epoch);pull(api,epoch);agent.sync(api,epoch);memory.sync(api,epoch);cacheAttachments(api,epoch);
            message=attachmentError==null?"聊天已同步 · 模型登录与密钥留在服务器":"消息已同步；部分附件待重试上传";failures=0;nextAttempt=System.currentTimeMillis()+(active(scope,epoch)?350:1500);
        }catch(Exception e){message=ChatProtocol.readable(e);if(pause(e))paused=message;else{failures=Math.min(6,failures+1);nextAttempt=System.currentTimeMillis()+Math.min(60000,1000L*(1L<<failures));}}finally{busy.set(false);notifyUi();request();}});
    }
    private boolean active(String scope,String epoch)throws Exception{if(!repo.requests(scope,epoch,false).isEmpty()||agent.pending(scope,epoch)||memory.pending(scope,epoch))return true;for(JSONObject run:repo.items(scope,epoch,"run"))if(!ChatProtocol.terminal(run.getString("status")))return true;return false;}
    private void cacheAttachments(Api api,String epoch)throws Exception{HashSet<String> seen=new HashSet<>();for(JSONObject m:repo.items(api.base,epoch,"message")){JSONArray a=m.getJSONArray("attachments");for(int i=0;i<a.length();i++){String id=a.getString(i);if(!seen.add(id)||verifiedAttachments.contains(id))continue;JSONObject item=engine.attachments.item(id);if(item!=null&&engine.attachments.remoteReady(id,epoch,api.base)){if(!engine.attachments.verify(id,item.getLong("size")))engine.attachments.download(api,item);verifiedAttachments.add(id);}}}}
    JSONObject composer(String scope,String epoch,String conversation)throws Exception{JSONObject value=repo.draft(scope,epoch,"compose:"+conversation);if(value==null){value=DraftState.object("text","","attachments",new JSONArray(),"provider_id","","message_id",UUID.randomUUID().toString(),"run_id",UUID.randomUUID().toString(),"request_id",UUID.randomUUID().toString());repo.saveDraft(scope,epoch,"compose:"+conversation,value);}return value;}
    String newConversation(String title)throws Exception{String id=UUID.randomUUID().toString();localConversation(id,title);return id;}
    void localConversation(String id,String title)throws Exception{repo.saveDraft(scope(),epoch(),"conversation:"+id,DraftState.object("id",id,"title",title));composer(scope(),epoch(),id);notifyUi();}
    void send(String conversation)throws Exception{
        String s=scope(),e=epoch();JSONObject value=composer(s,e,conversation);String text=ChatProtocol.text(value,"text",16384);JSONArray attachments=value.getJSONArray("attachments");ChatProtocol.attachments(attachments);if(text.isBlank()&&attachments.length()==0)throw new IllegalArgumentException("请先写消息或选择附件。");String provider=ChatProtocol.id(value,"provider_id");
        synchronized(engine.store){android.database.sqlite.SQLiteDatabase db=engine.store.getWritableDatabase();db.beginTransaction();try{
            if(repo.item(s,e,"conversation",conversation)==null){JSONObject local=repo.draft(s,e,"conversation:"+conversation);if(local==null)throw new IllegalStateException("本机会话不存在。");JSONObject create=DraftState.object("epoch",e,"request_id","create-"+conversation,"conversation_id",conversation,"title",local.getString("title"));repo.enqueue(s,e,"/v1/chat/conversations",create);}
            JSONObject body=DraftState.object("epoch",e,"request_id",value.getString("request_id"),"message_id",value.getString("message_id"),"run_id",value.getString("run_id"),"provider_id",provider,"text",text,"attachments",attachments);repo.enqueue(s,e,"/v1/chat/conversations/"+conversation+"/messages",body);
            repo.saveDraft(s,e,"compose:"+conversation,DraftState.object("text","","attachments",new JSONArray(),"provider_id",provider,"message_id",UUID.randomUUID().toString(),"run_id",UUID.randomUUID().toString(),"request_id",UUID.randomUUID().toString()));db.setTransactionSuccessful();
        }finally{db.endTransaction();}}
        if(failures==0)nextAttempt=0;notifyUi();request();
    }
    void cancel(String run)throws Exception{repo.enqueue(scope(),epoch(),"/v1/chat/runs/"+run+"/cancel",DraftState.object("epoch",epoch(),"request_id",UUID.randomUUID().toString()));nextAttempt=0;request();}
    void retry(String run,String provider)throws Exception{repo.enqueue(scope(),epoch(),"/v1/chat/runs/"+run+"/retry",DraftState.object("epoch",epoch(),"request_id",UUID.randomUUID().toString(),"run_id",UUID.randomUUID().toString(),"provider_id",provider));nextAttempt=0;request();}
    void retryRequest(String id)throws Exception{repo.retryRequest(scope(),epoch(),id);nextAttempt=0;request();}
    void probe(String provider){final String s=scope(),e=epoch();executor.execute(()->{try{Api api;synchronized(engine.store){if(!current(s,e))return;api=new Api(s,engine.settings.token());}JSONObject r=api.call("/v1/chat/providers/"+provider+"/probe",DraftState.object("epoch",e,"request_id",UUID.randomUUID().toString()));repo.setMeta(s,e,"probe:"+provider,r.getJSONObject("result").toString());message="已取得服务器探测结果";}catch(Exception ex){message=ChatProtocol.readable(ex);}notifyUi();});}
}
