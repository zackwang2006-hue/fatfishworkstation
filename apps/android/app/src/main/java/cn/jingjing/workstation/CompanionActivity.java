package cn.jingjing.workstation;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;
import org.json.*;
import java.io.ByteArrayInputStream;
import java.util.Map;

/** App-only local Live2D. No JS/native bridge, remote URLs or media permissions. */
public final class CompanionActivity extends Activity {
    private static final String ORIGIN="https://avatar.jingjing.invalid/";
    private ChatService chat; private LinearLayout container; private WebView avatar; private TextView status;
    private String shown="",binding=""; private final Runnable update=this::render;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);chat=ChatService.get(this);LinearLayout root=BillingUi.col(this);root.setPadding(20,16,20,16);root.setBackgroundColor(0xff122438);
        root.setOnApplyWindowInsetsListener((v,i)->{v.setPadding(20+i.getSystemWindowInsetLeft(),16+i.getSystemWindowInsetTop(),20+i.getSystemWindowInsetRight(),16+i.getSystemWindowInsetBottom());return i;});
        root.addView(RichUi.button(this,"返回工作台",this::finish));root.addView(RichUi.text(this,"鲸鲸 · 数字人",24));
        container=BillingUi.col(this);root.addView(container,new LinearLayout.LayoutParams(-1,0,1));status=RichUi.text(this,"狗修金，今天有什么安排？",16);root.addView(status);
        root.addView(RichUi.button(this,"打开原对话 / 待确认草案",this::openTarget));root.addView(RichUi.button(this,"素材与许可",()->new android.app.AlertDialog.Builder(this).setTitle("数字人素材")
          .setMessage("Q版鲸鱼娘：氵六青（B站 UID 11272072）\n来源：github.com/Alps-Link/deepseek-whale-Desktop-pet\nCC BY-NC-SA 4.0，模型未修改。与参考图为不同作品。\nLive2D Cubism Core © Live2D Inc.，独立专有许可；框架为 Live2D Open Software License；PixiJS 和显示封装为 MIT。完整许可随 APK assets/avatar 提供。仅本 App 内显示，离页释放模型。")
          .setPositiveButton("知道了",null).show()));setContentView(root);root.requestApplyInsets();
    }
    private String identity(){return chat.scope()+"|"+chat.epoch()+"|"+chat.agent.credential();}
    private JSONObject state() throws Exception {
        JSONObject value=new JSONObject().put("kind","idle").put("conversation_id","").put("proposal_id","");
        for(JSONObject p:chat.agent.repo.items(chat.scope(),chat.epoch(),"proposal"))if(p.optString("status").equals("pending"))return value.put("kind","confirmation").put("conversation_id",p.optString("conversation_id")).put("proposal_id",p.optString("id"));
        for(JSONObject r:chat.repo.items(chat.scope(),chat.epoch(),"run"))if(r.optString("status").equals("running")||r.optString("status").equals("queued"))return value.put("kind","generating").put("conversation_id",r.optString("conversation_id"));return value;
    }
    private void render(){if(isFinishing()||isDestroyed())return;try{JSONObject value=state();shown=value.toString();binding=identity();String kind=value.getString("kind");status.setText(kind.equals("confirmation")?"有草案等你核对，狗修金。":kind.equals("generating")?"正在处理，可以回到原对话查看进展。":"狗修金，今天有什么安排？");if(avatar!=null)avatar.evaluateJavascript("window.setCompanionState?.("+JSONObject.quote(kind)+")",null);}catch(Exception e){status.setText("本机状态暂不可用，原聊天和资料仍保留。");}}
    private void openTarget(){try{JSONObject current=state();if(!binding.equals(identity())||!shown.equals(current.toString())){render();Toast.makeText(this,"状态已变化，请核对后再打开。",Toast.LENGTH_SHORT).show();return;}String scope=chat.scope(),epoch=chat.epoch(),proposal=current.getString("proposal_id"),conversation=current.getString("conversation_id");
        if(!proposal.isEmpty())startActivity(new Intent(this,AgentReviewActivity.class).putExtra("scope",scope).putExtra("epoch",epoch).putExtra("proposal_id",proposal));
        else if(!conversation.isEmpty())startActivity(new Intent(this,ChatActivity.class).putExtra("scope",scope).putExtra("epoch",epoch).putExtra("conversation_id",conversation));
        else startActivity(new Intent(this,ChatListActivity.class));
      }catch(Exception e){RichUi.fail(this,e);}}
    private WebResourceResponse blocked(){return new WebResourceResponse("text/plain","UTF-8",403,"Blocked",Map.of(),new ByteArrayInputStream(new byte[0]));}
    private WebResourceResponse local(android.net.Uri uri){try{
        if(!uri.getScheme().equals("https")||!uri.getHost().equals("avatar.jingjing.invalid")||uri.getPort()!=-1||uri.getQuery()!=null)return blocked();String p=uri.getPath();if(p==null||p.contains("..")||p.contains("\\")||!p.startsWith("/"))return blocked();
        String mime=p.endsWith(".js")?"application/javascript":p.endsWith(".json")?"application/json":p.endsWith(".png")?"image/png":p.endsWith(".css")?"text/css":p.endsWith(".html")?"text/html":"application/octet-stream";
        return new WebResourceResponse(mime,"UTF-8",getAssets().open("avatar"+p));
      }catch(Exception e){return blocked();}}
    @android.annotation.SuppressLint("SetJavaScriptEnabled")
    private void createAvatar(){if(avatar!=null)return;avatar=new WebView(this);avatar.setBackgroundColor(Color.TRANSPARENT);WebSettings s=avatar.getSettings();s.setJavaScriptEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setAllowFileAccessFromFileURLs(false);s.setAllowUniversalAccessFromFileURLs(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setBlockNetworkLoads(true);s.setDomStorageEnabled(false);s.setMediaPlaybackRequiresUserGesture(true);
        avatar.setWebChromeClient(new WebChromeClient(){@Override public void onPermissionRequest(PermissionRequest request){request.deny();}});
        avatar.setWebViewClient(new WebViewClient(){@Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){return local(r.getUrl());}@Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return true;}@Override public void onPageFinished(WebView v,String url){render();}@Override public boolean onRenderProcessGone(WebView v,RenderProcessGoneDetail d){release();status.setText("数字人渲染已停止，返回后重开可重试。");return true;}});
        container.addView(avatar,new LinearLayout.LayoutParams(-1,-1));avatar.loadUrl(ORIGIN+"index.html");
    }
    private void release(){if(avatar==null)return;WebView old=avatar;avatar=null;container.removeView(old);old.stopLoading();old.onPause();old.destroy();}
    @Override protected void onStart(){super.onStart();chat.listeners.add(update);chat.enter();chat.engine.enterForeground();createAvatar();render();}
    @Override protected void onStop(){chat.listeners.remove(update);chat.leave();chat.engine.leaveForeground();release();super.onStop();}
    @Override protected void onDestroy(){release();super.onDestroy();}
    void testEvaluate(String code,ValueCallback<String> callback){if(avatar==null)callback.onReceiveValue("null");else avatar.evaluateJavascript(code,callback);}
    boolean testReleased(){return avatar==null;}
}
