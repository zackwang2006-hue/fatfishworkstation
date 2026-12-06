package cn.jingjing.workstation;

import android.Manifest;
import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import android.net.Uri;
import android.os.Build;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;

/** One native alarm wakes the next due group; immutable notification keys survive process restart. */
final class ReminderManager implements AutoCloseable {
    static final String CHANNEL = "jingjing.schedule.v1";
    private final Context context;
    private final LocalStore store;
    private final SQLiteOpenHelper helper;
    private final AlarmManager alarms;
    private final NotificationManager notifications;
    private final String namespace;
    private final Intent tickIntent;
    private boolean armed;
    ReminderManager(Context context, LocalStore store) { this(context, store, "jingjing-reminders.db", "schedule", new Intent(context, ReminderReceiver.class)); }
    ReminderManager(Context context, LocalStore store, String database, String namespace, Intent tickIntent) {
        this.context = context.getApplicationContext(); this.store = store; this.namespace = namespace; this.tickIntent = tickIntent;
        alarms = context.getSystemService(AlarmManager.class); notifications = context.getSystemService(NotificationManager.class);
        helper = new SQLiteOpenHelper(context, database, null, 1) {
            public void onCreate(SQLiteDatabase db) { db.execSQL("CREATE TABLE reminders(id TEXT PRIMARY KEY,entity_id TEXT NOT NULL,fire_at INTEGER NOT NULL,payload TEXT NOT NULL,active INTEGER NOT NULL,fired_at INTEGER)"); }
            public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) { throw new IllegalStateException("unsupported reminder ledger version"); }
        };
        NotificationChannel channel = new NotificationChannel(CHANNEL, "日程与关键节点", NotificationManager.IMPORTANCE_HIGH); channel.setDescription("来自已保存在本机的活动和关键节点"); notifications.createNotificationChannel(channel);
    }
    boolean notificationsAllowed() { if (Build.VERSION.SDK_INT >= 33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return false; NotificationChannel channel = notifications.getNotificationChannel(CHANNEL); return notifications.areNotificationsEnabled() && channel != null && channel.getImportance() != NotificationManager.IMPORTANCE_NONE; }
    boolean exactAllowed() { return Build.VERSION.SDK_INT < 31 || alarms.canScheduleExactAlarms(); }
    String status() { return !notificationsAllowed() ? "通知未开启，日程仍会保存；请在设置中允许通知。" : exactAllowed() ? "已允许精确闹钟；系统省电与强制停止仍可能影响送达。" : "正在使用普通系统闹钟，可能延迟；可在设置中允许精确闹钟。"; }
    private PendingIntent tick() { Intent intent = new Intent(tickIntent).setAction("cn.jingjing.workstation.REMIND").setData(Uri.parse("jingjing-reminder://tick/" + namespace)); return PendingIntent.getBroadcast(context, 0, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE); }
    private void arm(long at, boolean exact) {
        PendingIntent pending = tick(); alarms.cancel(pending);
        if (exact && exactAllowed()) { try { alarms.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pending); armed = true; return; } catch (SecurityException revoked) {} }
        alarms.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pending); armed = true;
    }
    synchronized List<JSONObject> ledger() throws Exception {
        List<JSONObject> result = new ArrayList<>();
        try (Cursor cursor = helper.getReadableDatabase().rawQuery("SELECT id,payload,active,fired_at FROM reminders ORDER BY fire_at", null)) { while (cursor.moveToNext()) { JSONObject item = new JSONObject(cursor.getString(1)); item.put("active", cursor.getInt(2) == 1); item.put("fired_at", cursor.isNull(3) ? JSONObject.NULL : cursor.getLong(3)); result.add(item); } } return result;
    }
    synchronized void reconcile(boolean deliverDue) throws Exception {
        long now = System.currentTimeMillis(); List<JSONObject> records = RecordQuery.activeTypes(store,"event"); List<JSONObject> plan = Schedule.reminders(records, now - Schedule.DAY, now + 32 * Schedule.DAY, store.epoch());
        SQLiteDatabase db = helper.getWritableDatabase(); HashMap<String,JSONObject> previous = new HashMap<>(); for (JSONObject row : ledger()) previous.put(row.getString("id"), row);
        List<String> removed = new ArrayList<>(); db.beginTransaction();
        try {
            db.execSQL("UPDATE reminders SET active=0");
            for (JSONObject item : plan) {
                String id = item.getString("id"); JSONObject old = previous.get(id);
                // Do not manufacture catch-up reminders for newly imported historical events.
                if (item.getLong("fire_at") < now && (old == null || !old.getBoolean("active"))) continue;
                ContentValues value = new ContentValues(); value.put("id", id); value.put("entity_id", item.getString("entity_id")); value.put("fire_at", item.getLong("fire_at")); value.put("payload", item.toString()); value.put("active", 1);
                if (old != null && !old.isNull("fired_at")) value.put("fired_at", old.getLong("fired_at")); else value.putNull("fired_at");
                if (db.insertWithOnConflict("reminders", null, value, SQLiteDatabase.CONFLICT_REPLACE) < 0) throw new android.database.sqlite.SQLiteException("reminder plan not saved");
            }
            try (Cursor cursor = db.rawQuery("SELECT id FROM reminders WHERE active=0", null)) { while (cursor.moveToNext()) removed.add(cursor.getString(0)); }
            db.setTransactionSuccessful();
        } finally { db.endTransaction(); }
        for (String id : removed) notifications.cancel(namespace + id, 0);
        if (deliverDue && notificationsAllowed()) {
            for (JSONObject item : ledger()) if (item.getBoolean("active") && item.isNull("fired_at") && item.getLong("fire_at") <= now) {
                String id = item.getString("id"), title = item.getString("event_title");
                String detail = item.getString("kind").equals("event") ? "活动开始" : item.getString("title");
                detail += " · " + Schedule.dateTime(item.getLong("target_at"));
                Intent open = new Intent(context, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                PendingIntent content = PendingIntent.getActivity(context, 0, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
                Notification notification = new Notification.Builder(context, CHANNEL).setSmallIcon(cn.jingjing.workstation.R.drawable.ic_notification_whale).setContentTitle(title).setContentText(detail).setStyle(new Notification.BigTextStyle().bigText(detail)).setContentIntent(content).setAutoCancel(true).setOnlyAlertOnce(true).setCategory(Notification.CATEGORY_EVENT).build();
                try { notifications.notify(namespace + id, 0, notification); } catch (SecurityException denied) { break; }
                ContentValues fired = new ContentValues(); fired.put("fired_at", now); if (db.update("reminders", fired, "id=? AND fired_at IS NULL", new String[]{id}) != 1) throw new android.database.sqlite.SQLiteException("delivery receipt not saved");
            }
        }
        Long next = null;
        try (Cursor cursor = db.rawQuery("SELECT MIN(fire_at) FROM reminders WHERE active=1 AND fired_at IS NULL", null)) { if (cursor.moveToFirst() && !cursor.isNull(0)) next = cursor.getLong(0); }
        boolean hasEvents = records.stream().anyMatch(record -> record.optJSONObject("event") != null && !record.optJSONObject("event").optBoolean("completed"));
        if (!notificationsAllowed() || !hasEvents) { alarms.cancel(tick()); armed = false; return; }
        long maintenance = now + 12 * 3600000L;
        arm(next == null ? maintenance : Math.max(now + 1000, Math.min(next, maintenance)), next != null && next <= maintenance);
    }
    synchronized void cancelAll() throws Exception { alarms.cancel(tick()); armed = false; for (JSONObject item : ledger()) notifications.cancel(namespace + item.getString("id"), 0); }
    @Override public void close() { helper.close(); }
}
