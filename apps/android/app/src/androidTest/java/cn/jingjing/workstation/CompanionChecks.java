package cn.jingjing.workstation;
import android.app.*;import android.content.*;import android.os.*;import android.view.*;import android.widget.*;import org.json.*;import java.util.concurrent.*;import java.io.*;
final class CompanionChecks {
 private final Instrumentation i;private CompanionActivity activity;private int checks;
 CompanionChecks(Instrumentation value){i=value;}
 private void check(boolean value,String label){if(!value)throw new AssertionError(label);checks++;Bundle b=new Bundle();b.putString("stream","PASS "+label+"\n");i.sendStatus(0,b);}
 private String js(String code)throws Exception{String[] result={null};CountDownLatch latch=new CountDownLatch(1);i.runOnMainSync(()->activity.testEvaluate(code,value->{result[0]=value;latch.countDown();}));if(!latch.await(10,TimeUnit.SECONDS))throw new AssertionError("WebView callback timeout");return result[0];}
 private JSONObject diagnostics()throws Exception{return new JSONObject(js("window.avatarDiagnostics?.() ?? {}"));}
 private void ready()throws Exception{long end=System.currentTimeMillis()+30000;while(System.currentTimeMillis()<end){JSONObject d=diagnostics();if(d.optJSONArray("errors")!=null&&d.getJSONArray("errors").length()>0)throw new AssertionError(d.toString());if(d.optBoolean("ready"))return;Thread.sleep(100);}throw new AssertionError("Live2D load timeout");}
 private Button find(View v,String label){if(v instanceof Button&&((Button)v).getText().toString().equals(label))return (Button)v;if(v instanceof ViewGroup)for(int n=0;n<((ViewGroup)v).getChildCount();n++){Button b=find(((ViewGroup)v).getChildAt(n),label);if(b!=null)return b;}return null;}
 Bundle run()throws Exception{
  MainActivity home=(MainActivity)i.startActivitySync(new Intent(i.getTargetContext(),MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
  Instrumentation.ActivityMonitor monitor=i.addMonitor(CompanionActivity.class.getName(),null,false);
  i.runOnMainSync(()->{find(home.getWindow().getDecorView(),"鲸鲸").performClick();find(home.getWindow().getDecorView(),"打开数字人（仅 App 内）").performClick();});
  activity=(CompanionActivity)i.waitForMonitorWithTimeout(monitor,10000);i.removeMonitor(monitor);check(activity!=null,"actual app entry opens companion");ready();
  JSONObject before=diagnostics();Thread.sleep(2200);JSONObject after=diagnostics();check(after.getBoolean("webgl")&&after.getLong("frames")>before.getLong("frames")+10,"actual WebGL frames advance");check(!before.getJSONArray("parameters").toString().equals(after.getJSONArray("parameters").toString()),"actual model parameters animate");
  check(js("typeof window.Android+'|'+typeof window.whale").equals("\"undefined|undefined\""),"no JavaScript business bridge");
  js("window.micResult='pending';navigator.mediaDevices.getUserMedia({audio:true}).then(s=>{s.getTracks().forEach(t=>t.stop());window.micResult='allowed';},()=>window.micResult='denied');");long micEnd=System.currentTimeMillis()+10000;while(js("window.micResult").equals("\"pending\"")&&System.currentTimeMillis()<micEnd)Thread.sleep(50);check(js("window.micResult").equals("\"denied\""),"WebView denies microphone");
  js("window.netResult='pending';fetch('https://example.com/').then(()=>window.netResult='allowed',()=>window.netResult='denied');");Thread.sleep(300);check(js("window.netResult").equals("\"denied\""),"remote network denied");
  for(String state:new String[]{"idle","generating","confirmation"}){js("window.setCompanionState('"+state+"')");check(diagnostics().getString("kind").equals(state),"local presentation "+state);}
  js("window.setCompanionState('idle')");Thread.sleep(500);
  File directory=i.getTargetContext().getExternalFilesDir("companion-evidence");directory.mkdirs();try(FileOutputStream out=new FileOutputStream(new File(directory,"android-companion.png"))){i.getUiAutomation().takeScreenshot().compress(android.graphics.Bitmap.CompressFormat.PNG,100,out);}
  i.sendKeyDownUpSync(KeyEvent.KEYCODE_HOME);Thread.sleep(1000);boolean[] released={false};i.runOnMainSync(()->released[0]=activity.testReleased());check(released[0],"background releases WebView");
  i.getTargetContext().startActivity(new Intent(i.getTargetContext(),CompanionActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_REORDER_TO_FRONT));Thread.sleep(500);ready();check(diagnostics().getBoolean("ready"),"return recreates animated model");
  i.runOnMainSync(activity::finish);long end=System.currentTimeMillis()+5000;do{i.runOnMainSync(()->released[0]=activity.testReleased());if(!released[0])Thread.sleep(100);}while(!released[0]&&System.currentTimeMillis()<end);check(released[0],"close releases WebView");i.runOnMainSync(home::finish);
  JSONObject report=new JSONObject().put("passed",true).put("checks",checks).put("before",before).put("after",after).put("physical_s23_tested",false).put("source","Android emulator, actual app entry and WebView renderer");try(FileOutputStream out=new FileOutputStream(new File(directory,"companion.json"))){out.write(report.toString(2).getBytes(java.nio.charset.StandardCharsets.UTF_8));}
  Bundle result=new Bundle();result.putString("stream","PASS "+checks+" companion emulator checks\n");return result;
 }
}
