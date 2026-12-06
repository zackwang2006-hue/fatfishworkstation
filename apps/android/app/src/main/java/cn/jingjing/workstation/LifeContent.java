package cn.jingjing.workstation;

import org.json.JSONArray;
import org.json.JSONObject;
import java.util.*;
import java.time.LocalDate;

/** Protocol 3 life data: preserve every supplied field; never coerce server JSON. */
final class LifeContent {
    static boolean isLife(JSONObject p){return p!=null&&Arrays.asList("life_node","achievement").contains(p.optString("type"));}
    private static void bad()throws Api.Failure{throw new Api.Failure("INVALID_PAYLOAD",0);}
    private static void exact(JSONObject p,String... keys)throws Exception{Set<String> expected=new HashSet<>(Arrays.asList(keys));if(p.length()!=keys.length)bad();for(Iterator<String> i=p.keys();i.hasNext();)if(!expected.remove(i.next()))bad();}
    private static String text(JSONObject p,String key,int max,boolean required)throws Exception{Object v=p.get(key);if(!(v instanceof String))bad();String s=(String)v;if(s.length()>max||(required&&s.matches("[\\s\\p{Z}\\uFEFF]*")))bad();return s;}
    private static void integer(JSONObject p,String key,int max)throws Exception{Object v=p.get(key);if(!(v instanceof Number)||!Double.isFinite(((Number)v).doubleValue())||((Number)v).doubleValue()!=Math.rint(((Number)v).doubleValue())||((Number)v).doubleValue()<0||((Number)v).doubleValue()>max)bad();}
    private static void id(String id)throws Exception{if(!id.matches("[A-Za-z0-9_-]{1,100}"))bad();}
    static void validate(String type,JSONObject c)throws Exception{
        if(type.equals("life_node")){
            exact(c,"parent_id","description","order","attention","knowledge");
            if(!c.isNull("parent_id"))id(text(c,"parent_id",100,true));text(c,"description",20000,false);integer(c,"order",1000000);if(!c.isNull("attention"))integer(c,"attention",100);
            JSONArray items=c.getJSONArray("knowledge");if(items.length()>1000)bad();Set<String> ids=new HashSet<>();for(int i=0;i<items.length();i++){JSONObject k=items.getJSONObject(i);exact(k,"id","title","completed");String key=text(k,"id",100,true);id(key);if(!ids.add(key))bad();text(k,"title",500,true);if(!(k.get("completed") instanceof Boolean))bad();}
        }else if(type.equals("achievement")){
            exact(c,"kind","description","date","achieved","photos");String kind=text(c,"kind",10,true);if(!kind.equals("record")&&!kind.equals("goal"))bad();text(c,"description",20000,false);if(!(c.get("achieved") instanceof Boolean))bad();boolean achieved=c.getBoolean("achieved");
            if(kind.equals("record")&&!achieved)bad();if(achieved){String date=text(c,"date",10,true);if(!date.matches("\\d{4}-\\d{2}-\\d{2}"))bad();try{if(LocalDate.parse(date).getYear()<1||!LocalDate.parse(date).toString().equals(date))bad();}catch(Exception error){bad();}}else if(!c.isNull("date"))bad();
            JSONArray photos=c.getJSONArray("photos");if(photos.length()>20)bad();Set<String> photoIds=new HashSet<>();for(int i=0;i<photos.length();i++){JSONObject photo=photos.getJSONObject(i);exact(photo,"attachment_id","alt");String photoId=text(photo,"attachment_id",64,true);if(!photoId.matches("[a-f0-9]{64}")||!photoIds.add(photoId))bad();text(photo,"alt",1000,false);}
        }else throw new Api.Failure("RECORD_TYPE_UNSUPPORTED",0);
    }
    static JSONObject node(String title,String parent)throws Exception{return DraftState.object("title",title,"type","life_node","content_version",1,"content",DraftState.object("parent_id",parent,"description","","order",0,"attention",null,"knowledge",new JSONArray()));}
    static JSONObject achievement(String title,String kind)throws Exception{boolean done="record".equals(kind);return DraftState.object("title",title,"type","achievement","content_version",1,"content",DraftState.object("kind",kind,"description","","date",done?LocalDate.now(java.time.ZoneOffset.ofHours(8)).toString():null,"achieved",done,"photos",new JSONArray()));}
    static JSONObject payload(JSONObject row)throws Exception{JSONObject p=DraftState.copy(row);for(String key:new String[]{"id","version","updated_at","deleted","state"})p.remove(key);return p;}
    static boolean supported(JSONObject row){try{JSONObject p=payload(row);if(!isLife(p))return false;if(p.optString("title").isBlank())p.put("title","未命名");RecordProtocol.validatePayload(p);return true;}catch(Exception e){return false;}}
    static JSONObject find(List<JSONObject> rows,String id){for(JSONObject row:rows)if(row.optString("id").equals(id))return row;return null;}
    static List<JSONObject> nodes(List<JSONObject> rows,boolean deleted){ArrayList<JSONObject> result=new ArrayList<>();for(JSONObject r:rows)if("life_node".equals(r.optString("type"))&&r.optBoolean("deleted")==deleted)result.add(r);result.sort(Comparator.comparingInt((JSONObject r)->r.optJSONObject("content").optInt("order")).thenComparing(r->r.optString("title")).thenComparing(r->r.optString("id")));return result;}
    static String root(List<JSONObject> rows){for(JSONObject row:nodes(rows,false))if(row.optJSONObject("content").isNull("parent_id"))return row.optString("id");return null;}
    static List<JSONObject> children(List<JSONObject> rows,String parent){ArrayList<JSONObject> result=new ArrayList<>();for(JSONObject row:nodes(rows,false))if(parent.equals(row.optJSONObject("content").optString("parent_id")))result.add(row);return result;}
    static List<JSONObject> path(List<JSONObject> rows,String id){ArrayList<JSONObject> result=new ArrayList<>();Set<String> seen=new HashSet<>();while(id!=null&&seen.add(id)){JSONObject row=find(rows,id);if(row==null)break;result.add(row);id=row.optJSONObject("content").isNull("parent_id")?null:row.optJSONObject("content").optString("parent_id");}Collections.reverse(result);return result;}
    static void validateLocalTree(List<JSONObject> rows,String id,JSONObject payload)throws Exception{if(!"life_node".equals(payload.optString("type")))return;JSONObject c=payload.getJSONObject("content");if(c.isNull("parent_id")){for(JSONObject row:nodes(rows,false))if(!row.optString("id").equals(id)&&row.getJSONObject("content").isNull("parent_id"))throw new IllegalStateException("已有中心节点，请从中心添加分支。");return;}String parent=c.getString("parent_id");Set<String> seen=new HashSet<>();while(parent!=null){if(parent.equals(id)||!seen.add(parent))throw new IllegalStateException("不能把节点移到自己的后代，已保留原层级。");JSONObject row=find(rows,parent);if(row==null||row.optBoolean("deleted")||!"life_node".equals(row.optString("type")))throw new IllegalStateException("父节点不可用，请重新选择。");JSONObject next=row.getJSONObject("content");parent=next.isNull("parent_id")?null:next.getString("parent_id");}}
}
