package cn.jingjing.workstation;

import java.util.function.BooleanSupplier;
import java.util.function.LongSupplier;

/** Main-thread, one deadline timer. Finishing work supplies its next due time. */
final class SyncScheduler {
    interface Timer { void post(Runnable task,long delay); void cancel(Runnable task); }
    private final Timer timer;
    private final LongSupplier now,due;
    private final BooleanSupplier allowed,busy;
    private final Runnable start;
    private int foreground;
    private final Runnable tick=this::fire;

    SyncScheduler(Timer timer,LongSupplier now,LongSupplier due,BooleanSupplier allowed,BooleanSupplier busy,Runnable start){
        this.timer=timer;this.now=now;this.due=due;this.allowed=allowed;this.busy=busy;this.start=start;
    }
    void enter(){if(++foreground==1)request();}
    void leave(){foreground=Math.max(0,foreground-1);if(foreground==0)cancel();}
    void cancel(){timer.cancel(tick);}
    void request(){
        cancel();
        if(foreground<=0||!allowed.getAsBoolean()||busy.getAsBoolean())return;
        timer.post(tick,Math.max(0,due.getAsLong()-now.getAsLong()));
    }
    private void fire(){
        if(foreground<=0||!allowed.getAsBoolean()||busy.getAsBoolean())return;
        if(now.getAsLong()<due.getAsLong()){request();return;}
        start.run();
    }
}
