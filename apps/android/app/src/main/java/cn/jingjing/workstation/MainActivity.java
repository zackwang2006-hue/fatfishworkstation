package cn.jingjing.workstation;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.List;
import java.util.UUID;

public final class MainActivity extends Activity {
    private SyncEngine engine;
    private LinearLayout root, page;
    private int selected;private String noteQuery="";private boolean deletedNotes;
    private android.webkit.WebView wallpaper;
    private final int accent = Color.rgb(127, 206, 237), foreground = Color.rgb(231, 239, 249), muted = Color.rgb(165, 184, 207);
    private final Runnable update = () -> { if (!isFinishing() && !isDestroyed()) render(); };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state); StartupTrace.mark("home_activity_start");engine = SyncEngine.get(this);
        if (state != null) selected = state.getInt("tab", 0);
        getWindow().setStatusBarColor(Color.TRANSPARENT); getWindow().setNavigationBarColor(Color.rgb(14, 23, 37)); render();
    }
    private boolean startedOnce;
    @Override protected void onStart() { super.onStart(); engine.listeners.add(update);engine.enterForeground();if(startedOnce)render();startedOnce=true; }
    @Override protected void onResume() { super.onResume(); if (engine != null) engine.scheduleReminders(); }
    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] results) { super.onRequestPermissionsResult(request, permissions, results); engine.scheduleReminders(); }
    @Override protected void onStop() { engine.listeners.remove(update);engine.leaveForeground(); super.onStop(); }
    @Override protected void onSaveInstanceState(Bundle state) { state.putInt("tab", selected); super.onSaveInstanceState(state); }
    private int dp(float value) { return (int)(getResources().getDisplayMetrics().density * value + .5f); }
    private GradientDrawable shape(int color, int stroke, int radius) { GradientDrawable drawable = new GradientDrawable(); drawable.setColor(color); drawable.setCornerRadius(dp(radius)); if (stroke != 0) drawable.setStroke(dp(1), stroke); return drawable; }
    private TextView text(String value, int size, int color) { TextView view = new TextView(this); view.setText(value); view.setTextSize(size); view.setTextColor(color); view.setLineSpacing(dp(3), 1); return view; }
    private TextView heading(String value) { TextView view = text(value, 24, foreground); view.setTypeface(Typeface.DEFAULT, Typeface.BOLD); return view; }
    private LinearLayout column() { LinearLayout view = new LinearLayout(this); view.setOrientation(LinearLayout.VERTICAL); return view; }
    private void add(LinearLayout parent, View view, int bottom) { LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2); params.bottomMargin = dp(bottom); parent.addView(view, params); }
    private LinearLayout card() { LinearLayout view = column(); view.setPadding(dp(18), dp(18), dp(18), dp(18)); view.setBackground(shape(0xcc1d2d43, 0x335f8dac, 22)); add(page, view, 14); return view; }
    private Button button(String title, Runnable action) { Button view = new Button(this); view.setText(title); view.setAllCaps(false); view.setTextColor(foreground); view.setTextSize(14); view.setMinHeight(dp(48)); view.setBackground(shape(0x443f7290, 0x445f9fc1, 14)); view.setPadding(dp(10), dp(6), dp(10), dp(6)); view.setOnClickListener(v -> action.run()); return view; }
    private void row(LinearLayout parent, Button... buttons) { LinearLayout line = new LinearLayout(this); for (int i = 0; i < buttons.length; i++) { LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, -2, 1); if (i != buttons.length - 1) p.rightMargin = dp(8); line.addView(buttons[i], p); } add(parent, line, 8); }
    private void notice(String title, String body) { new AlertDialog.Builder(this).setTitle(title).setMessage(body).setPositiveButton("知道了", null).show(); }
    private void fail(Exception error) { notice("操作未完成", SyncEngine.readable(error)); }
    private boolean idle() { if (engine.busy.get()) { Toast.makeText(this, "同步正在进行，请稍候", Toast.LENGTH_SHORT).show(); return false; } return true; }
    private String stateName(String state) {
        switch (state) { case "synced": return "已同步"; case "pending": return "待同步"; case "syncing": return "正在同步"; case "conflict": return "存在冲突"; case "failed": return "提交失败"; case "acked": return "已有回执"; case "cancelled": return "已放弃"; case "pending_delete": return "删除待同步"; default: return state; }
    }
    private void render() {
        root = column(); root.setBackground(new GradientDrawable(GradientDrawable.Orientation.TL_BR, new int[]{WorkbenchStyle.background(this), Color.rgb(14, 22, 36), Color.rgb(35, 31, 52)}));
        root.setPadding(dp(18), dp(12), dp(18), dp(8));
        root.setOnApplyWindowInsetsListener((v, insets) -> { v.setPadding(dp(18) + insets.getSystemWindowInsetLeft(), dp(12) + insets.getSystemWindowInsetTop(), dp(18) + insets.getSystemWindowInsetRight(), dp(8) + insets.getSystemWindowInsetBottom()); return insets; });
        LinearLayout title = new LinearLayout(this); title.setGravity(Gravity.CENTER_VERTICAL);
        TextView brand = text("鲸鲸工作台", 20, foreground); brand.setTypeface(Typeface.DEFAULT, Typeface.BOLD); title.addView(brand, new LinearLayout.LayoutParams(0, -2, 1)); title.addView(text("候选版 0.8C2A7", 12, accent)); add(root, title, 12);
        ScrollView scroll = new ScrollView(this); scroll.setFillViewport(true); page = column(); page.setPadding(0, 0, 0, dp(16)); scroll.addView(page); root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        try { if (selected == 0) home(); else if (selected == 1) whale(); else more(); }
        catch (Exception error) { add(page, text(error instanceof IllegalArgumentException ? error.getMessage() : "本地数据暂时无法读取，未清空任何内容。", 16, foreground), 12); }
        LinearLayout tabs = new LinearLayout(this); tabs.setPadding(dp(6), dp(6), dp(6), dp(6)); tabs.setBackground(shape(0xee172538, 0x335b7690, 28));
        String[] labels = {"首页", "鲸鲸", "更多"};
        for (int i = 0; i < 3; i++) { final int index = i; Button tab = button(labels[i], () -> { selected = index; render(); }); tab.setContentDescription(labels[i]); tab.setBackground(shape(i == selected ? 0x664b7e99 : Color.TRANSPARENT, 0, 24)); tabs.addView(tab, new LinearLayout.LayoutParams(0, dp(52), 1)); }
        root.addView(tabs);
        if(wallpaper!=null){wallpaper.destroy();wallpaper=null;}
        android.widget.FrameLayout frame=new android.widget.FrameLayout(this);
        try{wallpaper=Wallpaper.view(this);if(wallpaper!=null){frame.addView(wallpaper,new android.widget.FrameLayout.LayoutParams(-1,-1));root.setBackgroundColor(0x99101e30);}}catch(Exception ignored){Toast.makeText(this,"背景暂不可用，已显示默认背景",Toast.LENGTH_SHORT).show();}
        frame.addView(root,new android.widget.FrameLayout.LayoutParams(-1,-1));setContentView(frame);StartupTrace.mark("home_content_ready");frame.postOnAnimation(()->StartupTrace.mark("home_animation_frame"));root.requestApplyInsets();
    }
    private void status(LinearLayout parent) { add(parent, text(engine.message, 13, accent), 10); Button sync = button(engine.busy.get() ? "正在同步…" : "立即同步", engine::sync); sync.setEnabled(!engine.busy.get()); add(parent, sync, 0); }
    private void home() throws Exception {
        LinearLayout shortcuts=card();row(shortcuts,button("日程计划",()->startActivity(new Intent(this,ScheduleActivity.class))),button("随手记列表",()->startActivity(new Intent(this,NotesActivity.class))));
        LinearLayout welcome=card();add(welcome,heading("今天，慢慢来，也往前走。"),8);add(welcome,text("狗修金，看看接下来的安排，再记下一点进展吧。",15,muted),8);status(welcome);

        new ScheduleUi(this,engine,page,this::render).render();
        LinearLayout life=card();add(life,heading("我的方向与经历"),8);row(life,button("人生地图",()->startActivity(new Intent(this,LifeActivity.class))),button("我的成就",()->startActivity(new Intent(this,LifeActivity.class).putExtra("mode","achievement"))));
        LinearLayout bills=card();add(bills,heading("账单与开销"),8);add(bills,button("查看账单、导入与月报",()->startActivity(new Intent(this,BillingActivity.class))),0);
        noteList();

    }
    private void noteList()throws Exception{LinearLayout panel=card();add(panel,heading("随手记"),8);add(panel,text("只搜索本机可用标题、正文和图片说明；离线范围不代表远端完整结果。",13,muted),8);add(panel,button("＋ 新建笔记",()->startActivity(new Intent(this,NoteActivity.class).putExtra("entity_id",UUID.randomUUID().toString()))),8);EditText search=new EditText(this);search.setText(noteQuery);search.setHint("搜索本机笔记");search.setTextColor(foreground);add(panel,search,4);row(panel,button("搜索",()->{noteQuery=search.getText().toString();render();}),button(deletedNotes?"查看正常笔记":"查看已删除",()->{deletedNotes=!deletedNotes;render();}));String query=noteQuery.toLowerCase(java.util.Locale.ROOT);java.util.List<JSONObject> homeNotes;if(query.isEmpty()){synchronized(engine.store){try(RecordQuery q=new RecordQuery(engine.store,true)){homeNotes=q.rows("type='note' AND deleted=?",new String[]{deletedNotes?"1":"0"},"json_extract(record_json,'$.updated_at') DESC,id",20,0);}}}else homeNotes=RecordQuery.types(engine.store,"note");int shown=0;for(JSONObject record:homeNotes)if("note".equals(record.optString("type"))&&record.optBoolean("deleted")==deletedNotes&&(record.optString("title")+"\n"+RichNote.text(record)).toLowerCase(java.util.Locale.ROOT).contains(query)){if(shown++>=20)continue;String label=record.optString("title").isBlank()?"未命名笔记":record.optString("title");add(panel,button(label+(RichNote.supported(record)?"":" · 未知格式只读"),()->startActivity(new Intent(this,NoteActivity.class).putExtra("entity_id",record.optString("id")))),6);}add(panel,text("首页最多展示最近20条匹配笔记，全部内容请进入随手记列表。",13,muted),6);}
    private void edit(JSONObject record) {
        try { RecordProtocol.requireEditable(record); } catch (Exception error) { fail(error); return; }
        if (engine.store.epoch().isEmpty()) { notice("需要首次同步", "先在更多中配置设备凭据并同步一次，然后可离线新增和修改。"); return; }
        EditText field = new EditText(this); field.setHint("记录标题，最多 500 字符"); field.setText(record == null ? "" : record.optString("title")); field.setMinLines(2); field.setMaxLines(5); field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        LinearLayout content = column(); content.setPadding(dp(20), 0, dp(20), 0); content.addView(field);
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle(record == null ? "新建记录" : "修改记录").setView(content).setNegativeButton("取消", null).setPositiveButton("保存到本机", null).create();
        dialog.setOnShowListener(v -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(w -> {
            try { engine.store.enqueueWrite(record == null ? "create" : "update", record == null ? UUID.randomUUID().toString() : record.getString("id"), record == null ? 0 : record.getLong("version"), field.getText().toString()); dialog.dismiss(); render(); }
            catch (Exception error) { field.setError(SyncEngine.readable(error)); }
        })); dialog.show();
    }
    private void remove(JSONObject record) {
        try { RecordProtocol.requireEditable(record); } catch (Exception error) { fail(error); return; }
        new AlertDialog.Builder(this).setTitle("删除这条记录？").setMessage("将保存一条删除命令；同步后可在 72 小时内从操作记录撤销。").setNegativeButton("保留", null).setPositiveButton("确认删除", (d,w) -> {
            try { engine.store.enqueueWrite("delete", record.getString("id"), record.getLong("version"), ""); render(); } catch (Exception error) { fail(error); }
        }).show();
    }
    private void whale() throws Exception {
        LinearLayout avatar=card();add(avatar,heading("鲸鲸在这里"),8);add(avatar,button("打开数字人（仅 App 内）",()->startActivity(new Intent(this,CompanionActivity.class))),0);
        LinearLayout chat=card();add(chat,heading("与鲸鲸聊天"),8);add(chat,button("打开会话与离线历史",()->startActivity(new Intent(this,ChatListActivity.class))),8);add(chat,text("模型与记忆由服务器统一处理。业务草案在聊天中核对后执行，手机无需CLI。",14,muted),0);
        LinearLayout intro = card(); add(intro, heading("鲸鲸的待确认事项"), 12); add(intro, text("这里保留后台草案。聊天中的业务操作请进入对应完整草案核对；你确认后才会写入数据。", 14, muted), 12); status(intro);
        JSONArray proposals = engine.proposals;
        if (proposals.length() == 0) { LinearLayout empty = card(); add(empty, text("暂无已读取的草案", 18, foreground), 8); add(empty, text("同步会读取后台草案。模型与 Codex 统一在服务器运行，手机不保存它们的登录信息。", 14, muted), 0); }
        for (int i = 0; i < proposals.length(); i++) {
            JSONObject proposal = proposals.getJSONObject(i); LinearLayout block = card(); JSONArray mutations = proposal.getJSONArray("mutations");
            add(block, text("待办提议 · " + mutations.length() + " 项", 18, foreground), 8); add(block, text("状态：" + proposal.optString("status"), 12, muted), 8);
            for (int j = 0; j < mutations.length(); j++) { JSONObject item = mutations.getJSONObject(j); add(block,text("操作："+item.optString("action")+" · 记录："+item.optString("entity_id")+" · 基准版本："+item.optLong("base_version"),14,foreground),6);if(item.optJSONObject("payload")!=null&&!item.getJSONObject("payload").toString().equals("{}"))RichUi.render(this,engine,block,item.getJSONObject("payload"));if(!item.optString("action").equals("create")){JSONObject current=RelationUi.find(engine.store.records(true),item.optString("entity_id"));if(current!=null){add(block,text("当前完整版本",14,accent),4);RichUi.render(this,engine,block,current);}} }
            if ("pending".equals(proposal.optString("status"))) {
                if (RecordProtocol.canConfirm(proposal, engine.store.records())) row(block, button("确认执行", () -> decide(proposal, "confirm")), button("取消提议", () -> decide(proposal, "cancel")));
                else { add(block,text("此草案含本版本尚无完整编辑预览的内容，不能在此确认执行。",13,muted),8);add(block,button("取消提议",()->decide(proposal,"cancel")),0); }
            }
        }
    }
    private void decide(JSONObject proposal, String decision) {
        if (!idle()) return;
        try { if (decision.equals("confirm") && !RecordProtocol.canConfirm(proposal, engine.store.records())) throw new IllegalStateException("此草案需要支持完整内容编辑的版本确认。"); } catch (Exception error) { fail(error); return; }
        new AlertDialog.Builder(this).setTitle(decision.equals("confirm") ? "确认执行这份草案？" : "取消这份草案？").setMessage(decision.equals("confirm") ? "后台会按草案中的版本执行。若有冲突或已过期，将保留现有数据。" : "取消后不会写入业务数据。").setNegativeButton("返回", null).setPositiveButton("确认", (d,w) -> {
            try { engine.store.enqueueAction("/v1/proposals/" + proposal.getString("id") + "/decision", new JSONObject().put("decision", decision)); engine.sync(); } catch (Exception error) { fail(error); }
        }).show();
    }
    private void more() throws Exception {
        LinearLayout shortcuts=card();add(shortcuts,heading("我的工作台"),12);row(shortcuts,button("日程计划",()->startActivity(new Intent(this,ScheduleActivity.class))),button("随手记列表",()->startActivity(new Intent(this,NotesActivity.class))));row(shortcuts,button("人生地图",()->startActivity(new Intent(this,LifeActivity.class))),button("我的成就",()->startActivity(new Intent(this,LifeActivity.class).putExtra("mode","achievement"))));row(shortcuts,button("账单与开销",()->startActivity(new Intent(this,BillingActivity.class))),button("连接设置",()->startActivity(new Intent(this,ConnectionActivity.class))));row(shortcuts,button("记忆与 Skills",()->startActivity(new Intent(this,MemoryActivity.class))),button("鲸鲸数字人",()->startActivity(new Intent(this,CompanionActivity.class))));

        LinearLayout appearance=card();row(appearance,button("深海蓝",()->{WorkbenchStyle.theme(this,false);render();}),button("暮色紫",()->{WorkbenchStyle.theme(this,true);render();}));add(appearance,heading("外观与背景"),8);add(appearance,text("支持 JPG、PNG、GIF、WebP、静态 HTML，最大 8 MiB。HTML 不运行脚本、不联网、不读文件。背景仅存本机。",13,muted),8);row(appearance,button("选择背景",()->{Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT);pick.setType("*/*");pick.addCategory(Intent.CATEGORY_OPENABLE);pick.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"image/jpeg","image/png","image/gif","image/webp","text/html"});startActivityForResult(pick,801);}),button("恢复默认",()->{Wallpaper.file(this).delete();render();}));

        LinearLayout memory=card();add(memory,button("记忆、固定人格与 Skills",()->startActivity(new Intent(this,MemoryActivity.class))),0);
        LinearLayout billing=card();add(billing,button("账单与开销",()->startActivity(new Intent(this,BillingActivity.class))),0);
        LinearLayout settings = card(); add(settings, heading("连接与同步"), 12); add(settings, text("后台：" + engine.settings.url() + "\n设备凭据：" + (engine.settings.hasToken() ? "已加密保存在本机" : "未配置"), 13, muted), 12);
        row(settings, button("连接设置", ()->startActivity(new Intent(this,ConnectionActivity.class))), button("立即同步", engine::sync)); add(settings, text(engine.message, 13, accent), 0);
        LinearLayout permissions = card(); add(permissions, text("日程提醒", 17, foreground), 8); add(permissions, text(engine.reminders.status()+"\n本机已缓存日程可离线提醒。强制停止应用后需重新打开；未同步的远端变化尚不可见。", 13, muted), 10); add(permissions, button("通知权限与渠道设置", () -> { if (android.os.Build.VERSION.SDK_INT >= 33 && checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED) requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS}, 200); else startActivity(new Intent("android.settings.APP_NOTIFICATION_SETTINGS").putExtra("android.provider.extra.APP_PACKAGE", getPackageName())); }), 8);
        if(android.os.Build.VERSION.SDK_INT>=31)add(permissions,button("允许精确闹钟",()->startActivity(new Intent(android.provider.Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,Uri.parse("package:"+getPackageName())))),0);
        for(JSONObject draft:engine.store.drafts())if(!draft.isNull("conflict")){LinearLayout block=card();add(block,text("待核对 · "+draft.getJSONObject("payload").optString("title"),17,foreground),8);add(block,button("核对完整内容",()->DraftReview.show(this,engine,draft.optString("entity_id"))),0);}
        attachments();
        LinearLayout restore = card(); add(restore, text("后台恢复或切换", 17, foreground), 8); add(restore, text("历史分支变化时会停止自动提交。重新拉取只重置服务端缓存，保留所有原始离线命令供你核对。", 13, muted), 10); add(restore, button("明确重置服务端缓存", this::reset), 8);add(restore,button("查看保留的旧快照",this::oldSnapshots),0);
        add(page, text("操作记录与待同步队列", 18, foreground), 12);
        List<JSONObject> entries = engine.store.outbox(true); if (entries.isEmpty()) add(page, text("还没有本地操作。", 14, muted), 16);
        int shown = 0;
        for (JSONObject entry : entries) {
            if (++shown > 60) { add(page, text("仅展示最近 60 条；完整记录保留在本机数据库。", 13, muted), 10); break; }
            LinearLayout block = card(); JSONObject body = entry.getJSONObject("body"); String title = body.optJSONObject("payload") == null ? (entry.getString("path").endsWith("/undo") ? "撤销操作" : "草案决策") : body.getJSONObject("payload").optString("title", "删除记录");
            add(block, text(title, 16, foreground), 6); String state = entry.getString("state"); add(block, text(stateName(state) + (entry.optString("error").isEmpty() ? "" : " · " + entry.optString("error")), 12, accent), 8);
            add(block, button("查看原内容与回执", () -> details(entry)), 8);
            if (!engine.drafts.owns(entry.getString("command_id")) && (state.equals("conflict") || state.equals("failed") || (state.equals("pending") && entry.optLong("attempts") == 0))) add(block, button("放弃这条本地命令", () -> cancel(entry)), 8);
            if (state.equals("failed") && engine.store.epoch().equals(body.optString("epoch"))) { if(RecordProtocol.legacyCommand(body,engine.store.records())&&(entry.optJSONObject("receipt")==null||!RecordProtocol.hasTypedRecord(entry.getJSONObject("receipt"))))add(block, button("使用原编号重试", () -> { if (!idle()) return; try { engine.store.retry(entry.getString("command_id")); engine.sync(); } catch (Exception error) { fail(error); } }), 8);else add(block,text("完整原命令已保留；此版本不提供笔记或关联的人工重试编辑入口。",13,muted),8); }
            JSONObject receipt = entry.optJSONObject("receipt");
            if (state.equals("acked") && receipt != null && "completed".equals(receipt.optString("status")) && !receipt.optBoolean("undone") && receipt.optLong("undo_until") >= System.currentTimeMillis()) { add(block, button("预览并撤销这次操作", () -> RichUi.undo(this,engine,receipt)), 0); }
            if (state.equals("pending") && entry.optLong("attempts") > 0) add(block, text("已尝试发送，结果尚未确认。需用原编号重试，不能直接丢弃。", 12, muted), 0);
        }
    }
    private void details(JSONObject entry) { try { new AlertDialog.Builder(this).setTitle("原始命令与服务回执").setMessage(entry.toString(2)).setPositiveButton("关闭", null).show(); } catch (Exception error) { fail(error); } }
    private void attachments() throws Exception {
        LinearLayout panel = card(); add(panel, text("附件 · 图片与 PDF", 18, foreground), 8); add(panel, text("选择后先保存到本机，前台联网后自动上传。下载校验通过后才标记可离线打开；每个文件最多 20 MiB。", 13, muted), 10);
        add(panel, button("选择图片或 PDF", () -> {
            if (!idle()) return;
            Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/*", "application/pdf"}); startActivityForResult(picker, 100);
        }), 10);
        JSONArray items = engine.attachments.items();
        if (items.length() == 0) add(panel, text("尚无附件。联网同步可读取后台附件列表。", 13, muted), 0);
        for (int i = 0; i < items.length(); i++) {
            JSONObject item = items.getJSONObject(i); boolean cached = engine.attachments.cached(item);
            add(panel, text(item.getString("filename"), 15, foreground), 5);
            String state = item.optString("upload_state", "");
            add(panel, text((cached ? "本机已有完整文件" : "尚未缓存") + " · " + (item.optLong("size", 0) / 1024) + " KiB" + (state.equals("pending") ? " · 待上传" : state.equals("failed") ? " · 上传需核对" : ""), 12, muted), 8);
            if (cached) add(panel, button("离线打开", () -> openAttachment(item)), 12);
            else if ("complete".equals(item.optString("status"))) add(panel, button("下载并校验", () -> { if (idle()) engine.attachmentTask("正在下载并校验附件…", () -> engine.attachments.download(new Api(engine.settings.url(), engine.settings.token()), item)); }), 12);
            else add(panel, text("后台文件未完整上传，暂不可下载。", 12, muted), 12);
        }
    }
    @Override protected void onActivityResult(int requestCode, int resultCode, Intent result) {
        super.onActivityResult(requestCode, resultCode, result);
        if(requestCode==801&&resultCode==RESULT_OK&&result!=null&&result.getData()!=null){engine.localExecutor.execute(()->{try{Wallpaper.save(this,result.getData());runOnUiThread(this::render);}catch(Exception e){runOnUiThread(()->fail(e));}});return;}
        if (requestCode == 100 && resultCode == RESULT_OK && result != null && result.getData() != null) {
            Uri uri = result.getData(); String epoch = engine.store.epoch(),scope=engine.settings.url(); engine.localExecutor.execute(()->{try{engine.attachments.stage(uri,epoch,scope);engine.localSaved();}catch(Exception e){runOnUiThread(()->fail(e));}});
        }
    }
    private void openAttachment(JSONObject item) {
        try {
            Uri uri = Uri.parse("content://" + getPackageName() + ".attachments/" + item.getString("id"));
            Intent open = new Intent(Intent.ACTION_VIEW).setDataAndType(uri, item.getString("mime")).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            open.setClipData(android.content.ClipData.newRawUri("鲸鲸附件", uri)); startActivity(open);
        } catch (android.content.ActivityNotFoundException missing) { notice("需要文件查看器", "文件已完整缓存在本机，请安装可查看该图片或 PDF 的应用后再打开。"); }
        catch (Exception error) { fail(error); }
    }
    private void cancel(JSONObject entry) {
        if (!idle()) return;
        new AlertDialog.Builder(this).setTitle("放弃本地命令？").setMessage("保留原始内容和历史标记，不再自动提交。冲突时可查看双方内容，回到首页以最新版本重新编辑。").setNegativeButton("保留", null).setPositiveButton("放弃", (d,w) -> { try { engine.store.cancel(entry.getString("command_id")); engine.scheduleReminders(); render(); } catch (Exception error) { fail(error); } }).show();
    }
    private void undo(JSONObject receipt) {
        if (!idle()) return;
        new AlertDialog.Builder(this).setTitle("撤销这次操作？").setMessage("将作为新命令提交。如果记录随后已被修改，后台会拒绝覆盖。").setNegativeButton("返回", null).setPositiveButton("确认撤销", (d,w) -> { try { engine.store.enqueueAction("/v1/commands/" + receipt.getString("command_id") + "/undo", new JSONObject()); engine.sync(); } catch (Exception error) { fail(error); } }).show();
    }
    @Override protected void onDestroy(){if(wallpaper!=null){wallpaper.destroy();wallpaper=null;}super.onDestroy();}
    private void settings() {
        if (!idle()) return;
        LinearLayout content = column(); content.setPadding(dp(20), 0, dp(20), 0);
        EditText url = new EditText(this); url.setSingleLine(true); url.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI); url.setText(engine.settings.url()); content.addView(url);
        EditText token = new EditText(this); token.setSingleLine(true); token.setHint("设备令牌（留空保留已有值）"); token.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD); token.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO); content.addView(token);
        content.addView(text("设备令牌由本地管理员生成，不是模型 API Key。手机不进行 Codex CLI 登录。开发版可通过 adb reverse 访问本机后台。", 13, muted));
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("后台与设备凭据").setView(content).setNegativeButton("取消", null).setPositiveButton("保存", null).create();
        dialog.setOnShowListener(v -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(w -> {
            try { String address = Api.validateUrl(url.getText().toString()); String secret = token.getText().toString().trim(); if (!secret.isEmpty() && !secret.matches("[A-Za-z0-9_-]{20,200}")) throw new IllegalArgumentException("设备令牌格式不正确"); engine.changeConnection(address, secret); token.setText(""); dialog.dismiss(); render(); }
            catch (Exception error) { url.setError(SyncEngine.readable(error)); }
        })); dialog.show();
    }
    private void oldSnapshots(){try{LinearLayout list=column();JSONArray snapshots=engine.store.snapshots();for(int n=0;n<snapshots.length();n++){JSONObject item=snapshots.getJSONObject(n);add(list,button(item.optString("scope")+" · "+android.text.format.DateFormat.format("yyyy-MM-dd HH:mm",item.getLong("at")),()->{try{LinearLayout records=column();for(JSONObject record:engine.store.snapshotRecords(item.optString("id")))add(records,button(record.optString("title"),()->notice("旧快照 · 只读",record.toString())),8);ScrollView scroll=new ScrollView(this);scroll.addView(records);new AlertDialog.Builder(this).setTitle("保留的记录").setView(scroll).setPositiveButton("关闭",null).show();}catch(Exception e){fail(e);}}),8);}if(snapshots.length()==0)add(list,text("暂未产生旧快照。",16,foreground),8);ScrollView scroll=new ScrollView(this);scroll.addView(list);new AlertDialog.Builder(this).setTitle("旧服务器快照 · 只读").setView(scroll).setPositiveButton("关闭",null).show();}catch(Exception e){fail(e);}}
    private void reset() {
        if (!idle()) return;
        new AlertDialog.Builder(this).setTitle("重置缓存并重新拉取？").setMessage("已下载的服务端快照会转存为只读旧快照；所有离线命令和回执都会保留。请配置目标后台后再次同步。旧 epoch 命令不能自动改成新 epoch，需逐条核对后重新编辑。").setNegativeButton("返回", null).setPositiveButton("重置缓存", (d,w) -> { try { engine.resetSnapshot(); engine.scheduleReminders(); render(); } catch(Exception error) { fail(error); } }).show();
    }
}
