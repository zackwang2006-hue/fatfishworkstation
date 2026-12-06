package cn.jingjing.workstation;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import org.json.*;
import java.io.*;
import java.net.HttpURLConnection;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Only an explicit stop/transcribe or recovery action can cross the ASR start boundary. */
final class VoiceService {
    private static VoiceService instance;
    static synchronized VoiceService get(Context context) throws Exception { if(instance==null)instance=new VoiceService(context.getApplicationContext());return instance; }
    final ChatService chat;
    final VoiceRepository repo;
    final File directory;
    final Handler main=new Handler(Looper.getMainLooper());
    final ExecutorService executor=Executors.newSingleThreadExecutor();
    private final ScheduledExecutorService maintenance=Executors.newSingleThreadScheduledExecutor();
    final Set<Runnable> listeners=new CopyOnWriteArraySet<>();
    final AtomicBoolean busy=new AtomicBoolean();
    private volatile HttpURLConnection uploadConnection;
    private String recordingId="";
    private VoiceService(Context context) throws Exception { chat=ChatService.get(context);repo=new VoiceRepository(chat.engine.store);directory=new File(context.getCacheDir(),"voice-input");if(!directory.isDirectory()&&!directory.mkdirs())throw new IOException("无法建立录音临时目录");startupCleanup();maintenance.scheduleWithFixedDelay(()->{try{expireAudio(System.currentTimeMillis());}catch(Exception ignored){}},60,60,TimeUnit.SECONDS); }
    String credential() { try {String token=chat.engine.settings.token();return token.isEmpty()?repo.meta(chat.scope(),chat.epoch(),"last-credential",""):AgentProtocol.digest(token);}catch(Exception e){return "";} }
    String device(String scope,String epoch,String credential) { return repo.meta(scope,epoch,"identity:"+credential,""); }
    JSONObject cachedState(String scope,String epoch,String credential) throws Exception {String value=repo.meta(scope,epoch,"state:"+credential,"");return value.isEmpty()?null:new JSONObject(value);}
    boolean current(String scope,String epoch,String credential,String device) {try{guard(scope,epoch,credential,device);return true;}catch(Exception e){return false;}}
    void guard(String scope,String epoch,String credential,String device) throws Exception {
        String token=chat.engine.settings.token();
        if(token.isEmpty()||epoch.isEmpty()||!scope.equals(chat.scope())||!epoch.equals(chat.epoch())||!AgentProtocol.digest(token).equals(credential)||!device.isEmpty()&&!device.equals(device(scope,epoch,credential)))throw new Api.Failure("VOICE_IDENTITY_CHANGED",409);
    }
    void guard(JSONObject session) throws Exception {guard(session.getString("scope"),session.getString("epoch"),session.getString("credential_sha256"),session.getString("device_id"));}
    private Api api(JSONObject session) throws Exception {guard(session);return new Api(session.getString("scope"),chat.engine.settings.token());}
    private void guardApi(Api api,JSONObject session) throws Exception {guard(session);if(!api.token.equals(chat.engine.settings.token()))throw new Api.Failure("VOICE_IDENTITY_CHANGED",409);}
    interface Loaded {void ready(JSONObject state,Exception error);}
    void load(String scope,String epoch,String credential,Loaded loaded) {
        executor.execute(()->{JSONObject state=null;Exception failure=null;try{
            guard(scope,epoch,credential,"");Api api=new Api(scope,chat.engine.settings.token());JSONObject capabilities=api.call("/v1/capabilities",null);RecordProtocol.validateCapabilities(capabilities);JSONObject voice=capabilities.optJSONObject("voice");if(voice==null||voice.length()!=1||voice.optDouble("version")!=1)throw new Api.Failure("VOICE_UNSUPPORTED",426);
            state=api.call("/v1/voice/state?epoch="+ChatService.q(epoch),null);VoiceProtocol.state(state,epoch);
            synchronized(chat.engine.store){guard(scope,epoch,credential,"");if(!api.token.equals(chat.engine.settings.token()))throw new Api.Failure("VOICE_IDENTITY_CHANGED",409);repo.setMeta(scope,epoch,"identity:"+credential,state.getString("device_id"));repo.setMeta(scope,epoch,"last-credential",credential);repo.setMeta(scope,epoch,"state:"+credential,state.toString());}
        }catch(Exception e){failure=e;try{state=cachedState(scope,epoch,credential);}catch(Exception ignored){}}JSONObject result=state;Exception error=failure;main.post(()->loaded.ready(result,error));});
    }
    void notifyUi(){main.post(()->{for(Runnable listener:listeners)listener.run();});}
    JSONObject begin(String scope,String epoch,String credential,String device,String conversation,String provider) throws Exception {
        synchronized(chat.engine.store){guard(scope,epoch,credential,device);JSONObject state=cachedState(scope,epoch,credential);if(state==null)throw new Api.Failure("VOICE_NOT_CONFIGURED",0);boolean configured=false;JSONArray providers=state.getJSONArray("providers");for(int i=0;i<providers.length();i++){JSONObject p=providers.getJSONObject(i);if(p.getString("id").equals(provider)&&p.getBoolean("configured"))configured=true;}if(!configured)throw new Api.Failure("VOICE_NOT_CONFIGURED",0);
            if(!recordingId.isEmpty())throw new IllegalStateException("已有录音正在进行。");
            for(JSONObject old:repo.sessions(scope,epoch,device))if(!old.optBoolean("cancelled")&&!VoiceProtocol.terminal(old.optString("state"))&&!old.optBoolean("applied"))throw new Api.Failure("VOICE_BUSY",409);
            String id=UUID.randomUUID().toString();JSONObject session=DraftState.object("id",id,"scope",scope,"epoch",epoch,"device_id",device,"credential_sha256",credential,"conversation_id",conversation,"provider_id",provider,"created_at",System.currentTimeMillis(),"audio_file",id+".wav","state","recording","text","","transcript_received",false,"edited",false,"cancelled",false,"applied",false,"base_draft",DraftState.copy(chat.composer(scope,epoch,conversation)),"create_request_id",UUID.randomUUID().toString(),"upload_request_id",UUID.randomUUID().toString(),"start_request_id",UUID.randomUUID().toString(),"cancel_request_id",UUID.randomUUID().toString(),"receipts",new JSONObject(),"attempts",new JSONObject(),"body",JSONObject.NULL,"task",JSONObject.NULL,"error","","samples",0);
            repo.activate(scope,epoch,device,session);recordingId=id;return session;
        }
    }
    File audioFile(JSONObject session) throws Exception {String name=session.getString("audio_file");if(!name.matches("[A-Za-z0-9_-]{1,100}\\.wav"))throw new IllegalStateException("录音缓存名称无效");File file=new File(directory,name);if(!file.getCanonicalFile().getParentFile().equals(directory.getCanonicalFile()))throw new IllegalStateException("录音缓存路径无效");return file;}
    JSONObject latest(JSONObject key) throws Exception {return repo.session(key.getString("scope"),key.getString("epoch"),key.getString("device_id"),key.getString("id"));}
    private void save(JSONObject session) throws Exception {repo.save(session.getString("scope"),session.getString("epoch"),session.getString("device_id"),session);}
    private boolean cleanup(JSONObject session) throws Exception {File file=audioFile(session);boolean removed=!file.exists()||file.delete();session.put("local_audio_deleted",removed);return removed;}
    void recorded(JSONObject key,File file,int samples,String error) {
        synchronized(chat.engine.store){recordingId="";try{JSONObject session=latest(key);if(session==null)return;session.put("samples",samples);
            if(file==null||session.optBoolean("cancelled")||!current(session.getString("scope"),session.getString("epoch"),session.getString("credential_sha256"),session.getString("device_id"))) {session.put("cancelled",true).put("state","cancelled").put("error",error.isEmpty()?"录音已停止，未上传。":error);cleanup(session);save(session);notifyUi();return;}
            if(samples<1600||samples>960000||file.length()!=44L+samples*2){session.put("state","failed").put("error","录音须为100毫秒到60秒，请重新录音。");cleanup(session);save(session);notifyUi();return;}
            session.put("body",DraftState.object("epoch",session.getString("epoch"),"request_id",session.getString("create_request_id"),"task_id",session.getString("id"),"provider_id",session.getString("provider_id"),"audio_sha256",hash(file),"audio_bytes",file.length(),"language",JSONObject.NULL)).put("state","creating");VoiceProtocol.mutation("create",session.getJSONObject("body"));save(session);
        }catch(Exception e){failure(key,e);} }
        execute(key,()->{JSONObject session=latest(key);if(session==null||session.optBoolean("cancelled"))return;Api api=api(session);post(api,session,"create");upload(api,session);post(api,session,"start");fetch(api,session);});
    }
    interface Work {void run() throws Exception;}
    private void execute(JSONObject key,Work work){if(!busy.compareAndSet(false,true))return;notifyUi();executor.execute(()->{try{work.run();}catch(Exception e){failure(key,e);}finally{busy.set(false);notifyUi();}});}
    private void failure(JSONObject key,Exception error){try{synchronized(chat.engine.store){JSONObject session=latest(key);if(session==null)return;session.put("error",VoiceProtocol.readable(error));if(error instanceof Api.Failure&&((Api.Failure)error).status==404)session.put("lookup_missing",true);if(!VoiceProtocol.terminal(session.getString("state")))session.put("state","unknown");save(session);}}catch(Exception ignored){}notifyUi();}
    private JSONObject currentForMutation(Api api,JSONObject key) throws Exception {JSONObject session=latest(key);guardApi(api,session);if(session.optBoolean("cancelled"))throw new IllegalStateException("已请求取消，不会继续上传或开始识别。");return session;}
    private void attempted(JSONObject session,String operation) throws Exception {JSONObject attempts=session.getJSONObject("attempts");attempts.put(operation,attempts.optInt(operation)+1);if(!operation.equals("cancel"))session.put("state",operation.equals("create")?"creating":operation.equals("upload")?"uploading":"starting");save(session);notifyUi();}
    private void accepted(Api api,JSONObject key,String operation,JSONObject receipt) throws Exception {
        synchronized(chat.engine.store){JSONObject session=latest(key);guardApi(api,session);String request=session.getString(operation+"_request_id");VoiceProtocol.receipt(receipt,session.getString("epoch"),session.getString("device_id"),request,session.getString("id"),operation);JSONObject receipts=session.getJSONObject("receipts"),old=receipts.optJSONObject(operation);if(old!=null&&!DraftState.equal(old,receipt))VoiceProtocol.invalid();receipts.put(operation,receipt);save(session);}
    }
    private void post(Api api,JSONObject key,String operation) throws Exception {
        JSONObject session;synchronized(chat.engine.store){session=operation.equals("cancel")?latest(key):currentForMutation(api,key);guardApi(api,session);attempted(session,operation);}
        JSONObject body=operation.equals("create")?session.getJSONObject("body"):DraftState.object("epoch",session.getString("epoch"),"request_id",session.getString(operation+"_request_id"));VoiceProtocol.mutation(operation,body);
        String path=operation.equals("create")?"/v1/voice/tasks":"/v1/voice/tasks/"+session.getString("id")+"/"+operation;
        accepted(api,session,operation,api.call(path,body));
    }
    private void upload(Api api,JSONObject key) throws Exception {
        JSONObject session;synchronized(chat.engine.store){session=currentForMutation(api,key);File local=audioFile(session);if(!local.isFile()||System.currentTimeMillis()-session.getLong("created_at")>600000)throw new Api.Failure("VOICE_AUDIO_EXPIRED",410);if(local.length()!=session.getJSONObject("body").getLong("audio_bytes")||!hash(local).equals(session.getJSONObject("body").getString("audio_sha256")))throw new Api.Failure("VOICE_AUDIO_HASH_MISMATCH",0);attempted(session,"upload");}
        HttpURLConnection connection=api.binaryConnection("/v1/voice/tasks/"+session.getString("id")+"/audio?epoch="+ChatService.q(session.getString("epoch"))+"&request_id="+ChatService.q(session.getString("upload_request_id")));uploadConnection=connection;
        try{connection.setRequestMethod("PUT");connection.setDoOutput(true);connection.setRequestProperty("Content-Type","audio/wav");connection.setFixedLengthStreamingMode(audioFile(session).length());try(InputStream input=new FileInputStream(audioFile(session));OutputStream output=connection.getOutputStream()){byte[] buffer=new byte[8192];int count;while((count=input.read(buffer))!=-1){synchronized(chat.engine.store){currentForMutation(api,session);}output.write(buffer,0,count);}}
            int code=connection.getResponseCode();InputStream stream=code>=200&&code<300?connection.getInputStream():connection.getErrorStream();ByteArrayOutputStream bytes=new ByteArrayOutputStream();if(stream!=null)try(InputStream input=stream){byte[] block=new byte[4096];int count;while((count=input.read(block))!=-1){if(bytes.size()+count>65536)VoiceProtocol.invalid();bytes.write(block,0,count);}}JSONObject response=new JSONObject(bytes.toString("UTF-8"));if(code<200||code>=300)throw new Api.Failure(response.optString("error","VOICE_UPLOAD_INTERRUPTED"),code);accepted(api,session,"upload",response);
        }finally{uploadConnection=null;connection.disconnect();}
    }
    private JSONObject fetch(Api api,JSONObject key) throws Exception {
        guardApi(api,key);JSONObject response=api.call("/v1/voice/tasks/"+key.getString("id")+"?epoch="+ChatService.q(key.getString("epoch")),null);VoiceProtocol.exact(response,"epoch","device_id","task");JSONObject task=response.getJSONObject("task");VoiceProtocol.task(task);
        synchronized(chat.engine.store){JSONObject session=latest(key);guardApi(api,session);if(!response.getString("epoch").equals(session.getString("epoch"))||!response.getString("device_id").equals(session.getString("device_id"))||!task.getString("id").equals(session.getString("id"))||!task.getString("epoch").equals(session.getString("epoch"))||!task.getString("device_id").equals(session.getString("device_id"))||!task.getString("provider_id").equals(session.getString("provider_id")))VoiceProtocol.invalid();JSONObject body=session.getJSONObject("body"),audio=task.getJSONObject("audio");if(!audio.getString("sha256").equals(body.getString("audio_sha256"))||audio.getLong("bytes")!=body.getLong("audio_bytes")||!Objects.equals(task.opt("language"),body.opt("language")))VoiceProtocol.invalid();
            JSONObject old=session.optJSONObject("task");if(old!=null){if(old.getLong("version")>task.getLong("version"))return old;if(old.getLong("version")==task.getLong("version")&&!DraftState.equal(old,task)||old.getLong("created_at")!=task.getLong("created_at")||VoiceProtocol.terminal(old.getString("status"))&&!DraftState.equal(old,task))VoiceProtocol.invalid();}
            session.put("lookup_missing",false).put("task",task).put("state",task.getString("status")).put("error",task.isNull("error")?"":VoiceProtocol.readable(new Api.Failure(task.getJSONObject("error").getString("code"),0)));
            if(task.getString("status").equals("completed")&&!session.optBoolean("transcript_received")&&!session.optBoolean("cancelled")){session.put("text",task.getString("text")).put("transcript_received",true);}
            if(VoiceProtocol.terminal(task.getString("status")))cleanup(session);save(session);notifyUi();return task;
        }
    }
    void poll(JSONObject key){if(key==null||key.isNull("body")||!current(key.optString("scope"),key.optString("epoch"),key.optString("credential_sha256"),key.optString("device_id")))return;execute(key,()->fetch(api(key),key));}
    void resume(JSONObject key){execute(key,()->{JSONObject session=latest(key);Api api=api(session);JSONObject task;try{task=fetch(api,session);}catch(Api.Failure error){if(error.status!=404)throw error;if(session.optBoolean("cancelled"))return;post(api,session,"create");task=fetch(api,session);}session=latest(key);if(session.optBoolean("cancelled")){if(!VoiceProtocol.terminal(task.getString("status")))post(api,session,"cancel");fetch(api,session);return;}if(task.getString("status").equals("awaiting_upload")){upload(api,session);task=fetch(api,session);}if(task.getString("status").equals("ready"))post(api,session,"start");fetch(api,session);});}
    void cancel(JSONObject key,String reason){try{synchronized(chat.engine.store){JSONObject session=latest(key);if(session==null)return;session.put("cancelled",true).put("error",reason);if(session.isNull("body"))session.put("state","cancelled");cleanup(session);save(session);}}catch(Exception e){failure(key,e);}HttpURLConnection connection=uploadConnection;if(connection!=null)connection.disconnect();notifyUi();executor.execute(()->{try{JSONObject session=latest(key);if(session!=null&&!session.isNull("body")){Api api=api(session);post(api,session,"cancel");fetch(api,session);}}catch(Exception e){failure(key,e);}});}
    void edit(JSONObject key,String text) throws Exception {synchronized(chat.engine.store){JSONObject session=latest(key);if(!session.getString("credential_sha256").equals(key.getString("credential_sha256")))throw new Api.Failure("VOICE_IDENTITY_CHANGED",409);if(!session.getString("state").equals("completed")||session.optBoolean("cancelled")||session.optBoolean("applied"))throw new IllegalStateException("当前转写只读保留。");// Local editor keeps the complete draft, including text too long to send; apply validates the chat limit.
            session.put("text",text).put("edited",true).put("saved_at",System.currentTimeMillis());save(session);}}
    void rebase(JSONObject key,JSONObject reviewedDraft) throws Exception {synchronized(chat.engine.store){JSONObject session=latest(key);guard(session);if(session.optBoolean("applied")||session.optBoolean("cancelled"))throw new IllegalStateException("当前转写不能重新绑定。");JSONObject current=chat.composer(session.getString("scope"),session.getString("epoch"),session.getString("conversation_id"));if(!DraftState.equal(current,reviewedDraft))throw new IllegalStateException("聊天草稿在确认期间已改变，请重新核对。");session.put("base_draft",DraftState.copy(reviewedDraft));save(session);}notifyUi();}
    JSONObject apply(JSONObject key) throws Exception {synchronized(chat.engine.store){JSONObject session=latest(key);guard(session);for(String field:new String[]{"scope","epoch","device_id","credential_sha256","conversation_id","id"})if(!session.getString(field).equals(key.getString(field)))throw new Api.Failure("VOICE_IDENTITY_CHANGED",409);if(!session.optBoolean("applied")&&(!session.getString("text").equals(key.getString("text"))||!DraftState.equal(session.getJSONObject("base_draft"),key.getJSONObject("base_draft"))||!DraftState.equal(session.getJSONObject("task"),key.getJSONObject("task"))))throw new IllegalStateException("转写内容或草稿基准已变化，请重新核对完整文字。");JSONObject result=repo.apply(session.getString("scope"),session.getString("epoch"),session.getString("device_id"),session.getString("id"),session.getString("credential_sha256"));chat.notifyUi();notifyUi();return result;}}
    void expireAudio(long now) throws Exception {boolean changed=false;synchronized(chat.engine.store){List<JSONObject> cached=new ArrayList<>();try(android.database.Cursor rows=chat.engine.store.getReadableDatabase().rawQuery("SELECT value FROM chat_meta WHERE substr(name,1,14)='voice:session:'",null)){while(rows.moveToNext())cached.add(new JSONObject(rows.getString(0)));}for(JSONObject session:cached){if(!session.getString("id").equals(recordingId)&&now-session.getLong("created_at")>=600000&&audioFile(session).exists()){cleanup(session);save(session);changed=true;}}}if(changed)notifyUi();}
    void foreground(){executor.execute(()->{try{expireAudio(System.currentTimeMillis());}catch(Exception ignored){}});}
    private static String hash(File file) throws Exception {MessageDigest digest=MessageDigest.getInstance("SHA-256");try(InputStream stream=new FileInputStream(file)){byte[] block=new byte[8192];int count;while((count=stream.read(block))!=-1)digest.update(block,0,count);}StringBuilder result=new StringBuilder();for(byte b:digest.digest())result.append(String.format("%02x",b&255));return result.toString();}
    private void startupCleanup() throws Exception {
        HashSet<String> retained=new HashSet<>();synchronized(chat.engine.store){List<JSONObject> cached=new ArrayList<>();try(android.database.Cursor rows=chat.engine.store.getReadableDatabase().rawQuery("SELECT value FROM chat_meta WHERE substr(name,1,14)='voice:session:'",null)){while(rows.moveToNext())cached.add(new JSONObject(rows.getString(0)));}for(JSONObject session:cached){if(session.getString("state").equals("recording")){session.put("state","interrupted").put("cancelled",true).put("error","上次录音随进程停止，未自动继续录音或上传。");cleanup(session);save(session);}else if(VoiceProtocol.terminal(session.getString("state"))||session.optBoolean("cancelled")||System.currentTimeMillis()-session.getLong("created_at")>600000){cleanup(session);save(session);}else retained.add(session.getString("audio_file"));}}
        File[] files=directory.listFiles();if(files!=null)for(File file:files)if(file.isFile()&&file.getName().matches("[A-Za-z0-9_-]{1,100}\\.wav")&&!retained.contains(file.getName()))file.delete();
    }
}
