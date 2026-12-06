package cn.jingjing.workstation;
import android.app.*;import android.widget.*;import org.json.*;import java.util.*;

/** Search and page references without creating a 50,000-item spinner on the UI thread. */
final class RecordPicker {
 interface Selected{void accept(JSONObject row)throws Exception;}
 static void show(Activity a,SyncEngine engine,String title,String where,List<String> parameters,Selected selected){show(a,engine,title,where,parameters,true,selected);}
 static void show(Activity a,SyncEngine engine,String title,String where,List<String> parameters,boolean pending,Selected selected){
  LinearLayout body=BillingUi.col(a);EditText search=new EditText(a);search.setHint("搜索名称");body.addView(search);LinearLayout rows=BillingUi.col(a);ScrollView scroll=new ScrollView(a);scroll.addView(rows);body.addView(scroll,new LinearLayout.LayoutParams(-1,600));
  AlertDialog dialog=new AlertDialog.Builder(a).setTitle(title).setView(body).setNegativeButton("取消",null).create();int[] page={0},generation={0};Runnable[] load={null};
  load[0]=()->{int token=++generation[0],offset=page[0]*100;String query=search.getText().toString(),scope=engine.settings.url(),epoch=engine.store.epochSnapshot();rows.removeAllViews();BillingUi.text(a,rows,"正在读取…");engine.queryExecutor.execute(()->{try{
   List<String> args=new ArrayList<>(parameters);args.add("%"+query.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%");List<JSONObject> found;
   synchronized(engine.store){try(RecordQuery q=new RecordQuery(engine.store,pending)){found=q.rows(where+" AND deleted=0 AND state!='awaiting_refresh' AND json_extract(record_json,'$.title') LIKE ? ESCAPE '\\'",args.toArray(new String[0]),"date DESC,id",101,offset);}}
   a.runOnUiThread(()->{if(!dialog.isShowing()||token!=generation[0])return;rows.removeAllViews();if(!scope.equals(engine.settings.url())||!epoch.equals(engine.store.epochSnapshot())){BillingUi.text(a,rows,"后台历史已变化，请重新选择。");return;}
    for(JSONObject r:found.subList(0,Math.min(100,found.size())))BillingUi.button(a,rows,r.optString("title")+" · "+r.optJSONObject("content").optString("date"),()->{try{if(!scope.equals(engine.settings.url())||!epoch.equals(engine.store.epochSnapshot()))throw new IllegalStateException("后台历史已变化，请重新选择。");selected.accept(r);dialog.dismiss();}catch(Exception e){BillingUi.fail(a,e);}});
    BillingUi.text(a,rows,"第 "+(page[0]+1)+" 页 · 每页最多100条");if(page[0]>0)BillingUi.button(a,rows,"上一页",()->{page[0]--;load[0].run();});if(found.size()>100)BillingUi.button(a,rows,"下一页",()->{page[0]++;load[0].run();});
   });
  }catch(Exception e){a.runOnUiThread(()->{if(dialog.isShowing()&&token==generation[0]){rows.removeAllViews();BillingUi.text(a,rows,SyncEngine.readable(e));}});}});};
  BillingUi.button(a,body,"搜索",()->{page[0]=0;load[0].run();});dialog.show();load[0].run();
 }
}
