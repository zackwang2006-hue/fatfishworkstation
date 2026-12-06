package cn.jingjing.workstation;

import android.app.*;
import android.content.Intent;
import android.widget.*;
import org.json.*;

/** Business previews use the same native record types as the existing editors. */
final class AgentRecordUi {
    static void line(Activity a,LinearLayout parent,String value){parent.addView(RichUi.text(a,value,15));}
    static String at(JSONObject value,String key)throws Exception{return value.isNull(key)?"未设置":Schedule.dateTime(value.getLong(key));}
    static void render(Activity a,SyncEngine engine,LinearLayout parent,JSONObject value)throws Exception{
        if(value.has("id"))line(a,parent,"记录编号："+value.getString("id")+"\n版本："+value.getLong("version")+"\n已删除："+value.getBoolean("deleted")+"\n更新时间："+Schedule.dateTime(value.getLong("updated_at")));if(!value.has("event")){RichUi.render(a,engine,parent,value);if("note".equals(value.optString("type"))){JSONArray blocks=value.getJSONObject("content").getJSONArray("blocks");for(int bi=0;bi<blocks.length();bi++){JSONObject block=blocks.getJSONObject(bi);JSONArray runs=block.optJSONArray("runs");if(runs!=null)for(int ri=0;ri<runs.length();ri++){JSONObject marks=runs.getJSONObject(ri).getJSONObject("marks");if(!marks.isNull("href"))line(a,parent,"链接目标："+marks.getString("href"));}}}if("bill_entry".equals(value.optString("type"))){JSONObject content=value.getJSONObject("content");line(a,parent,"账户编号："+content.getString("account_id")+"\n转入账户编号："+(content.isNull("counter_account_id")?"无":content.getString("counter_account_id"))+"\n原消费编号："+(content.isNull("related_entry_id")?"无":content.getString("related_entry_id")));JSONArray sources=content.getJSONArray("sources");for(int i=0;i<sources.length();i++){JSONObject source=sources.getJSONObject(i);line(a,parent,"流水依据：批次 "+source.getString("import_id")+" / 行 "+source.getString("row_id"));}}return;}
        JSONObject e=value.getJSONObject("event");Schedule.validate(e);parent.addView(RichUi.text(a,value.getString("title"),21));line(a,parent,"北京时间 · "+(e.getBoolean("all_day")?"全天活动":"定时活动"));line(a,parent,"开始："+at(e,"start_at")+"\n结束："+at(e,"end_at")+(e.getBoolean("all_day")?"（不包含结束日期）":""));line(a,parent,"地点："+e.getString("location")+"\n说明："+e.getString("description"));line(a,parent,"来源链接："+e.getString("source_url"));line(a,parent,"提前提醒（分钟）："+Schedule.minuteText(e.getJSONArray("reminder_minutes"))+"\n整个活动已完成："+(e.getBoolean("completed")?"是":"否"));
        JSONObject recurrence=e.optJSONObject("recurrence");line(a,parent,recurrence==null?"不重复":"每隔 "+recurrence.getInt("interval")+(recurrence.getString("frequency").equals("daily")?" 天":" 周")+"重复，截止："+at(recurrence,"until"));
        JSONArray checkpoints=e.getJSONArray("checkpoints");line(a,parent,"关键节点："+checkpoints.length()+" 项");for(int i=0;i<checkpoints.length();i++){JSONObject c=checkpoints.getJSONObject(i);String kind=c.getString("kind");line(a,parent,(kind.equals("registration_deadline")?"报名截止":kind.equals("deadline")?"截止时间":"关键节点")+" · "+c.getString("title")+"\n"+Schedule.dateTime(c.getLong("at"))+"\n提前提醒（分钟）："+Schedule.minuteText(c.getJSONArray("reminder_minutes"))+"\n已完成："+(c.getBoolean("completed")?"是":"否"));}
        JSONArray exceptions=e.getJSONArray("exceptions");line(a,parent,"单次例外："+exceptions.length()+" 项");for(int i=0;i<exceptions.length();i++){JSONObject x=exceptions.getJSONObject(i);line(a,parent,"原发生时间："+Schedule.dateTime(x.getLong("occurrence_at"))+"\n改期开始："+at(x,"start_at")+"\n改期结束："+at(x,"end_at")+"\n取消本次："+(x.getBoolean("cancelled")?"是":"否")+" · 完成本次："+(x.getBoolean("completed")?"是":"否"));}
    }
    static void open(Activity a,SyncEngine engine,String scope,String epoch,String id)throws Exception{
        if(!scope.equals(engine.settings.url())||!epoch.equals(engine.store.epoch()))throw new IllegalStateException("这是旧来源的业务引用，不能跳转到当前后台的同名记录。");
        JSONObject record=RelationUi.find(engine.store.records(true),id);if(record==null){engine.requestAuto(false);throw new IllegalStateException("业务记录尚未完整同步到本机。稍后再打开，原操作结果仍保留。");}
        if(record.optBoolean("deleted")){LinearLayout content=new LinearLayout(a);content.setOrientation(LinearLayout.VERTICAL);render(a,engine,content,record);ScrollView scroll=new ScrollView(a);scroll.addView(content);new AlertDialog.Builder(a).setTitle("已删除的业务记录").setView(scroll).setPositiveButton("关闭",null).show();return;}
        String type=record.optString("type");if(type.equals("note")){a.startActivity(new Intent(a,NoteActivity.class).putExtra("entity_id",id));return;}
        if(type.equals("life_node")||type.equals("achievement")){a.startActivity(new Intent(a,LifeEditorActivity.class).putExtra("entity_id",id));return;}
        if(type.startsWith("bill_")){a.startActivity(new Intent(a,BillingEditorActivity.class).putExtra("entity_id",id));return;}
        if(type.equals("relation")){RelationUi.show(a,engine,record.getJSONObject("content").getString("source_id"));return;}
        LinearLayout content=new LinearLayout(a);content.setOrientation(LinearLayout.VERTICAL);new ScheduleUi(a,engine,content,engine::notifyUi).edit(record);
    }
}
