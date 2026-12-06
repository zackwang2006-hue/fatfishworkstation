package cn.jingjing.workstation;

import android.os.Handler;
import android.os.Looper;
import org.json.JSONObject;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

/** One trailing 500ms save; SQLite work uses a worker independent from all HTTP. */
final class DraftEditorSession {
    final SyncEngine engine;final String entity;private final Handler main=new Handler(Looper.getMainLooper());private final Runnable changed;
    private String title,text;private JSONObject rich;private long generation,savedGeneration;volatile long savedAt;volatile String error="";
    private volatile JSONObject displayed;
    // Monotonic diagnostic timestamps only; no content, credentials or persistence changes.
    private static final class Timing {final long input=android.os.SystemClock.elapsedRealtimeNanos();volatile long dispatch,worker,commit,callback,done;}
    private Timing timing;
    JSONObject timing()throws Exception{Timing t=timing;if(t==null)return new JSONObject();return DraftState.object("input_ns",t.input,"dispatch_ms",elapsed(t,t.dispatch),"worker_ms",elapsed(t,t.worker),"commit_ms",elapsed(t,t.commit),"callback_ms",elapsed(t,t.callback),"done_ms",elapsed(t,t.done));}
    private static double elapsed(Timing t,long at){return at==0?-1:(at-t.input)/1000000.0;}

    private final Runnable debounce=()->saveAsync();
    DraftEditorSession(SyncEngine engine,String entity,String title,String text,JSONObject displayed,Runnable changed){this.engine=engine;this.entity=entity;this.title=title;this.text=text;this.displayed=displayed;this.changed=changed;}
    DraftEditorSession(SyncEngine engine,String entity,JSONObject payload,JSONObject displayed,Runnable changed)throws Exception{this(engine,entity,payload.optString("title"),RichNote.text(payload),displayed,changed);rich=DraftState.copy(payload);}
    boolean pending(){return generation!=savedGeneration;}
    void input(String title,String text){if(this.title.equals(title)&&this.text.equals(text))return;this.title=title;this.text=text;generation++;timing=new Timing();error="";engine.store.protectedInputs.add(entity);main.removeCallbacks(debounce);main.postDelayed(debounce,500);changed.run();}
    void input(JSONObject payload)throws Exception{if(rich!=null&&DraftState.equal(rich,payload))return;rich=DraftState.copy(payload);title=payload.optString("title");text=RichNote.text(payload);generation++;timing=new Timing();error="";engine.store.protectedInputs.add(entity);main.removeCallbacks(debounce);main.postDelayed(debounce,500);changed.run();}
    private JSONObject persist(String title,String text,JSONObject rich)throws Exception{JSONObject original=displayed==null?engine.drafts.notePayload(entity):displayed.getJSONObject("payload");JSONObject payload=rich==null?PlainNote.edited(original,title,text):rich;JSONObject saved=engine.drafts.saveDisplayed(entity,payload,displayed);displayed=saved;return saved;}
    private Future<JSONObject> submit(String title,String text,JSONObject rich){return engine.localExecutor.submit(()->persist(title,text,rich));}
    private void saved(long revision){if(revision==generation){savedGeneration=revision;error="";engine.store.protectedInputs.remove(entity);}savedAt=System.currentTimeMillis();engine.localSaved();changed.run();}
    void saveAsync(){main.removeCallbacks(debounce);if(!pending())return;long captured=generation;String a=title,b=text;JSONObject snapshot=rich;Timing trace=timing;if(trace!=null)trace.dispatch=android.os.SystemClock.elapsedRealtimeNanos();
        engine.localExecutor.execute(()->{try{if(trace!=null)trace.worker=android.os.SystemClock.elapsedRealtimeNanos();persist(a,b,snapshot);if(trace!=null)trace.commit=android.os.SystemClock.elapsedRealtimeNanos();main.post(()->{if(trace!=null)trace.callback=android.os.SystemClock.elapsedRealtimeNanos();saved(captured);if(trace!=null)trace.done=android.os.SystemClock.elapsedRealtimeNanos();});}catch(Exception failure){main.post(()->{error=SyncEngine.readable(failure);changed.run();});}});
    }
    void flush()throws Exception{main.removeCallbacks(debounce);if(!pending())return;long captured=generation;try{submit(title,text,rich).get(5,TimeUnit.SECONDS);saved(captured);}catch(Exception failure){error="暂未保存到本机，请保留窗口并重试。";changed.run();throw failure;}}
    void received(String title,String text,JSONObject displayed){if(pending())return;this.title=title;this.text=text;this.displayed=displayed;}
    void received(JSONObject payload,JSONObject displayed)throws Exception{if(pending())return;rich=DraftState.copy(payload);received(payload.optString("title"),RichNote.text(payload),displayed);}
    void dispose(){main.removeCallbacks(debounce);if(!pending())engine.store.protectedInputs.remove(entity);}
}
