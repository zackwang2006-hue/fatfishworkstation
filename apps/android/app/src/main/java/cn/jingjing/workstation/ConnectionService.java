package cn.jingjing.workstation;
import org.json.JSONObject;
import java.security.SecureRandom;
import java.util.UUID;
import android.util.Base64;

/** Native transport; no model credentials, redirects, or TLS overrides. */
final class ConnectionService {
    static String address(String value)throws Exception{
        String base=Api.validateUrl(value);java.net.URI uri=new java.net.URI(base);
        if(!uri.getScheme().equals("https")&&!java.util.List.of("127.0.0.1","localhost","[::1]").contains(uri.getHost()))throw new IllegalArgumentException("远程后台必须使用 HTTPS");return base;
    }
    static void validate(JSONObject result)throws Exception{
        JSONObject device=result.getJSONObject("device");
        if(result.getString("epoch").isEmpty()||device.getString("id").isEmpty()||!device.getString("role").equals("owner")||device.getString("name").length()>100||device.getLong("expires_at")<=0)throw new IllegalArgumentException("设备响应不完整");
    }
    static JSONObject pair(SecureSettings settings,String base,String code)throws Exception{
        base=address(base);if(!code.matches("[A-Za-z0-9_-]{32}"))throw new IllegalArgumentException("请输入 32 位邀请代码");
        String saved=settings.encrypted("pending-pair");JSONObject pending=saved.isEmpty()?new JSONObject():new JSONObject(saved);
        if(!base.equals(pending.optString("base"))||!code.equals(pending.optString("code"))){byte[] bytes=new byte[32];new SecureRandom().nextBytes(bytes);pending=new JSONObject().put("base",base).put("code",code).put("request_id",UUID.randomUUID().toString()).put("token",Base64.encodeToString(bytes,Base64.NO_WRAP|Base64.NO_PADDING|Base64.URL_SAFE));settings.encrypted("pending-pair",pending.toString());}
        JSONObject body=new JSONObject().put("code",code).put("request_id",pending.getString("request_id")).put("token",pending.getString("token"));
        JSONObject result=new Api(base,"").call("/ops/v1/pair",body);validate(result);
        if(!result.getString("request_id").equals(pending.getString("request_id")))throw new IllegalArgumentException("配对响应不匹配");
        return result.put("local_token",pending.getString("token"));
    }
    static JSONObject refresh(SecureSettings settings,boolean renew)throws Exception{
        Api api=new Api(address(settings.url()),settings.token());JSONObject result=api.call("/ops/v1/device",null);validate(result);
        if(renew){JSONObject next=api.call("/ops/v1/device/renew",new JSONObject().put("epoch",result.getString("epoch")).put("request_id",UUID.randomUUID().toString()));validate(next);if(!next.getString("epoch").equals(result.getString("epoch"))||!next.getJSONObject("device").getString("id").equals(result.getJSONObject("device").getString("id")))throw new IllegalArgumentException("续期身份不匹配");result=next;}
        settings.connection(settings.url(),settings.token(),result.getJSONObject("device"));return result;
    }
}
