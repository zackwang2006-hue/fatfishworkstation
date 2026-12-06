package cn.jingjing.workstation;

import android.app.Activity;
import android.app.AlertDialog;
import org.json.JSONObject;
import java.util.UUID;

/** Complete snapshots, reviewed local revision and remote state are checked at the commit. */
final class DraftReview {
    static void show(Activity activity,SyncEngine engine,String entity){try{
        JSONObject draft=engine.drafts.get(entity),issue=DraftState.copy(draft.getJSONObject("conflict"));long revision=draft.getLong("revision");android.widget.LinearLayout full=new android.widget.LinearLayout(activity);full.setOrientation(android.widget.LinearLayout.VERTICAL);full.addView(RichUi.text(activity,"本机完整版本",20));RichUi.render(activity,engine,full,draft.getJSONObject("payload"));full.addView(RichUi.text(activity,"服务器完整版本",20));if(issue.isNull("record"))full.addView(RichUi.text(activity,"没有对应记录；请核对冲突原因："+issue.optString("error"),14));else RichUi.render(activity,engine,full,issue.getJSONObject("record"));android.widget.ScrollView scroll=new android.widget.ScrollView(activity);scroll.addView(full);
        new AlertDialog.Builder(activity).setTitle("核对完整内容").setView(scroll).setNeutralButton("保存为新副本",(d,w)->{try{engine.drafts.copyAs(entity,UUID.randomUUID().toString());engine.localSaved();}catch(Exception error){fail(activity,error);}}).setNegativeButton("采用服务器版本",(d,w)->resolve(activity,engine,entity,"use_remote",revision,issue)).setPositiveButton("提交本机版本",(d,w)->resolve(activity,engine,entity,"keep_local",revision,issue)).show();
    }catch(Exception error){fail(activity,error);}}
    private static void resolve(Activity activity,SyncEngine engine,String entity,String action,long revision,JSONObject issue){try{engine.drafts.resolve(entity,action,revision,issue);engine.localSaved();}catch(Exception error){fail(activity,error);}}
    private static void fail(Activity activity,Exception error){new AlertDialog.Builder(activity).setTitle("需要重新核对").setMessage(SyncEngine.readable(error)).setPositiveButton("知道了",null).show();}
}
