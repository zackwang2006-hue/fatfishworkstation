package cn.jingjing.workstation;

import android.content.ContentValues;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import org.json.*;
import java.util.*;

/** Server-derived previews stay bound to their origin and history, including offline reads. */
final class BillingCache {
    private final LocalStore store;
    BillingCache(LocalStore store){this.store=store;}
    void put(String scope,String epoch,String key,JSONObject value)throws Exception{
        if(scope.isEmpty()||epoch.isEmpty()||key.isEmpty())throw new IllegalStateException("请先连接后台后保存账单预览。");
        synchronized(store){ContentValues row=new ContentValues();row.put("scope",scope);row.put("epoch",epoch);row.put("cache_key",key);row.put("value",value.toString());row.put("updated_at",System.currentTimeMillis());if(store.getWritableDatabase().insertWithOnConflict("billing_cache",null,row,SQLiteDatabase.CONFLICT_REPLACE)<0)throw new android.database.sqlite.SQLiteException("billing preview was not saved");}
    }
    JSONObject get(String scope,String epoch,String key)throws Exception{synchronized(store){try(Cursor row=store.getReadableDatabase().rawQuery("SELECT value FROM billing_cache WHERE scope=? AND epoch=? AND cache_key=?",new String[]{scope,epoch,key})){return row.moveToFirst()?new JSONObject(row.getString(0)):null;}}}
    List<JSONObject> list(String scope,String epoch,String prefix)throws Exception{synchronized(store){List<JSONObject> rows=new ArrayList<>();try(Cursor cursor=store.getReadableDatabase().rawQuery("SELECT cache_key,value,updated_at FROM billing_cache WHERE scope=? AND epoch=? ORDER BY updated_at DESC",new String[]{scope,epoch})){while(cursor.moveToNext())if(cursor.getString(0).startsWith(prefix))rows.add(DraftState.object("key",cursor.getString(0),"value",new JSONObject(cursor.getString(1)),"saved_at",cursor.getLong(2)));}return rows;}}
}
