package cn.jingjing.workstation;

import org.json.JSONArray;
import org.json.JSONObject;

/** Only the explicitly supported single paragraph/default-mark shape can enter the text editor. */
final class PlainNote {
    private PlainNote(){}
    static JSONObject payload(String title,String text)throws Exception{return new JSONObject().put("title",title).put("type","note").put("content_version",1).put("content",new JSONObject().put("blocks",new JSONArray().put(new JSONObject().put("id","body").put("type","paragraph").put("runs",new JSONArray().put(new JSONObject().put("text",text).put("marks",new JSONObject().put("bold",false).put("color",JSONObject.NULL).put("font_size",JSONObject.NULL).put("href",JSONObject.NULL)))))));}
    static boolean supported(JSONObject value){try{if(!"note".equals(value.getString("type"))||value.getInt("content_version")!=1||value.has("event"))return false;JSONArray blocks=value.getJSONObject("content").getJSONArray("blocks");if(blocks.length()!=1)return false;JSONObject paragraph=blocks.getJSONObject(0);if(!"paragraph".equals(paragraph.getString("type")))return false;JSONArray runs=paragraph.getJSONArray("runs");if(runs.length()!=1)return false;JSONObject run=runs.getJSONObject(0),marks=run.getJSONObject("marks");return run.get("text") instanceof String&&marks.get("bold").equals(false)&&marks.has("color")&&marks.isNull("color")&&marks.has("font_size")&&marks.isNull("font_size")&&marks.has("href")&&marks.isNull("href");}catch(Exception ignored){return false;}}
    static String text(JSONObject value)throws Exception{return value.getJSONObject("content").getJSONArray("blocks").getJSONObject(0).getJSONArray("runs").getJSONObject(0).getString("text");}
    static JSONObject edited(JSONObject original,String title,String text)throws Exception{if(original==null)return payload(title,text);if(!supported(original))throw new IllegalStateException("此笔记包含本版本尚未支持的格式，已完整保留为只读。");JSONObject changed=new JSONObject(original.toString());for(String key:new String[]{"id","version","updated_at","deleted","state"})changed.remove(key);changed.put("title",title);changed.getJSONObject("content").getJSONArray("blocks").getJSONObject(0).getJSONArray("runs").getJSONObject(0).put("text",text);return changed;}
}
