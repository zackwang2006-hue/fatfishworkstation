package cn.jingjing.workstation;

import android.app.Instrumentation;
import android.content.Intent;
import android.os.Bundle;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;

final class BillingSchedulerChecks {
    private static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
    private static final class Clock implements SyncScheduler.Timer {
        long now=1000,due,when;boolean allowed=true,busy;int starts;Runnable queued;
        final SyncScheduler scheduler=new SyncScheduler(this,()->now,()->due,()->allowed,()->busy,()->{check(!busy,"reentrant start");busy=true;starts++;});
        public void post(Runnable task,long delay){check(queued==null,"multiple pending timers");queued=task;when=now+delay;}
        public void cancel(Runnable task){if(queued==task)queued=null;}
        void advance(long time){now=time;if(queued!=null&&when<=now){Runnable task=queued;queued=null;task.run();}}
        void complete(long time,long delay){now=time;busy=false;due=now+delay;scheduler.request();}
    }
    static void run(Consumer<String> pass){
        Clock c=new Clock();c.scheduler.enter();c.advance(1000);check(c.starts==1,"first foreground did not start");c.complete(1275,2000);check(c.when==3275,"deadline was rounded to another polling tick");c.advance(3274);check(c.starts==1,"early healthy sync");c.advance(3275);check(c.starts==2,"missed exact success+2s deadline");pass.accept("production scheduler runs once at success+2000ms without tick-phase delay");
        c=new Clock();c.due=6000;c.scheduler.enter();c.scheduler.enter();c.scheduler.leave();check(c.queued!=null,"one active Activity lost timer");c.scheduler.leave();check(c.queued==null,"background timer retained");c.advance(7000);check(c.starts==0,"background started sync");c.scheduler.enter();c.advance(7000);check(c.starts==1,"overdue foreground did not resume");pass.accept("nested foreground, last Activity cancellation and overdue resume");
        c=new Clock();c.due=5000;c.scheduler.enter();c.scheduler.leave();c.now=2000;c.scheduler.enter();check(c.when==5000,"resume bypassed retry deadline");c.advance(4999);check(c.starts==0,"early retry on foreground");c.advance(5000);check(c.starts==1,"retry deadline missed");pass.accept("foreground return preserves remaining failure backoff");
        c=new Clock();c.due=9000;c.scheduler.enter();for(int i=0;i<100;i++)c.scheduler.request();check(c.when==9000,"coalesced request changed backoff");c.advance(9000);check(c.starts==1&&c.queued==null,"timer storm or repeated callback");for(int i=0;i<100;i++)c.scheduler.request();check(c.queued==null&&c.starts==1,"busy worker reentered");c.complete(9400,2000);c.advance(11400);check(c.starts==2,"completion failed to reschedule");pass.accept("100 requests coalesce, busy work cannot reenter, completion re-arms");
        c=new Clock();c.due=61000;c.scheduler.enter();c.advance(60000);check(c.starts==0,"max backoff bypassed");c.advance(61000);check(c.starts==1,"max backoff not retried");pass.accept("sixty-second backoff retained without periodic polling");
        c=new Clock();c.scheduler.enter();c.allowed=false;c.scheduler.request();check(c.queued==null,"paused authorization left timer");c.advance(10000);check(c.starts==0,"paused authorization ran");c.allowed=true;c.scheduler.request();c.advance(10000);check(c.starts==1,"reauthorized foreground did not resume");pass.accept("missing credential or permanent pause cancels until authorization resumes");
        c=new Clock();c.due=3000;c.scheduler.enter();Runnable early=c.queued;c.queued=null;c.now=2000;early.run();check(c.starts==0&&c.when==3000,"early timer bypassed due");c.advance(3000);check(c.starts==1,"early timer lost deadline");pass.accept("early timer and wall-clock rollback preserve the future deadline");
        c=new Clock();c.due=3000;c.scheduler.enter();Runnable stale=c.queued;c.scheduler.leave();c.now=4000;stale.run();check(c.starts==0,"cancelled callback started background work");c.scheduler.enter();c.advance(4000);check(c.starts==1,"cancel race lost foreground request");pass.accept("already-dispatched callback still checks background cancellation");
    }
    private static void await(BooleanSupplier ready,String message)throws Exception{long end=System.currentTimeMillis()+10000;while(!ready.getAsBoolean()&&System.currentTimeMillis()<end)Thread.sleep(20);check(ready.getAsBoolean(),message);}
    static void network(Instrumentation test,SyncEngine e,Bundle args,Consumer<String> pass)throws Exception{
        Api api=new Api(args.getString("url"),args.getString("token"));e.changeConnection(api.base,args.getString("token"));test.waitForIdleSync();Thread.sleep(250);check(e.store.epoch().isEmpty()&&!e.busy.get(),"connection change started background sync");pass.accept("actual engine waits for foreground after configuring credentials");
        MainActivity first=(MainActivity)test.startActivitySync(new Intent(test.getTargetContext(),MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));await(()->e.lastSuccessAt>0&&!e.busy.get(),"foreground initial auto sync");long initial=e.lastSuccessAt;await(()->e.lastSuccessAt>initial&&!e.busy.get(),"healthy automatic deadline never ran");long interval=e.lastSuccessAt-initial;check(interval>=1900&&interval<3500,"healthy success interval retained double wait: "+interval);pass.accept("actual HTTP healthy automatic interval "+interval+"ms after previous success");
        java.lang.reflect.Field failures=SyncEngine.class.getDeclaredField("failureCount");failures.setAccessible(true);
        api.call("/__test/fail-pulls",DraftState.object("count",1));await(()->{try{return failures.getInt(e)==1&&!e.busy.get();}catch(Exception x){throw new RuntimeException(x);}},"synthetic pull failure not observed");long retry=e.nextAttemptAt,before=e.lastSuccessAt;test.runOnMainSync(()->{for(int i=0;i<100;i++)e.localSaved();});test.waitForIdleSync();check(e.nextAttemptAt==retry&&failures.getInt(e)==1,"typing bypassed real failure backoff");await(()->e.lastSuccessAt>before&&!e.busy.get(),"failure did not recover automatically");check(e.lastSuccessAt>=retry&&failures.getInt(e)==0,"retry ran before deadline");pass.accept("actual transient pull failure preserves original deadline across 100 saves and retries automatically");
        test.runOnMainSync(first::finish);test.waitForIdleSync();Thread.sleep(250);await(()->!e.busy.get(),"sync still busy after stop");long stopped=e.lastSuccessAt;Thread.sleep(2500);check(e.lastSuccessAt==stopped&&!e.busy.get(),"background automatic work continued");pass.accept("actual Activity stop cancels automatic schedule");
        MainActivity resumed=(MainActivity)test.startActivitySync(new Intent(test.getTargetContext(),MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));await(()->e.lastSuccessAt>stopped&&!e.busy.get(),"foreground did not recover overdue sync");test.runOnMainSync(resumed::finish);test.waitForIdleSync();pass.accept("actual Activity resume recovers overdue automatic sync without manual refresh");
    }
}
