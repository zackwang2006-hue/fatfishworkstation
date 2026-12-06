package cn.jingjing.workstation;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.text.InputType;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.HashMap;
import java.util.List;
import java.util.UUID;

/** A calendar timeline with explicit series/instance editing; it never invents tasks. */
final class ScheduleUi {
    private final Activity activity; private final SyncEngine engine; private final LinearLayout page; private final Runnable refresh;
    private final int white = Color.rgb(231,239,249), muted = Color.rgb(165,184,207), accent = Color.rgb(127,206,237);
    private static int dayOffset;private static int completionFilter;
    ScheduleUi(Activity activity, SyncEngine engine, LinearLayout page, Runnable refresh) { this.activity=activity;this.engine=engine;this.page=page;this.refresh=refresh; }
    private int dp(int n) { return (int)(activity.getResources().getDisplayMetrics().density*n+.5f); }
    private LinearLayout column() { LinearLayout view=new LinearLayout(activity);view.setOrientation(LinearLayout.VERTICAL);return view; }
    private TextView text(String value,int size,int color) { TextView view=new TextView(activity);view.setText(value);view.setTextSize(size);view.setTextColor(color);view.setLineSpacing(dp(3),1);return view; }
    private void add(LinearLayout parent,View view,int gap) { LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(-1,-2);params.bottomMargin=dp(gap);parent.addView(view,params); }
    private LinearLayout card() { LinearLayout view=column();view.setPadding(dp(18),dp(16),dp(18),dp(16));GradientDrawable background=new GradientDrawable();background.setColor(WorkbenchStyle.dusk(activity)?0xcc352747:0xcc1d2d43);background.setCornerRadius(dp(22));background.setStroke(dp(1),0x335f8dac);view.setBackground(background);add(page,view,14);return view; }
    private Button button(String title,Runnable action) { Button view=new Button(activity);view.setText(title);view.setAllCaps(false);view.setTextColor(white);view.setTextSize(13);view.setMinHeight(dp(48));GradientDrawable background=new GradientDrawable();background.setColor(0x443f7290);background.setCornerRadius(dp(14));view.setBackground(background);view.setOnClickListener(v->action.run());return view; }
    private void row(LinearLayout parent,Button... buttons) { LinearLayout line=new LinearLayout(activity);for(int i=0;i<buttons.length;i++){LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(0,-2,1);if(i<buttons.length-1)params.rightMargin=dp(6);line.addView(buttons[i],params);}add(parent,line,8); }
    private void error(Exception error) { new AlertDialog.Builder(activity).setTitle("暂未保存").setMessage(SyncEngine.readable(error)).setPositiveButton("知道了",null).show(); }
    void render() throws Exception {
        long today=Schedule.parse(Schedule.date(System.currentTimeMillis()),true),from=today+dayOffset*Schedule.DAY,to=from+30*Schedule.DAY;
        LinearLayout hero=card();TextView heading=text("接下来，要做的事",26,white);heading.setTypeface(Typeface.DEFAULT,Typeface.BOLD);add(hero,heading,10);add(hero,text("活动、报名截止和关键节点放在同一条时间线上。",14,muted),12);add(hero,text(engine.message,12,accent),10);row(hero,button("＋ 新建日程",()->edit(null)),button(engine.busy.get()?"同步中…":"立即同步",engine::sync));add(hero,text(engine.reminders.status(),12,muted),0);
        row(page,button("前 30 天",()->{dayOffset-=30;refresh.run();}),button("回到今天",()->{dayOffset=0;refresh.run();}),button("后 30 天",()->{dayOffset+=30;refresh.run();}));
        add(page,text(Schedule.date(from)+" — "+Schedule.date(to-1)+" · 北京时间",14,accent),12);
        List<JSONObject> records=RecordQuery.activeTypes(engine.store,"event");HashMap<String,JSONObject> originals=new HashMap<>();for(JSONObject record:records)originals.put(record.getString("id"),record);
        List<JSONObject> entries=Schedule.expand(records,from,to,true);row(page,button(completionFilter==0?"✓ 全部":"全部",()->{completionFilter=0;refresh.run();}),button(completionFilter==1?"✓ 未完成":"未完成",()->{completionFilter=1;refresh.run();}),button(completionFilter==2?"✓ 已完成":"已完成",()->{completionFilter=2;refresh.run();}));entries.removeIf(e->completionFilter!=0&&e.optBoolean("completed")!=(completionFilter==2));String lastDay="";add(page,text(entries.size()+" 项 · 本机可见范围",13,muted),8);
        for(JSONObject entry:entries){
            String day=Schedule.date(entry.getLong("at"));if(!day.equals(lastDay)){add(page,text(day,18,white),12);lastDay=day;}
            JSONObject record=originals.get(entry.getString("entity_id"));LinearLayout block=card();boolean cancelled=entry.optBoolean("cancelled"),pending=!record.optString("state","synced").equals("synced");
            String kind=entry.getString("kind"),badge=kind.equals("event")?"活动":kind.equals("registration_deadline")?"报名截止":kind.equals("deadline")?"截止时间":"关键节点";
            String localState=record.optString("state","synced"),stateLabel=localState.equals("conflict")?" · 存在冲突":localState.equals("failed")?" · 提交失败":pending?" · 待同步":"";
            add(block,text((entry.getBoolean("all_day")?"全天":Schedule.time(entry.getLong("at")))+"  ·  "+badge+stateLabel+(cancelled?" · 本次已取消":""),12,accent),7);
            CheckBox done=new CheckBox(activity);done.setText(entry.getString("title"));done.setTextColor(white);done.setTextSize(18);done.setChecked(entry.getBoolean("completed"));done.setEnabled(!cancelled);done.setOnClickListener(v->{boolean checked=done.isChecked();if(!entry.isNull("checkpoint_id")&&record.optJSONObject("event")!=null&&!record.optJSONObject("event").isNull("recurrence")){done.setChecked(entry.optBoolean("completed"));new AlertDialog.Builder(activity).setTitle("调整整个系列的节点状态？").setMessage("这个关键节点的勾选会作用于整个重复系列。单次活动的完成请勾选活动本身。").setNegativeButton("返回",null).setPositiveButton("确认",(d,w)->complete(record,entry,checked)).show();}else complete(record,entry,checked);});add(block,done,6);
            if(!kind.equals("event"))add(block,text("属于 "+entry.getString("event_title")+(!entry.isNull("occurrence_at")?" · 勾选对整个系列此节点生效":""),13,muted),6);
            if(!entry.optString("location").isEmpty())add(block,text("地点 · "+entry.getString("location"),13,muted),6);
            if(!entry.optString("description").isEmpty())add(block,text(entry.getString("description"),13,muted),8);
            if(!entry.optString("source_url").isEmpty())add(block,button("查看来源",()->openLink(entry.optString("source_url"))),8);
            add(block,button("关联资料",()->RelationUi.show(activity,engine,record.optString("id"))),8);
            boolean repeated=!entry.isNull("occurrence_at");
            {row(block,button(repeated?"编辑整个系列":"编辑活动",()->edit(record)),button("删除活动",()->remove(record)));if(repeated&&kind.equals("event")){row(block,button("改期本次",()->moveInstance(record,entry)),button(cancelled?"恢复本次":"跳过本次",()->cancelInstance(record,entry,!cancelled)));add(block,button("恢复本次原计划",()->restoreInstance(record,entry)),4);}}
            if(pending)add(block,text(localState.equals("conflict")||localState.equals("failed")?"本地内容仍可继续编辑；提交前需要核对冲突，相关提醒暂时停止。":"已保存在本机，可以继续编辑，联网后依次提交。",12,muted),0);
        }
        if(entries.isEmpty()){LinearLayout empty=card();add(empty,text(completionFilter==0?"这段时间还没有日程":"当前筛选下没有安排",18,white),6);add(empty,text("新建一个活动，也可以只记录报名截止等关键节点。",14,muted),0);}
        List<JSONObject> legacy=new java.util.ArrayList<>();for(JSONObject record:records)if(!RecordProtocol.typed(record)&&record.optJSONObject("event")==null)legacy.add(record);
        if(!legacy.isEmpty()){LinearLayout block=card();add(block,text("以前保存的记录",17,white),10);for(JSONObject record:legacy){add(block,text(record.getString("title"),14,muted),6);add(block,button("补充时间，转为日程",()->edit(record)),8);}}

    }
    private void openLink(String value){try{Uri uri=Uri.parse(value);if(!("http".equals(uri.getScheme())||"https".equals(uri.getScheme())))return;activity.startActivity(new Intent(Intent.ACTION_VIEW,uri));}catch(Exception error){error(error);}}
    private EditText field(LinearLayout parent,String label,String value,boolean multiline){add(parent,text(label,13,muted),4);EditText input=new EditText(activity);input.setText(value);input.setTextColor(white);input.setTextSize(15);input.setSingleLine(!multiline);input.setInputType(InputType.TYPE_CLASS_TEXT|(multiline?InputType.TYPE_TEXT_FLAG_MULTI_LINE:0));add(parent,input,10);return input;}
    private CheckBox check(LinearLayout parent,String title,boolean checked){CheckBox box=new CheckBox(activity);box.setText(title);box.setTextColor(white);box.setChecked(checked);add(parent,box,8);return box;}
    private Spinner select(LinearLayout parent,String title,String[] labels,int selected){add(parent,text(title,13,muted),4);Spinner spinner=new Spinner(activity);ArrayAdapter<String> adapter=new ArrayAdapter<>(activity,android.R.layout.simple_spinner_dropdown_item,labels);spinner.setAdapter(adapter);spinner.setSelection(selected);add(parent,spinner,10);return spinner;}
    private void save(JSONObject record,String title,JSONObject event)throws Exception{JSONArray exceptions=event.getJSONArray("exceptions");for(int i=exceptions.length()-1;i>=0;i--){JSONObject item=exceptions.getJSONObject(i);if(!item.getBoolean("completed")&&!item.getBoolean("cancelled")&&item.isNull("start_at")&&item.isNull("end_at"))exceptions.remove(i);}Schedule.validate(event);String entity=record==null?UUID.randomUUID().toString():record.getString("id");JSONObject payload=new JSONObject().put("title",title).put("event",event);if(record==null)engine.drafts.save(entity,payload,false);else engine.drafts.saveExpected(record,payload,false);engine.localSaved();engine.scheduleReminders();refresh.run();}
    private JSONObject editable(JSONObject record)throws Exception{return record!=null&&record.optJSONObject("event")!=null?new JSONObject(record.getJSONObject("event").toString()):Schedule.emptyEvent((System.currentTimeMillis()/60000+60)*60000);}
    void edit(JSONObject record){
        try{RecordProtocol.requireEditable(record);}catch(Exception error){error(error);return;}
        
        try{
            if(record!=null){engine.drafts.openExpected(record);engine.store.protectedInputs.add(record.getString("id"));}JSONObject original=editable(record);JSONArray checkpoints=new JSONArray(original.getJSONArray("checkpoints").toString());LinearLayout form=column();form.setPadding(dp(20),0,dp(20),dp(12));ScrollView scroll=new ScrollView(activity);scroll.addView(form);
            EditText title=field(form,"活动名称",record==null?"":record.getString("title"),false);CheckBox allDay=check(form,"全天活动（主提醒以当天 09:00 为基准）",original.getBoolean("all_day"));
            EditText start=field(form,"开始时间 · 可留空，仅记录关键节点",original.isNull("start_at")?"":Schedule.dateTime(original.getLong("start_at")),false);EditText end=field(form,"结束时间 · 可留空；全天结束日期不包含当天",original.isNull("end_at")?"":Schedule.dateTime(original.getLong("end_at")),false);
            EditText location=field(form,"地点",original.getString("location"),false),description=field(form,"说明",original.getString("description"),true),source=field(form,"来源链接",original.getString("source_url"),false);
            EditText reminders=field(form,"提前提醒（分钟，逗号分隔；0 表示到点）",Schedule.minuteText(original.getJSONArray("reminder_minutes")),false);CheckBox completed=check(form,"整个活动 / 系列已完成",original.getBoolean("completed"));
            JSONObject recurrence=original.optJSONObject("recurrence");Spinner frequency=select(form,"重复",new String[]{"不重复","每天","每周"},recurrence==null?0:recurrence.optString("frequency").equals("daily")?1:2);EditText interval=field(form,"每隔几天 / 几周",recurrence==null?"1":Integer.toString(recurrence.getInt("interval")),false);EditText until=field(form,"重复截止时刻（含该时刻，留空不截止）",recurrence==null||recurrence.isNull("until")?"":Schedule.dateTime(recurrence.getLong("until")),false);
            if(original.getJSONArray("exceptions").length()>0)add(form,text("本系列已有单次改期/取消；改变首次时间或重复频率后，请先核对这些例外。",12,accent),10);
            LinearLayout points=column();add(form,points,10);Runnable redraw=()->drawPoints(points,checkpoints);redraw.run();add(form,button("＋ 添加关键节点",()->pointDialog(checkpoints,-1,redraw)),8);
            AlertDialog dialog=new AlertDialog.Builder(activity).setTitle(record==null?"新建日程":"编辑日程").setView(scroll).setNegativeButton("取消",null).setPositiveButton("保存到本机",null).create();dialog.setOnShowListener(v->dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(w->{try{
                JSONObject event=new JSONObject(original.toString());String begin=start.getText().toString().trim(),finish=end.getText().toString().trim();event.put("start_at",begin.isEmpty()?JSONObject.NULL:Schedule.parse(begin,allDay.isChecked())).put("end_at",finish.isEmpty()?JSONObject.NULL:Schedule.parse(finish,allDay.isChecked())).put("all_day",allDay.isChecked()).put("timezone","Asia/Shanghai").put("location",location.getText().toString()).put("description",description.getText().toString()).put("source_url",source.getText().toString().trim()).put("completed",completed.isChecked()).put("reminder_minutes",Schedule.minutes(reminders.getText().toString())).put("checkpoints",checkpoints);
                if(frequency.getSelectedItemPosition()==0){if(original.optJSONObject("recurrence")!=null&&original.getJSONArray("exceptions").length()>0)throw new IllegalArgumentException("请先恢复已改期或取消的单次实例，再关闭重复");event.put("recurrence",JSONObject.NULL);}else event.put("recurrence",new JSONObject().put("frequency",frequency.getSelectedItemPosition()==1?"daily":"weekly").put("interval",Integer.parseInt(interval.getText().toString().trim())).put("until",until.getText().toString().trim().isEmpty()?JSONObject.NULL:Schedule.parse(until.getText().toString(),false)));
                if(original.getJSONArray("exceptions").length()>0&&(!original.get("start_at").equals(event.get("start_at"))||!String.valueOf(original.opt("recurrence")).equals(String.valueOf(event.opt("recurrence")))))throw new IllegalArgumentException("此系列已有单次例外，本版暂不支持直接改变首次开始与重复规则。可修改单次，或另建系列。");
                save(record,title.getText().toString().trim(),event);dialog.dismiss();
            }catch(Exception error){error(error);}}));dialog.setOnDismissListener(d->{if(record!=null)engine.store.protectedInputs.remove(record.optString("id"));engine.requestAuto(false);});dialog.show();
        }catch(Exception error){if(record!=null)engine.store.protectedInputs.remove(record.optString("id"));error(error);}
    }
    private void drawPoints(LinearLayout panel,JSONArray points){panel.removeAllViews();add(panel,text("关键节点",17,white),8);for(int i=0;i<points.length();i++){final int index=i;JSONObject point=points.optJSONObject(i);add(panel,text(point.optString("title")+" · "+Schedule.dateTime(point.optLong("at"))+(point.optBoolean("completed")?" ✓":""),14,muted),4);row(panel,button("编辑节点",()->pointDialog(points,index,()->drawPoints(panel,points))),button("移除节点",()->{points.remove(index);drawPoints(panel,points);}));}}
    private void pointDialog(JSONArray points,int index,Runnable changed){try{
        JSONObject previous=index<0?new JSONObject().put("id",UUID.randomUUID().toString()).put("title","").put("at",(System.currentTimeMillis()/60000+1440)*60000).put("kind","deadline").put("completed",false).put("reminder_minutes",new JSONArray().put(4320).put(1440)):points.getJSONObject(index);LinearLayout form=column();form.setPadding(dp(20),0,dp(20),0);
        EditText title=field(form,"节点标题",previous.getString("title"),false),at=field(form,"北京时间",Schedule.dateTime(previous.getLong("at")),false),minutes=field(form,"提前提醒（分钟）",Schedule.minuteText(previous.getJSONArray("reminder_minutes")),false);String kind=previous.getString("kind");Spinner type=select(form,"节点类型",new String[]{"报名截止","截止时间","里程碑"},kind.equals("registration_deadline")?0:kind.equals("deadline")?1:2);CheckBox complete=check(form,"节点已完成（重复系列中对所有实例生效）",previous.getBoolean("completed"));
        AlertDialog dialog=new AlertDialog.Builder(activity).setTitle("关键节点").setView(form).setNegativeButton("取消",null).setPositiveButton("保存节点",null).create();dialog.setOnShowListener(v->dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(w->{try{if(title.getText().toString().trim().isEmpty())throw new IllegalArgumentException("请填写节点标题");JSONObject value=new JSONObject(previous.toString()).put("title",title.getText().toString().trim()).put("at",Schedule.parse(at.getText().toString(),false)).put("kind",new String[]{"registration_deadline","deadline","milestone"}[type.getSelectedItemPosition()]).put("completed",complete.isChecked()).put("reminder_minutes",Schedule.minutes(minutes.getText().toString()));if(index<0)points.put(value);else points.put(index,value);dialog.dismiss();changed.run();}catch(Exception error){error(error);}}));dialog.show();
    }catch(Exception error){error(error);}}
    private void complete(JSONObject record,JSONObject entry,boolean checked){try{JSONObject event=editable(record);if(!entry.isNull("checkpoint_id")){JSONArray points=event.getJSONArray("checkpoints");for(int i=0;i<points.length();i++)if(points.getJSONObject(i).getString("id").equals(entry.getString("checkpoint_id")))points.getJSONObject(i).put("completed",checked);}else if(!entry.isNull("occurrence_at"))Schedule.exception(event,entry.getLong("occurrence_at")).put("completed",checked);else event.put("completed",checked);save(record,record.getString("title"),event);}catch(Exception error){error(error);refresh.run();}}
    private void remove(JSONObject record){new AlertDialog.Builder(activity).setTitle("删除整个活动？").setMessage("包含关键节点及重复实例；同步后可在操作记录中于 72 小时内撤销。").setNegativeButton("保留",null).setPositiveButton("删除",(d,w)->{try{JSONObject payload=new JSONObject().put("title",record.getString("title")).put("event",record.getJSONObject("event"));engine.drafts.saveExpected(record,payload,true);engine.localSaved();engine.scheduleReminders();refresh.run();}catch(Exception error){error(error);}}).show();}
    private void cancelInstance(JSONObject record,JSONObject entry,boolean cancelled){try{JSONObject event=editable(record);JSONObject exception=Schedule.exception(event,entry.getLong("occurrence_at"));exception.put("cancelled",cancelled);save(record,record.getString("title"),event);}catch(Exception error){error(error);}}
    private void restoreInstance(JSONObject record,JSONObject entry){try{JSONObject event=editable(record);JSONArray exceptions=event.getJSONArray("exceptions");for(int i=exceptions.length()-1;i>=0;i--)if(exceptions.getJSONObject(i).getLong("occurrence_at")==entry.getLong("occurrence_at"))exceptions.remove(i);save(record,record.getString("title"),event);}catch(Exception error){error(error);}}
    private void moveInstance(JSONObject record,JSONObject entry){try{engine.drafts.openExpected(record);engine.store.protectedInputs.add(record.getString("id"));LinearLayout form=column();form.setPadding(dp(20),0,dp(20),0);EditText start=field(form,"本次新开始时间",Schedule.dateTime(entry.getLong("at")),false),end=field(form,"本次结束时间（留空继承原时长）",entry.isNull("end_at")?"":Schedule.dateTime(entry.getLong("end_at")),false);AlertDialog dialog=new AlertDialog.Builder(activity).setTitle("仅改期这一次").setView(form).setNegativeButton("取消",null).setPositiveButton("保存改期",null).create();dialog.setOnShowListener(v->dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(w->{try{JSONObject event=editable(record),exception=Schedule.exception(event,entry.getLong("occurrence_at"));long begin=Schedule.parse(start.getText().toString(),event.getBoolean("all_day"));Long finish=end.getText().toString().trim().isEmpty()?null:Schedule.parse(end.getText().toString(),event.getBoolean("all_day"));if(finish!=null&&finish<=begin)throw new IllegalArgumentException("结束时间必须晚于开始");exception.put("start_at",begin).put("end_at",finish==null?JSONObject.NULL:finish);save(record,record.getString("title"),event);dialog.dismiss();}catch(Exception error){error(error);}}));dialog.setOnDismissListener(d->{engine.store.protectedInputs.remove(record.optString("id"));engine.requestAuto(false);});dialog.show();}catch(Exception error){engine.store.protectedInputs.remove(record.optString("id"));error(error);}}
}
