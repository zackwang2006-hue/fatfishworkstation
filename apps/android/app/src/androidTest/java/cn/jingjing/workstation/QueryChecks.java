package cn.jingjing.workstation;
import android.app.*;import android.os.*;import org.json.*;import java.util.*;
final class QueryChecks {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static void equivalent(LocalStore s)throws Exception{synchronized(s){
  JSONObject expected=BillingContent.report(s.committedRecords(),"2026-12","CNY"),actual=RecordQuery.ledger(s,"2026-12","CNY","",0);
  check(DraftState.equal(expected,actual.getJSONObject("report")),"report differs "+expected+" / "+actual);
  Map<String,JSONObject> expectedRows=new TreeMap<>();for(JSONObject r:s.records(true))if(Arrays.asList("bill_entry","bill_account").contains(r.optString("type")))expectedRows.put(r.getString("id"),r);
  try(RecordQuery q=new RecordQuery(s,true)){List<JSONObject> rows=q.rows("type IN ('bill_entry','bill_account')",null,"id",-1,0);check(rows.size()==expectedRows.size(),"projection size");for(JSONObject r:rows)check(DraftState.equal(r,expectedRows.get(r.getString("id"))),"row differs "+r);}
 }}
 static void execute(Instrumentation t){Bundle out=new Bundle();int passed=0;LocalStore s=null;try{
  s=new LocalStore(t.getTargetContext(),"query-check-"+UUID.randomUUID()+".db");s.bindServer("http://127.0.0.1:4180");String epoch="query-epoch";JSONObject a=BillingChecks.record("a",BillingContent.account("账户"));JSONObject e=BillingContent.entry("消费","a","CNY");e.getJSONObject("content").put("date","2026-12-03").put("amount_minor",1234).put("sources",new JSONArray().put(DraftState.object("import_id","imp","row_id","r")));
  s.applyPage(LifeChecks.page(epoch,2,a,BillingChecks.record("e",e)));check(s.epochSnapshot().equals(epoch),"published epoch after commit");equivalent(s);passed++;
  DraftRepository repo=new DraftRepository(s,()->"http://127.0.0.1:4180");JSONObject p=DraftState.copy(e).put("title","未同步修改");p.getJSONObject("content").put("amount_minor",2000);repo.save("e",p,false);equivalent(s);passed++;
  repo.save("new",e,false);equivalent(s);passed++;
  repo.save("new",e,true);equivalent(s);passed++;
  repo.prepareAll(epoch,"http://127.0.0.1:4180");equivalent(s);passed++;
  JSONObject cmd=repo.get("e").getJSONObject("inflight").getJSONObject("command");JSONObject committed=BillingChecks.record("e",p).put("version",2);s.receipt(cmd.getString("command_id"),DraftState.object("command_id",cmd.getString("command_id"),"status","completed","record",committed));equivalent(s);passed++;
  s.applyPage(LifeChecks.page(epoch,3,committed));repo.reconcileAll(epoch,"http://127.0.0.1:4180");equivalent(s);passed++;
  JSONObject newer=DraftState.copy(committed).put("version",3).put("title","另一端版本");s.applyPage(LifeChecks.page(epoch,4,newer));repo.reconcileAll(epoch,"http://127.0.0.1:4180");equivalent(s);passed++;
  String batch=s.enqueueAction("/v1/bills/imports/imp/confirm",new JSONObject());s.pendingUndoneReceipt(batch,DraftState.object("command_id",batch,"status","completed","undone",true,"bill_batch",DraftState.object("import_id","imp")));equivalent(s);passed++;
  JSONObject refund=DraftState.copy(e).put("title","退款");refund.getJSONObject("content").put("kind","refund").put("related_entry_id","e").put("amount_minor",200).put("sources",new JSONArray());s.applyPage(LifeChecks.page(epoch,5,BillingChecks.record("refund",refund)));equivalent(s);passed++;
  check(RecordQuery.refundSummary(s,"e")==null,"undone original cannot supply refund total");passed++;
  JSONObject current=DraftState.copy(newer).put("version",4);current.getJSONObject("content").put("sources",new JSONArray());s.applyPage(LifeChecks.page(epoch,6,current));check(RecordQuery.refundSummary(s,"e").getLong("refund_minor")==200,"committed refund sum");passed++;
  JSONObject localRefund=DraftState.copy(refund);localRefund.getJSONObject("content").put("amount_minor",900);repo.save("refund",localRefund,false);check(RecordQuery.refundSummary(s,"e").getLong("refund_minor")==200,"pending refund excluded");passed++;
  android.database.sqlite.SQLiteDatabase db=s.getWritableDatabase();db.beginTransaction();try{for(int i=0;i<5000;i++){String id="history-"+i;JSONObject body=DraftState.object("epoch",epoch,"entity_id","e"),receipt=DraftState.object("command_id",id,"status","completed","record",newer);db.execSQL("INSERT INTO outbox(command_id,entity_id,kind,path,body,state,receipt,created_at,server_scope) VALUES(?,?,'write','/v1/commands',?,'acked',?,?,?)",new Object[]{id,"e",body.toString(),receipt.toString(),i,"http://127.0.0.1:4180"});db.execSQL("INSERT INTO bill_result_records VALUES(?,?,?)",new Object[]{id,"e",newer.toString()});}db.setTransactionSuccessful();}finally{db.endTransaction();}
  long start=SystemClock.elapsedRealtime();equivalent(s);check(s.projectionOutbox().size()<20,"obsolete history must remain stored but not materialized");check(s.outbox(true).size()>=5000,"history preserved");passed++;out.putLong("history_equivalence_ms",SystemClock.elapsedRealtime()-start);
  s.resetCache();s.bindServer("http://127.0.0.1:4181");s.applyPage(LifeChecks.page("new-epoch",0));equivalent(s);passed++;
  s.close();s=null;out.putString("stream","PASS "+passed+" query equivalence checks");t.finish(-1,out);
 }catch(Throwable e){out.putString("stream","FAIL after "+passed+" "+android.util.Log.getStackTraceString(e));t.finish(0,out);}finally{if(s!=null)s.close();}}
}
