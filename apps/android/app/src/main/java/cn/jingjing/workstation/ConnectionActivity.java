package cn.jingjing.workstation;
import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.text.InputType;
import android.view.View;
import android.widget.*;
import org.json.JSONObject;

public final class ConnectionActivity extends Activity {
    private SyncEngine engine;private EditText url,invite;private TextView status;private LinearLayout page;private boolean working;
    @Override public void onCreate(Bundle state){super.onCreate(state);engine=SyncEngine.get(this);page=new LinearLayout(this);page.setOrientation(LinearLayout.VERTICAL);page.setPadding(24,48,24,24);page.setBackgroundColor(WorkbenchStyle.background(this));ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setBackgroundColor(WorkbenchStyle.background(this));scroll.addView(page);setContentView(scroll);scroll.setOnApplyWindowInsetsListener((v,i)->{v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());return i;});scroll.requestApplyInsets();
        label("连接你的工作台",26);label("模型 API 与 Codex 登录都留在服务器。手机仅保存系统加密的设备身份。",15);
        url=field("HTTPS 服务器根地址",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);url.setText(engine.settings.url());invite=field("32 位邀请代码",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);invite.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);invite.setSaveEnabled(false);
        button("确认配对",()->new AlertDialog.Builder(this).setTitle("配对这台服务器？").setMessage("旧修改将被隔离并保留，需逐条核对后重建；不会自动把旧草案改投到新身份。邀请响应丢失时可输入同一代码重试。").setNegativeButton("返回",null).setPositiveButton("确认",(d,w)->run(true,false)).show());button("检查设备状态",()->run(false,false));button("续期 30 天",()->run(false,true));status=label("",15);showDevice();button("返回",this::finish);
    }
    private TextView label(String value,int size){TextView t=new TextView(this);t.setText(value);t.setTextSize(size);t.setTextColor(0xffe6f1f7);t.setPadding(8,12,8,12);page.addView(t);return t;}
    private EditText field(String hint,int type){EditText t=new EditText(this);t.setHint(hint);t.setTextColor(0xffe6f1f7);t.setHintTextColor(0xffb0c4d0);t.setInputType(type);t.setSingleLine(true);page.addView(t);return t;}
    private void button(String name,Runnable action){Button b=new Button(this);WorkbenchStyle.button(b);b.setText(name);b.setAllCaps(false);b.setOnClickListener(v->{if(!working)action.run();});LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(-1,-2);params.topMargin=(int)(8*getResources().getDisplayMetrics().density);page.addView(b,params);}
    private void showDevice(){try{JSONObject d=engine.settings.device();status.setText(d.has("id")?"设备："+d.optString("name")+"\n"+d.optString("id")+"\n有效期："+android.text.format.DateFormat.format("yyyy-MM-dd HH:mm",d.getLong("expires_at")):"尚未读取设备状态。离线时原有内容仍可查看。");}catch(Exception e){status.setText("暂时无法读取设备信息");}}
    private boolean hasDrafts()throws Exception{for(JSONObject d:engine.store.drafts())if(DraftState.dirty(d)||!d.isNull("inflight")||!d.isNull("conflict"))return true;return false;}
    private void run(boolean pair,boolean renew){
        if(!engine.busy.compareAndSet(false,true)){status.setText("同步正在进行，请稍后重试。");return;}working=true;String address=url.getText().toString(),code=invite.getText().toString().trim();status.setText("正在连接…");
        engine.executor.execute(()->{String error=null;try{
            if(pair){String base=ConnectionService.address(address);synchronized(engine.store){if(!engine.store.meta("server",base).equals(base))throw new IllegalStateException("切换后台前需在更多中明确重置缓存；当前离线内容未改变。");}
                JSONObject result=ConnectionService.pair(engine.settings,base,code);synchronized(engine.store){engine.store.bindServer(base);if(engine.settings.hasToken()&&!engine.settings.token().equals(result.getString("local_token")))engine.store.quarantineIdentity(result.getString("epoch"),base);engine.settings.connection(base,result.getString("local_token"),result.getJSONObject("device"));engine.proposals=new org.json.JSONArray();}
            }else ConnectionService.refresh(engine.settings,renew);
        }catch(Exception e){error=SyncEngine.readable(e);}finally{engine.busy.set(false);}String failure=error;runOnUiThread(()->{working=false;if(failure==null){invite.setText("");showDevice();engine.automaticPause="";engine.requestAuto(true);}else status.setText("连接未完成："+failure+"\n原内容和待重试请求已保留。");});});
    }
}
