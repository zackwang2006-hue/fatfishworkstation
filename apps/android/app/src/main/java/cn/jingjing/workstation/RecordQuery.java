package cn.jingjing.workstation;

import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import org.json.*;
import java.util.*;

/** Bounded reads over the original snapshot plus exactly the existing receipt/draft rules.
 * Callers hold the store monitor for the lifetime of this short-lived projection.
 * Temporary tables are disposable, never a second authoritative copy of user data. */
final class RecordQuery implements AutoCloseable {
    final LocalStore store; final SQLiteDatabase db; final String cte,aggregateCte,pageBaseCte;
    RecordQuery(LocalStore store,boolean pending)throws Exception{this(store,pending,new String[0]);}
    RecordQuery(LocalStore store,boolean pending,String... types)throws Exception{
        this.store=store;db=store.getWritableDatabase();db.beginTransaction();try{
        db.execSQL("CREATE TEMP TABLE IF NOT EXISTS query_ids(id TEXT PRIMARY KEY)");
        db.execSQL("CREATE TEMP TABLE IF NOT EXISTS query_overlay(id TEXT PRIMARY KEY,record_json TEXT,state TEXT)");
        db.execSQL("DELETE FROM query_ids");db.execSQL("DELETE FROM query_overlay");
        Set<String> ids=new HashSet<>(),undoneImports=new HashSet<>();
        for(JSONObject entry:store.projectionOutbox()){
            JSONObject body=entry.getJSONObject("body"),receipt=entry.optJSONObject("receipt");
            if(body.has("entity_id"))ids.add(body.getString("entity_id"));
            if(receipt!=null){JSONArray rows=receipt.optJSONArray("records");if(rows!=null)for(int i=0;i<rows.length();i++)ids.add(rows.getJSONObject(i).getString("id"));JSONObject row=receipt.optJSONObject("record");if(row!=null)ids.add(row.getString("id"));
                if(!entry.optString("state").equals("acked")&&!entry.optString("state").equals("cancelled")&&store.sameScope(entry)&&store.epoch().equals(body.optString("epoch"))&&receipt.optBoolean("undone")&&receipt.optJSONObject("bill_batch")!=null)undoneImports.add(receipt.getJSONObject("bill_batch").getString("import_id"));}
        }
        List<JSONObject> selectedDrafts=store.drafts(types);for(JSONObject draft:selectedDrafts)ids.add(draft.getString("entity_id"));
        for(String id:ids)db.execSQL("INSERT OR IGNORE INTO query_ids VALUES(?)",new Object[]{id});
        db.execSQL("INSERT OR IGNORE INTO query_ids SELECT b.record_id FROM bill_result_records b WHERE NOT EXISTS(SELECT 1 FROM records r WHERE r.id=b.record_id AND r.version>=json_extract(b.record_json,'$.version'))");
        for(String id:undoneImports)db.execSQL("INSERT OR IGNORE INTO query_ids SELECT r.id FROM records r,json_each(r.record_json,'$.content.sources') s WHERE json_extract(s.value,'$.import_id')=?",new Object[]{id});
        LinkedHashMap<String,JSONObject> overlay=store.materialized(pending,null,true);
        if(pending)store.overlayDrafts(overlay,selectedDrafts);
        if(types.length>0)overlay.values().removeIf(r->!Arrays.asList(types).contains(r.optString("type",r.optJSONObject("event")!=null?"event":"basic")));
        for(JSONObject row:overlay.values())db.execSQL("INSERT INTO query_overlay VALUES(?,?,?)",new Object[]{row.getString("id"),row.toString(),row.optString("state","synced")});
        cte="WITH effective AS ("+(overlay.isEmpty()?"SELECT id,record_json,'synced' AS state FROM records":"SELECT id,record_json,'synced' AS state FROM records WHERE id NOT IN (SELECT id FROM query_overlay) UNION ALL SELECT id,record_json,state FROM query_overlay")+"), q AS (SELECT id,record_json,state,COALESCE(json_extract(record_json,'$.deleted'),0) AS deleted,COALESCE(json_extract(record_json,'$.type'),CASE WHEN json_type(record_json,'$.event')='object' THEN 'event' ELSE 'basic' END) AS type,json_extract(record_json,'$.content.date') AS date,json_extract(record_json,'$.content.currency') AS currency,json_extract(record_json,'$.content.kind') AS kind,json_extract(record_json,'$.content.amount_minor') AS amount,json_extract(record_json,'$.content.category') AS category FROM effective) ";
        String columns="id,STATE AS state,COALESCE(json_extract(record_json,'$.deleted'),0) AS deleted,COALESCE(json_extract(record_json,'$.type'),CASE WHEN json_type(record_json,'$.event')='object' THEN 'event' ELSE 'basic' END) AS type,json_extract(record_json,'$.content.date') AS date,json_extract(record_json,'$.content.currency') AS currency,json_extract(record_json,'$.content.kind') AS kind,json_extract(record_json,'$.content.amount_minor') AS amount,json_extract(record_json,'$.content.category') AS category";
        pageBaseCte="WITH base AS (SELECT "+columns.replace("STATE","'synced'")+" FROM records WHERE id NOT IN (SELECT id FROM query_overlay)), pending AS (SELECT "+columns.replace("STATE","state")+" FROM query_overlay) ";
        // Keep the scalar UNION even for an empty overlay: flattening this CTE prevents expression-index covering reads.
        aggregateCte="WITH q AS (SELECT "+columns.replace("STATE","'synced'")+" FROM records WHERE id NOT IN (SELECT id FROM query_overlay) UNION ALL SELECT "+columns.replace("STATE","state")+" FROM query_overlay) ";
        }catch(Exception e){db.endTransaction();throw e;}
    }
    public void close(){db.endTransaction();}
    List<JSONObject> rows(String where,String[] args,String order,int limit,int offset)throws Exception{
        List<JSONObject> rows=new ArrayList<>();
        if(limit>0&&limit<=200&&!where.contains("record_json")&&!order.contains("record_json")){
            String candidates=pageBaseCte.substring(0,pageBaseCte.length()-1)+", base_page AS (SELECT * FROM base WHERE "+where+" ORDER BY "+order+" LIMIT "+Math.addExact(offset,limit)+"), pending_page AS (SELECT * FROM pending WHERE "+where+" ORDER BY "+order+" LIMIT "+Math.addExact(offset,limit)+"), candidates AS (SELECT * FROM base_page UNION ALL SELECT * FROM pending_page) ";String[] pageArgs=null;if(args!=null){pageArgs=new String[args.length*2];System.arraycopy(args,0,pageArgs,0,args.length);System.arraycopy(args,0,pageArgs,args.length,args.length);}
            List<String> ids=new ArrayList<>();try(Cursor c=db.rawQuery(candidates+"SELECT id FROM candidates ORDER BY "+order+" LIMIT "+limit+" OFFSET "+offset,pageArgs)){while(c.moveToNext())ids.add(c.getString(0));}if(ids.isEmpty())return rows;
            Map<String,JSONObject> found=new HashMap<>();try(Cursor c=db.rawQuery(cte+"SELECT record_json,state FROM q WHERE id IN ("+String.join(",",Collections.nCopies(ids.size(),"?"))+")",ids.toArray(new String[0]))){while(c.moveToNext()){JSONObject r=new JSONObject(c.getString(0)).put("state",c.getString(1));found.put(r.getString("id"),r);}}for(String id:ids)rows.add(found.get(id));return rows;
        }
        try(Cursor c=db.rawQuery(cte+"SELECT record_json,state FROM q WHERE "+where+" ORDER BY "+order+" LIMIT "+limit+" OFFSET "+offset,args)){
            while(c.moveToNext())rows.add(new JSONObject(c.getString(0)).put("state",c.getString(1)));
        }return rows;
    }
    int count(String where,String[] args){try(Cursor c=db.rawQuery(aggregateCte+"SELECT COUNT(*) FROM q WHERE "+where,args)){c.moveToFirst();return c.getInt(0);}}
    static List<JSONObject> types(LocalStore store,String... types)throws Exception{synchronized(store){String marks=String.join(",",Collections.nCopies(types.length,"?"));try(RecordQuery q=new RecordQuery(store,true,types)){return q.rows("type IN ("+marks+")",types,"json_extract(record_json,'$.updated_at') DESC,id",-1,0);}}}
    static List<JSONObject> activeTypes(LocalStore store,String... types)throws Exception{List<JSONObject> rows=types(store,types);rows.removeIf(r->r.optBoolean("deleted"));return rows;}
    static List<JSONObject> committedTypes(LocalStore store,String type)throws Exception{synchronized(store){try(RecordQuery q=new RecordQuery(store,false)){return q.rows("type=? AND deleted=0 AND state!='awaiting_refresh'",new String[]{type},"id",-1,0);}}}
    static JSONObject refundSummary(LocalStore store,String id)throws Exception{synchronized(store){try(RecordQuery q=new RecordQuery(store,false,"bill_entry")){
        List<JSONObject> originals=q.rows("id=? AND type='bill_entry' AND deleted=0 AND state!='awaiting_refresh'",new String[]{id},"id",1,0);
        if(originals.isEmpty())return null;JSONObject content=originals.get(0).getJSONObject("content");long refunds;
        try(Cursor c=q.db.rawQuery(q.cte+"SELECT COALESCE(SUM(amount),0) FROM q WHERE type='bill_entry' AND deleted=0 AND state!='awaiting_refresh' AND kind='refund' AND currency=? AND json_extract(record_json,'$.content.related_entry_id')=?",new String[]{content.getString("currency"),id})){c.moveToFirst();refunds=c.getLong(0);}
        return DraftState.object("currency",content.getString("currency"),"refund_minor",refunds,"remaining_minor",Math.subtractExact(content.getLong("amount_minor"),refunds));
    }}}
    JSONObject report(String month,String currency)throws Exception{
        JSONObject totals=BillingContent.report(Collections.emptyList(),month,currency),categories=new JSONObject();int count=0;
        try(Cursor c=db.rawQuery(aggregateCte+"SELECT kind,COALESCE(NULLIF(category,''),'未分类'),SUM(amount),COUNT(*) FROM q WHERE type='bill_entry' AND deleted=0 AND state!='awaiting_refresh' AND date>=? AND date<? AND currency=? GROUP BY kind,COALESCE(NULLIF(category,''),'未分类')",new String[]{month+"-01",java.time.YearMonth.parse(month).plusMonths(1)+"-01",currency})){
            while(c.moveToNext()){String kind=c.getString(0),category=c.getString(1);long amount=c.getLong(2);count=Math.addExact(count,c.getInt(3));String key=kind+"_minor";totals.put(key,Math.addExact(totals.getLong(key),amount));if(Arrays.asList("expense","fee","refund").contains(kind))categories.put(category,Math.addExact(categories.optLong(category),kind.equals("refund")?-amount:amount));}
        }
        return totals.put("categories",categories).put("entry_count",count).put("net_expense_minor",Math.subtractExact(Math.addExact(totals.getLong("expense_minor"),totals.getLong("fee_minor")),totals.getLong("refund_minor")));
    }
    static JSONObject ledger(LocalStore store,String month,String currency,String kind,int page)throws Exception{synchronized(store){
        StartupTrace.mark("ledger_projection_start");JSONObject report;try(RecordQuery q=new RecordQuery(store,false,"bill_entry")){StartupTrace.mark("ledger_report_start");report=q.report(month,currency);StartupTrace.mark("ledger_report_end");}try(RecordQuery q=new RecordQuery(store,true,"bill_entry","bill_account")){
        StartupTrace.mark("ledger_accounts_start");List<JSONObject> accounts=q.rows("type='bill_account' AND deleted=0",null,"id",-1,0);
        StartupTrace.mark("ledger_accounts_end");String where="type='bill_entry' AND deleted=0 AND date>=? AND date<? AND currency=?"+(kind.isEmpty()?"":" AND kind=?");
        List<String> args=new ArrayList<>(Arrays.asList(month+"-01",java.time.YearMonth.parse(month).plusMonths(1)+"-01",currency));if(!kind.isEmpty())args.add(kind);String[] params=args.toArray(new String[0]);StartupTrace.mark("ledger_count_start");int count=q.count(where,params),actual=Math.max(0,Math.min(page,Math.max(0,(count-1)/100)));
        StartupTrace.mark("ledger_count_end");List<JSONObject> entries=q.rows(where,params,"date DESC,id",100,actual*100);StartupTrace.mark("ledger_rows_end");return DraftState.object("report",report,"accounts",new JSONArray(accounts),"entries",new JSONArray(entries),"count",count,"page",actual);
    }}}
}
