package cn.jingjing.workstation;
import android.app.*;import android.graphics.Rect;import android.view.*;import android.widget.*;import org.json.*;
/** Exercises the native recycled viewport; never calls adapter.getView or business callbacks directly. */
final class LedgerUiChecks {
 static void check(boolean value,String why){if(!value)throw new AssertionError(why);}
 static Button tagged(View v,String tag){if(v.getVisibility()!=View.VISIBLE)return null;if(v instanceof Button&&tag.equals(v.getTag()))return (Button)v;if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++){Button b=tagged(g.getChildAt(i),tag);if(b!=null)return b;}}return null;}
 static Button named(View v,String label){if(v.getVisibility()!=View.VISIBLE)return null;if(v instanceof Button&&label.equals(((Button)v).getText().toString()))return (Button)v;if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++){Button b=named(g.getChildAt(i),label);if(b!=null)return b;}}return null;}
 static void ready(Instrumentation t,BillingActivity a){ready(t,a,false);}
 static void readyWithRow(Instrumentation t,BillingActivity a){ready(t,a,true);}
 static void ready(Instrumentation t,BillingActivity a,boolean requireRow){t.runOnMainSync(()->{try{
  ListView list=a.testList();check(list!=null&&list.isAttachedToWindow()&&list.getChildCount()>0&&list.getWidth()>0,"native ledger viewport not laid out");JSONArray rows=a.testLedger().getJSONArray("entries");check(list.getAdapter().getCount()==list.getHeaderViewsCount()+rows.length()+list.getFooterViewsCount(),"page model and adapter differ");
  int visibleRows=0;for(int child=0;child<list.getChildCount();child++){int index=list.getFirstVisiblePosition()+child-list.getHeaderViewsCount();if(index<0||index>=rows.length())continue;JSONObject row=rows.getJSONObject(index);Button button=tagged(list.getChildAt(child),"ledger-entry:"+row.getString("id"));check(button!=null&&button.isAttachedToWindow()&&button.hasOnClickListeners(),"visible row is not bound to current full record "+index);check(button.getText().toString().startsWith(row.optString("title").isBlank()?"未命名":row.optString("title")),"recycled row text belongs to an old record");if(button.getGlobalVisibleRect(new Rect()))visibleRows++;}check(!requireRow||rows.length()==0||visibleRows>0,"complete page has no actual visible bound row");
 }catch(Exception e){throw new RuntimeException(e);}});}
 static void position(Instrumentation t,BillingActivity a,int position){t.runOnMainSync(()->a.testList().setSelectionFromTop(position,0));t.waitForIdleSync();ready(t,a);t.runOnMainSync(()->{ListView list=a.testList();check(position>=list.getFirstVisiblePosition()&&position<=list.getLastVisiblePosition(),"native scroll did not reach adapter position "+position);});}
 static Button row(Instrumentation t,BillingActivity a,int index)throws Exception{JSONObject row=a.testLedger().getJSONArray("entries").getJSONObject(index);int[] offset={0};t.runOnMainSync(()->offset[0]=a.testList().getHeaderViewsCount());position(t,a,offset[0]+index);Button[] result={null};t.runOnMainSync(()->{result[0]=tagged(a.testList(),"ledger-entry:"+row.optString("id"));check(result[0]!=null&&result[0].getGlobalVisibleRect(new Rect()),"target row not actually visible");});return result[0];}
 static Button footer(Instrumentation t,BillingActivity a,String label){int[] end={0};t.runOnMainSync(()->end[0]=a.testList().getAdapter().getCount()-1);position(t,a,end[0]);Button[] result={null};t.runOnMainSync(()->{result[0]=named(a.testList(),label);if(result[0]!=null)result[0].requestRectangleOnScreen(new Rect(0,0,result[0].getWidth(),result[0].getHeight()),true);});t.waitForIdleSync();t.runOnMainSync(()->{if(result[0]!=null)check(result[0].getGlobalVisibleRect(new Rect()),"footer control not actually visible");});return result[0];}
 static int[] anchor(Instrumentation t,BillingActivity a){int[] result={0,0};t.runOnMainSync(()->{ListView list=a.testList();result[0]=list.getFirstVisiblePosition();result[1]=list.getChildAt(0).getTop();});return result;}
 private static final class AllocationHistory {final java.lang.ref.WeakReference<ListView> list;final int created;AllocationHistory(ListView view,int count){list=new java.lang.ref.WeakReference<>(view);created=count;}}
 private static final java.util.WeakHashMap<BillingActivity,AllocationHistory> allocationHistory=new java.util.WeakHashMap<>();
 static void recycled(Instrumentation t,BillingActivity a){
  final Throwable[] failure={null};final int[] measured=new int[8];final boolean[] first={true};
  t.runOnMainSync(()->{try{
   ListView list=a.testList();int height=list.getHeight();check(height>0,"cannot bound recycling before viewport layout");
   // 48dp is the real button minimum; margins only reduce visible capacity. Include one clipped row.
   int minimumRow=Math.max(1,(int)(48*list.getResources().getDisplayMetrics().density));
   int capacity=(height+minimumRow-1)/minimumRow+1,created=a.testCreatedRowViews(),mounted=0;
   for(int i=0;i<list.getChildCount();i++){int row=list.getFirstVisiblePosition()+i-list.getHeaderViewsCount();if(row>=0&&row<a.testLedger().optJSONArray("entries").length())mounted++;}
   AllocationHistory previous=allocationHistory.get(a);first[0]=previous==null||previous.list.get()!=list;
   int delta=first[0]?created:created-previous.created,bound=first[0]?Math.min(99,3*capacity):capacity;
   measured[0]=created;measured[1]=delta;measured[2]=bound;measured[3]=mounted;measured[4]=capacity;measured[5]=height;measured[6]=minimumRow;measured[7]=first[0]?0:previous.created;
   // Initial active/scrap/measurement pools may total three viewports. Later full-page traversals
   // may allocate one viewport of replacements, but never rebuild all100 records per transition.
   // Lifetime allocation is deliberately not bounded: transient measurement views can be collected.
   check(mounted<=capacity,"attached ledger rows exceeded viewport capacity: mounted="+mounted+" capacity="+capacity);
   check(delta>=0&&delta<=bound,"ledger row allocation transition exceeded viewport bound: created="+created+" delta="+delta+" bound="+bound);
   allocationHistory.put(a,new AllocationHistory(list,created));
  }catch(Throwable error){failure[0]=error;}});
  android.os.Bundle evidence=new android.os.Bundle();evidence.putString("stream","RECYCLE_BOUND cumulative_created="+measured[0]+" delta="+measured[1]+" allocation_bound="+measured[2]+" mounted_rows="+measured[3]+" viewport_capacity="+measured[4]+" viewport_px="+measured[5]+" minimum_row_px="+measured[6]+" previous_created="+measured[7]+" initial_viewport="+first[0]);t.sendStatus(0,evidence);
  // Allocation/attachment evidence does not prove retained-heap stability; endurance tests cover that.
  // Report assertion failure on the instrumentation thread instead of crashing the app main thread.
  if(failure[0] instanceof AssertionError)throw (AssertionError)failure[0];if(failure[0]!=null)throw new RuntimeException(failure[0]);
 }
}
