package cn.jingjing.workstation;
import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.text.*;
import android.view.View;
import android.widget.*;
import org.json.JSONObject;
import java.util.*;

/** Local library: filtering never rewrites note content or changes editor identity. */
public final class NotesActivity extends Activity {
 private SyncEngine engine;private LinearLayout list;private TextView count;private Button toggle;private boolean deleted;private String query="";private final Runnable update=this::render;
 private int dp(int n){return (int)(n*getResources().getDisplayMetrics().density+.5f);}
 private TextView text(String value,int size){TextView v=new TextView(this);v.setText(value);v.setTextSize(size);v.setTextColor(0xffe6f1f7);v.setPadding(0,dp(8),0,dp(8));return v;}
 private Button button(String value,Runnable action){Button b=new Button(this);WorkbenchStyle.button(b);b.setText(value);b.setOnClickListener(v->action.run());return b;}
 @Override public void onCreate(Bundle state){super.onCreate(state);engine=SyncEngine.get(this);if(state!=null){query=state.getString("query","");deleted=state.getBoolean("deleted");}LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(WorkbenchStyle.background(this));root.setPadding(dp(18),dp(12),dp(18),dp(12));root.setOnApplyWindowInsetsListener((v,i)->{v.setPadding(dp(18)+i.getSystemWindowInsetLeft(),dp(12)+i.getSystemWindowInsetTop(),dp(18)+i.getSystemWindowInsetRight(),dp(12)+i.getSystemWindowInsetBottom());return i;});
  root.addView(button("返回工作台",this::finish));root.addView(text("随手记",26));root.addView(text("记录灵感，也保留每一次修改。离线时检索本机已保存的内容。",14));
  EditText search=new EditText(this);search.setSingleLine(true);search.setTextColor(0xffe6f1f7);search.setHintTextColor(0xffa5b8cf);search.setHint("搜索标题、正文、图片说明");search.setContentDescription("搜索随手记");search.setText(query);root.addView(search);search.addTextChangedListener(new TextWatcher(){public void beforeTextChanged(CharSequence s,int a,int c,int f){}public void onTextChanged(CharSequence s,int a,int b,int c){query=s.toString();render();}public void afterTextChanged(Editable e){}});
  toggle=button("",()->{deleted=!deleted;render();});root.addView(toggle);count=text("",13);root.addView(count);ScrollView scroll=new ScrollView(this);list=new LinearLayout(this);list.setOrientation(LinearLayout.VERTICAL);scroll.addView(list);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));root.addView(button("＋ 新建笔记",()->open(UUID.randomUUID().toString())));setContentView(root);root.requestApplyInsets();render();
 }
 private void open(String id){startActivity(new Intent(this,NoteActivity.class).putExtra("entity_id",id));}
 private void render(){if(list==null||isFinishing()||isDestroyed())return;try{list.removeAllViews();toggle.setText(deleted?"返回正常笔记":"查看已删除笔记");List<JSONObject> rows=new ArrayList<>(RecordQuery.types(engine.store,"note"));rows.sort((a,b)->Long.compare(b.optLong("updated_at"),a.optLong("updated_at")));int visible=0;String q=query.toLowerCase(Locale.ROOT);for(JSONObject r:rows){if(!r.optString("type").equals("note")||r.optBoolean("deleted")!=deleted)continue;String body=RichNote.text(r),title=r.optString("title");if(!(title+"\n"+body).toLowerCase(Locale.ROOT).contains(q))continue;visible++;JSONObject d=engine.drafts.get(r.getString("id"));String status=d==null?"已同步":DraftRepository.status(d);String snippet=body.replaceAll("\\s+"," ");if(snippet.length()>100)snippet=snippet.substring(0,100)+"…";Button row=button((title.isBlank()?"未命名笔记":title)+"\n"+status+"\n"+snippet,()->open(r.optString("id")));row.setGravity(android.view.Gravity.START|android.view.Gravity.CENTER_VERTICAL);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.bottomMargin=dp(12);list.addView(row,p);}count.setText(visible+" 篇 · "+(deleted?"已删除":"本机可见"));if(visible==0)list.addView(text(query.isEmpty()?(deleted?"暂无已删除笔记。":"还没有笔记，先记下一点灵感吧。"):"没有匹配的本机内容，试试其他关键词。",16));}catch(Exception e){count.setText("暂时无法读取列表，原内容仍保留。");}}
 @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);out.putString("query",query);out.putBoolean("deleted",deleted);}
 @Override protected void onStart(){super.onStart();engine.listeners.add(update);engine.enterForeground();render();}
 @Override protected void onStop(){engine.listeners.remove(update);engine.leaveForeground();super.onStop();}
}
