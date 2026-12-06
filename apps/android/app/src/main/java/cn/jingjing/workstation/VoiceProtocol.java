package cn.jingjing.workstation;

import org.json.*;
import java.util.*;

/** voice1 retains full tasks and receipts; mutation acceptance is never a transcript. */
final class VoiceProtocol {
    static final int MAX_AUDIO = 2097152, MAX_TEXT = 16384;
    static final String FORMAT = "wav_pcm_s16le_16000_mono";
    static final List<String> STATUSES = Arrays.asList("awaiting_upload","ready","queued","running","completed","failed","cancelled","interrupted");
    static final List<String> ERRORS = Arrays.asList("VOICE_PROVIDER_NOT_FOUND","VOICE_NOT_CONFIGURED","VOICE_INVALID_CONFIG","VOICE_AUTH_FAILED","VOICE_RATE_LIMITED","VOICE_PROVIDER_UNAVAILABLE","VOICE_PROVIDER_ERROR","VOICE_RESPONSE_INVALID","VOICE_TEXT_TOO_LARGE","VOICE_TIMEOUT","VOICE_CANCELLED","VOICE_SERVER_RESTARTED","VOICE_RESTORED","VOICE_UPLOAD_INTERRUPTED","VOICE_AUDIO_INVALID","VOICE_AUDIO_TOO_LARGE","VOICE_AUDIO_HASH_MISMATCH","VOICE_AUDIO_MISSING","VOICE_AUDIO_EXPIRED","VOICE_BUSY","VOICE_INVALID_STATE","VOICE_DEVICE_CHANGED","VOICE_CLEANUP_FAILED");
    static void invalid() throws Api.Failure { throw new Api.Failure("INVALID_VOICE_RESPONSE", 0); }
    static void exact(JSONObject value, String... keys) throws Exception { ChatProtocol.keys(value, keys); }
    static String text(JSONObject value, String key, int maximum) throws Exception { String text = ChatProtocol.text(value, key, maximum); if (text.indexOf('\0') >= 0) invalid(); return text; }
    static boolean terminal(String status) { return Arrays.asList("completed","failed","cancelled","interrupted").contains(status); }
    static void language(JSONObject value) throws Exception { if (!value.isNull("language") && (!(value.get("language") instanceof String) || !value.getString("language").matches("[a-z]{2}"))) invalid(); }
    static void mutation(String operation, JSONObject body) throws Exception {
        if (operation.equals("create")) exact(body,"epoch","request_id","task_id","provider_id","audio_sha256","audio_bytes","language"); else exact(body,"epoch","request_id");
        ChatProtocol.id(body,"epoch"); ChatProtocol.id(body,"request_id");
        if (operation.equals("create")) { ChatProtocol.id(body,"task_id"); ChatProtocol.id(body,"provider_id"); AgentProtocol.sha(body,"audio_sha256"); if (ChatProtocol.number(body,"audio_bytes",3244)>MAX_AUDIO) invalid(); language(body); }
        else if (!Arrays.asList("upload","start","cancel").contains(operation)) invalid();
    }
    static void usage(JSONObject usage) throws Exception {
        if (usage == null) return;
        exact(usage,"input_tokens","output_tokens","total_tokens","audio_seconds"); boolean any=false;
        for(String key:new String[]{"input_tokens","output_tokens","total_tokens"}) if(!usage.isNull(key)){ChatProtocol.number(usage,key,0);any=true;}
        if(!usage.isNull("audio_seconds")){Object value=usage.get("audio_seconds");if(!(value instanceof Number)||!Double.isFinite(((Number)value).doubleValue())||((Number)value).doubleValue()<0)invalid();any=true;}
        if(!any) invalid();
    }
    static void provider(JSONObject provider) throws Exception {
        exact(provider,"id","name","kind","model","configured"); ChatProtocol.id(provider,"id");
        if(!provider.getString("kind").equals("openai_transcription")||!(provider.get("configured") instanceof Boolean)||text(provider,"name",200).isBlank()||text(provider,"model",200).isBlank())invalid();
    }
    static void state(JSONObject state,String epoch) throws Exception {
        exact(state,"epoch","device_id","providers","configuration_error","limits"); ChatProtocol.id(state,"device_id"); ChatProtocol.id(state,"epoch"); if(!epoch.equals(state.getString("epoch")))invalid();
        if(!state.isNull("configuration_error")&&!state.get("configuration_error").equals("VOICE_INVALID_CONFIG"))invalid();
        JSONArray providers=state.getJSONArray("providers");HashSet<String> ids=new HashSet<>();for(int i=0;i<providers.length();i++){JSONObject p=providers.getJSONObject(i);provider(p);if(!ids.add(p.getString("id")))invalid();}
        JSONObject limits=state.getJSONObject("limits");String[] names={"max_audio_bytes","min_duration_ms","max_duration_ms","sample_rate","channels","bits_per_sample","max_text_bytes","max_task_ms","audio_retention_ms"};long[] expected={MAX_AUDIO,100,60000,16000,1,16,MAX_TEXT,120000,600000};exact(limits,names);for(int i=0;i<names.length;i++)if(ChatProtocol.number(limits,names[i],0)!=expected[i])invalid();
    }
    static void receipt(JSONObject receipt,String epoch,String device,String request,String task,String operation) throws Exception {
        exact(receipt,"epoch","device_id","request_id","task_id","operation","accepted");
        for(String key:new String[]{"epoch","device_id","request_id","task_id"})ChatProtocol.id(receipt,key);
        if(!Boolean.TRUE.equals(receipt.get("accepted"))||!Arrays.asList("create","upload","start","cancel").contains(receipt.getString("operation")))invalid();
        if(epoch!=null&&(!epoch.equals(receipt.getString("epoch"))||!device.equals(receipt.getString("device_id"))||!request.equals(receipt.getString("request_id"))||!task.equals(receipt.getString("task_id"))||!operation.equals(receipt.getString("operation"))))invalid();
    }
    static void task(JSONObject task) throws Exception {
        exact(task,"id","version","created_at","updated_at","device_id","epoch","provider_id","language","audio","status","text","error","usage","started_at","finished_at","audio_state","audio_deleted_at");
        for(String key:new String[]{"id","device_id","epoch","provider_id"})ChatProtocol.id(task,key);
        ChatProtocol.number(task,"version",1);long created=ChatProtocol.number(task,"created_at",0);ChatProtocol.number(task,"updated_at",created);language(task);
        String status=task.getString("status"),audioState=task.getString("audio_state");if(!STATUSES.contains(status)||!Arrays.asList("not_uploaded","temporary","deleted").contains(audioState))invalid();
        JSONObject audio=task.getJSONObject("audio");exact(audio,"format","sha256","bytes","sample_count","duration_ms");if(!FORMAT.equals(audio.get("format")))invalid();AgentProtocol.sha(audio,"sha256");long bytes=ChatProtocol.number(audio,"bytes",3244);if(bytes>MAX_AUDIO)invalid();
        if(audio.isNull("sample_count")){if(!audio.isNull("duration_ms"))invalid();}else{long samples=ChatProtocol.number(audio,"sample_count",1600);if(samples>960000||bytes!=44+samples*2||ChatProtocol.number(audio,"duration_ms",100)!=(samples+15)/16)invalid();}
        for(String key:new String[]{"started_at","finished_at","audio_deleted_at"})if(!task.isNull(key))ChatProtocol.number(task,key,created);
        if(audioState.equals("temporary")&&audio.isNull("sample_count")||audioState.equals("deleted")&&task.isNull("audio_deleted_at")||!audioState.equals("deleted")&&!task.isNull("audio_deleted_at"))invalid();
        if(!task.isNull("error")){JSONObject error=task.getJSONObject("error");exact(error,"code","retryable");if(!ERRORS.contains(error.getString("code"))||!Boolean.FALSE.equals(error.get("retryable")))invalid();}
        usage(task.isNull("usage")?null:task.getJSONObject("usage"));
        if(status.equals("completed")){text(task,"text",MAX_TEXT);if(!task.isNull("error")||audio.isNull("sample_count")||task.isNull("started_at"))invalid();}else if(!task.isNull("text"))invalid();
        if(terminal(status)){if(task.isNull("finished_at")||!audioState.equals("deleted")||!status.equals("completed")&&task.isNull("error"))invalid();}
        else if(!task.isNull("finished_at")||!task.isNull("error")||!task.isNull("usage"))invalid();
        if(status.equals("awaiting_upload")&&(!audio.isNull("sample_count")||!audioState.equals("not_uploaded")||!task.isNull("started_at")))invalid();
        if(Arrays.asList("ready","queued","running").contains(status)&&(audio.isNull("sample_count")||!audioState.equals("temporary")))invalid();
        if(status.equals("running")&&task.isNull("started_at"))invalid();
    }
    static String stateLabel(String value){switch(value){case "recording":return "正在录音";case "creating":return "正在登记原转写任务";case "uploading":return "正在上传这次录音";case "starting":return "正在请求语音识别";case "awaiting_upload":return "等待原录音上传";case "ready":return "录音已校验，尚未调用识别";case "queued":return "等待识别";case "running":return "正在识别";case "completed":return "转写已完成，请核对全文";case "failed":return "转写未完成，不会自动重新识别";case "cancelled":return "任务已取消";case "interrupted":return "任务已中断，不会自动重新识别";case "unknown":return "网络结果未知，原请求已保留";default:return value;}}
    static String readable(Exception error){String code=error instanceof Api.Failure?((Api.Failure)error).code:error instanceof JSONException?"INVALID_VOICE_RESPONSE":error instanceof IllegalArgumentException||error instanceof IllegalStateException?error.getMessage():"VOICE_NETWORK_ERROR";if(code==null)return "语音操作未完成，原文字仍保留。";switch(code){
        case "VOICE_NOT_CONFIGURED":case "VOICE_PROVIDER_NOT_FOUND":case "VOICE_INVALID_CONFIG":return "服务器尚未配置可用的语音识别提供方；聊天模型或 Codex 登录不等于语音识别。";
        case "VOICE_AUTH_FAILED":return "服务器语音识别凭据无效，请在服务器配置；手机不保存模型密钥。";
        case "VOICE_DEVICE_CHANGED":case "VOICE_IDENTITY_CHANGED":return "后台、历史或设备身份已变化；本次录音已停止，旧文字只读保留，未转发到新身份。";
        case "VOICE_BUSY":return "此设备已有未完成转写，请先查询原任务或取消它。";
        case "VOICE_NETWORK_ERROR":return "连接中断或结果未知。请查询并恢复原请求；不会自动创建新任务或重复付费识别。";
        case "VOICE_TIMEOUT":case "VOICE_SERVER_RESTARTED":case "VOICE_RESTORED":return "转写已中断。原文字保留，若需要重新识别，请明确开始新录音。";
        case "VOICE_RATE_LIMITED":return "语音识别额度或频率受限，未自动重试；请核对服务器配置后重新录音。";
        case "VOICE_AUDIO_INVALID":case "VOICE_AUDIO_TOO_LARGE":case "VOICE_AUDIO_HASH_MISMATCH":return "录音格式、时长或完整性未通过校验，未把它当作有效转写。";
        case "VOICE_AUDIO_MISSING":case "VOICE_AUDIO_EXPIRED":return "临时录音已清理，不能自动重新上传；已有文字保留，请重新录音。";
        case "VOICE_TEXT_TOO_LARGE":return "转写文字超过完整文本上限，未截断填入聊天。";
        case "INVALID_VOICE_RESPONSE":case "INVALID_CHAT_RESPONSE":return "语音数据格式不受支持，原文字保留且未继续操作。";
        case "VOICE_CANCELLED":return "转写任务已取消。";
        case "VOICE_CLEANUP_FAILED":return "临时录音尚未完成清理，请查询任务状态；未误报已完成。";
        case "VOICE_UNSUPPORTED":return "当前后台不支持语音输入，请先升级后台。";
        default:return code.startsWith("VOICE_")?"语音识别未完成；请核对状态后明确重新录音。":ChatProtocol.readable(error);
    }}
}
