package cn.jingjing.workstation;

import org.json.JSONArray;
import org.json.JSONObject;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;

/** Protocol 4 validation never projects or normalizes source JSON. Stored commands remain immutable. */
final class RecordProtocol {
    private RecordProtocol() {}
    static boolean typed(JSONObject value) { return value != null && (value.has("type") || value.has("content_version") || value.has("content")); }
    static void requireEditable(JSONObject value) { if (typed(value)) throw new IllegalStateException("请从随手记或资料关联入口编辑，不能用日程表单覆盖其他类型。"); }
    private static void reject(String code) throws Api.Failure { throw new Api.Failure(code, 0); }
    private static void invalid() throws Api.Failure { reject("INVALID_PAYLOAD"); }
    private static void exact(JSONObject value, String... allowed) throws Exception {
        HashSet<String> expected = new HashSet<>(Arrays.asList(allowed));
        if (value.length() != expected.size()) invalid();
        Iterator<String> keys = value.keys(); while (keys.hasNext()) if (!expected.remove(keys.next())) invalid();
        if (!expected.isEmpty()) invalid();
    }
    private static String string(JSONObject value, String key) throws Exception { Object raw = value.get(key); if (!(raw instanceof String)) invalid(); return (String)raw; }
    private static long number(JSONObject value, String key, long min, long max) throws Exception { Object raw = value.get(key); if (!(raw instanceof Number)) invalid(); double number = ((Number)raw).doubleValue(); if (!Double.isFinite(number) || number != Math.rint(number) || number < min || number > max) invalid(); return ((Number)raw).longValue(); }
    private static void bool(JSONObject value,String key) throws Exception { if (!(value.get(key) instanceof Boolean)) invalid(); }
    private static void identifier(String value) throws Exception { if (!value.matches("[a-zA-Z0-9_-]{1,100}")) invalid(); }
    private static void sha(String value) throws Exception { if (!value.matches("[a-f0-9]{64}")) invalid(); }
    private static boolean blank(String value){return value.matches("[\\s\\p{Z}\\uFEFF]*");}
    private static void title(JSONObject value) throws Exception { String title = string(value,"title"); if (blank(title) || title.length()>500) invalid(); }
    static void validateCapabilities(JSONObject value) throws Exception {
        if (!(value.opt("protocol_version") instanceof Number) || value.optDouble("protocol_version") != 4 || !(value.opt("min_protocol_version") instanceof Number) || value.optDouble("min_protocol_version") != 4) reject("UNSUPPORTED_PROTOCOL");
        JSONObject types = value.optJSONObject("record_types"); if (types == null) reject("UNSUPPORTED_PROTOCOL");
        for (String type : new String[]{"basic","event","note","relation","life_node","achievement","bill_account","bill_entry"}) if (!(types.opt(type) instanceof Number) || types.optDouble(type) != 1) reject("UNSUPPORTED_PROTOCOL");
        if (types.length()!=8) reject("UNSUPPORTED_PROTOCOL");
    }
    static void validatePayload(JSONObject payload) throws Exception {
        try { checkedPayload(payload); } catch(Api.Failure error){throw error;} catch(Exception error){invalid();}
    }
    static void validateMutationPayload(JSONObject payload,String action)throws Exception{
        try{if(!action.equals("create")&&!action.equals("update")&&!action.equals("delete"))invalid();if(!action.equals("delete")){validatePayload(payload);return;}
            Iterator<String> keys=payload.keys();while(keys.hasNext()){String key=keys.next();if(!key.equals("title")&&!key.equals("event"))invalid();}
            if(payload.has("title")&&string(payload,"title").length()>500)invalid();if(payload.has("event"))Schedule.validate(payload.getJSONObject("event"));
        }catch(Api.Failure error){throw error;}catch(Exception error){invalid();}
    }
    private static void checkedPayload(JSONObject payload) throws Exception {
        title(payload);
        if (typed(payload)) {
            Object raw=payload.opt("type"); if (!(raw instanceof String)||(!raw.equals("note")&&!raw.equals("relation")&&!raw.equals("life_node")&&!raw.equals("achievement")&&!raw.equals("bill_account")&&!raw.equals("bill_entry"))) reject("RECORD_TYPE_UNSUPPORTED");String type=(String)raw;
            if (!(payload.opt("content_version") instanceof Number) || payload.optDouble("content_version") != 1) reject("CONTENT_VERSION_UNSUPPORTED");
            exact(payload,"title","type","content_version","content");
            JSONObject content=payload.getJSONObject("content"); if (type.equals("note")) note(content); else if(type.equals("relation")) relation(content); else if(type.startsWith("bill_")) BillingContent.validate(type,content); else LifeContent.validate(type,content);
        } else {
            if(payload.has("event")){exact(payload,"title","event");Schedule.validate(payload.getJSONObject("event"));}
            else exact(payload,"title");
        }
    }
    static void validateRecord(JSONObject value) throws Exception {
        try{
            String id=string(value,"id");if(id.isEmpty()||id.length()>100)invalid();number(value,"version",1,9007199254740991L);bool(value,"deleted");number(value,"updated_at",0,9007199254740991L);
            JSONObject payload=new JSONObject(value.toString());payload.remove("id");payload.remove("version");payload.remove("deleted");payload.remove("updated_at");
            if(typed(payload))validatePayload(payload);else{if(string(payload,"title").length()>500)invalid();if(payload.has("event")){exact(payload,"title","event");Schedule.validate(payload.getJSONObject("event"));}else exact(payload,"title");}
        }catch(Api.Failure error){if(error.code.equals("RECORD_TYPE_UNSUPPORTED")||error.code.equals("CONTENT_VERSION_UNSUPPORTED"))throw error;reject("INVALID_SERVER_RECORD");}catch(Exception error){reject("INVALID_SERVER_RECORD");}
    }
    private static void note(JSONObject content) throws Exception {
        exact(content,"blocks");JSONArray blocks=content.getJSONArray("blocks");if(blocks.length()>1000)invalid();
        HashSet<String> ids=new HashSet<>();int totalRuns=0,totalText=0;
        for(int i=0;i<blocks.length();i++){
            JSONObject block=blocks.getJSONObject(i);String id=string(block,"id"),type=string(block,"type");identifier(id);if(!ids.add(id))invalid();
            if(type.equals("image")){exact(block,"id","type","attachment_id","alt");sha(string(block,"attachment_id"));int length=string(block,"alt").length();if(length>1000)invalid();totalText+=length;if(totalText>200000)invalid();continue;}
            if(type.equals("paragraph")||type.equals("quote"))exact(block,"id","type","runs");
            else if(type.equals("heading")){exact(block,"id","type","level","runs");number(block,"level",1,3);}
            else if(type.equals("list_item")){exact(block,"id","type","style","indent","runs");String style=string(block,"style");if(!style.equals("bullet")&&!style.equals("ordered"))invalid();number(block,"indent",0,6);}
            else {invalid();}
            JSONArray runs=block.getJSONArray("runs");totalRuns+=runs.length();if(totalRuns>10000)invalid();
            for(int j=0;j<runs.length();j++){
                JSONObject run=runs.getJSONObject(j);exact(run,"text","marks");totalText+=string(run,"text").length();if(totalText>200000)invalid();
                JSONObject marks=run.getJSONObject("marks");exact(marks,"bold","color","font_size","href");bool(marks,"bold");
                if(!marks.isNull("color")&&!string(marks,"color").matches("#[0-9A-Fa-f]{6}"))invalid();
                if(!marks.isNull("font_size")){long size=number(marks,"font_size",12,32);if(!Arrays.asList(12L,14L,16L,18L,20L,24L,32L).contains(size))invalid();}
                if(!marks.isNull("href"))url(string(marks,"href"));
            }
        }
        if(content.toString().replace("\\/","/").getBytes(java.nio.charset.StandardCharsets.UTF_8).length>512*1024)invalid();
    }
    private static void url(String value) throws Exception {
        if(value.isEmpty()||value.length()>2000||value.matches("(?s).*[\\s\\p{Z}\\uFEFF\\u0000-\\u001f\\u007f].*")||value.indexOf('\\')>=0||!value.matches("(?is)^https?://.*"))invalid();
        java.net.URL address;try{address=new java.net.URL(value.replaceFirst("(?i)^(https?://)/+","$1"));}catch(Exception error){invalid();return;}
        String user=address.getUserInfo(),host=address.getHost(),authority=address.getAuthority();
        if(host.isEmpty()||(user!=null&&!user.isEmpty()&&!user.equals(":"))||address.getPort()>65535)invalid();
        String hostPort=authority.substring(authority.lastIndexOf('@')+1);int portStart=hostPort.startsWith("[")?hostPort.indexOf(']')+1:hostPort.lastIndexOf(':');
        if(portStart>=0&&portStart<hostPort.length()&&hostPort.charAt(portStart)==':'&&!hostPort.substring(portStart+1).matches("[0-9]*"))invalid();
        if(host.startsWith("[")){if(host.indexOf('%')>=0)invalid();return;}
        try{host=java.net.URLDecoder.decode(host.replace("+","%2B"),"UTF-8");}catch(Exception error){invalid();return;}
        if(host.matches("(?s).*[\\u0000-\\u0020\\u007f/#?:@<>\\[\\]\\\\^|%].*"))invalid();
        try{host=java.net.IDN.toASCII(host);}catch(Exception error){invalid();return;}
        if(host.isEmpty())invalid();String[] parts=host.toLowerCase(java.util.Locale.ROOT).split("\\.",-1);int count=parts.length;if(count>0&&parts[count-1].isEmpty())count--;
        if(count<1)invalid();String last=parts[count-1];boolean numeric=last.matches("[0-9]+")||ipv4Number(last)!=null;
        if(numeric){if(count>4)invalid();for(int i=0;i<count;i++){java.math.BigInteger part=ipv4Number(parts[i]);java.math.BigInteger limit=i<count-1?java.math.BigInteger.valueOf(255):java.math.BigInteger.ONE.shiftLeft(8*(5-count)).subtract(java.math.BigInteger.ONE);if(part==null||part.signum()<0||part.compareTo(limit)>0)invalid();}}
    }
    private static java.math.BigInteger ipv4Number(String value){try{if(value.isEmpty())return null;int base=10;if(value.length()>=2&&value.startsWith("0x")){base=16;value=value.substring(2);}else if(value.length()>=2&&value.startsWith("0")){base=8;value=value.substring(1);}if(value.isEmpty())return java.math.BigInteger.ZERO;String pattern=base==16?"[0-9a-f]+":base==8?"[0-7]+":"[0-9]+";return value.matches(pattern)?new java.math.BigInteger(value,base):null;}catch(Exception error){return null;}}
    private static void relation(JSONObject content) throws Exception {
        exact(content,"source_id","target","relation");identifier(string(content,"source_id"));if(!string(content,"relation").equals("reference"))invalid();
        JSONObject target=content.getJSONObject("target");exact(target,"kind","id");String kind=string(target,"kind"),id=string(target,"id");
        if(kind.equals("record"))identifier(id);else if(kind.equals("attachment"))sha(id);else invalid();
    }
    static void validateReceipt(JSONObject receipt) throws Exception {
        if(receipt.has("record")&&!receipt.isNull("record"))validateRecord(receipt.getJSONObject("record"));
        if(receipt.has("records")){JSONArray records=receipt.getJSONArray("records");for(int i=0;i<records.length();i++)validateRecord(records.getJSONObject(i));}
        JSONObject details=receipt.optJSONObject("details");if(details!=null&&details.has("current")&&!details.isNull("current"))validateRecord(details.getJSONObject("current"));
    }
    static boolean hasTypedRecord(JSONObject receipt) {
        if(typed(receipt.optJSONObject("record")))return true;JSONArray records=receipt.optJSONArray("records");if(records!=null)for(int i=0;i<records.length();i++)if(typed(records.optJSONObject(i)))return true;JSONObject details=receipt.optJSONObject("details");return details!=null&&typed(details.optJSONObject("current"));
    }
    static boolean legacyCommand(JSONObject body,List<JSONObject> records){if(typed(body.optJSONObject("payload")))return false;for(JSONObject record:records)if(record.optString("id").equals(body.optString("entity_id"))&&typed(record))return false;return true;}
    static void validateProposal(JSONObject proposal)throws Exception{
        if(!(proposal.opt("id") instanceof String)||proposal.getString("id").isEmpty()||!(proposal.opt("status") instanceof String))reject("INVALID_RESPONSE");
        JSONArray mutations=proposal.getJSONArray("mutations");for(int i=0;i<mutations.length();i++){JSONObject mutation=mutations.getJSONObject(i);validateMutationPayload(mutation.getJSONObject("payload"),mutation.getString("action"));}
        if(proposal.has("result")&&!proposal.isNull("result"))validateReceipt(proposal.getJSONObject("result"));
    }
    static boolean canConfirm(JSONObject proposal,List<JSONObject> records) {
        try{JSONArray mutations=proposal.getJSONArray("mutations");for(int i=0;i<mutations.length();i++){JSONObject mutation=mutations.getJSONObject(i),payload=mutation.optJSONObject("payload");if(!"delete".equals(mutation.getString("action")))validatePayload(mutation.getJSONObject("payload"));
            if(!"create".equals(mutation.getString("action"))){JSONObject current=null;for(JSONObject record:records)if(record.getString("id").equals(mutation.getString("entity_id"))){current=record;break;}if(current==null)return false;if(typed(current)&&"note".equals(current.optString("type"))&&!RichNote.supported(current))return false;}
        }return true;}catch(Exception error){return false;}
    }
}
