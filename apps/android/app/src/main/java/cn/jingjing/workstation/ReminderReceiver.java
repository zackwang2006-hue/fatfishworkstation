package cn.jingjing.workstation;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Boot/package/time changes and alarms rebuild only from the durable local snapshot. */
public final class ReminderReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        String action = intent == null ? null : intent.getAction();
        if (!java.util.Arrays.asList("cn.jingjing.workstation.REMIND", Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED, Intent.ACTION_TIME_CHANGED, Intent.ACTION_TIMEZONE_CHANGED, AlarmPermission.ACTION).contains(action)) return;
        PendingResult pending = goAsync(); SyncEngine engine = SyncEngine.get(context);
        engine.executor.execute(() -> { try { engine.reminders.reconcile(true); } catch (Exception error) { engine.message = "本地提醒暂未重排；日程已保留，请打开应用检查。"; } finally { pending.finish(); engine.notifyUi(false); } });
    }
    private static final class AlarmPermission { static final String ACTION = "android.app.action.SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED"; }
}
