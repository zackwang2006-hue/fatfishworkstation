package cn.jingjing.workstation;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.UUID;

final class DraftNetworkChecks {
    interface Reporter{void passed(String name)throws Exception;}
    private static void check(boolean condition,String why){if(!condition)throw new AssertionError(why);}
    static int run(Context context,Api api,Reporter reporter)throws Exception{
        String prefix="draft-http-"+UUID.randomUUID(),name=prefix+".db";LocalStore store=new LocalStore(context,name);DraftRepository repo=new DraftRepository(store,()->api.base);int passed=0;
        try{
            SyncEngine.pullPages(api,store);String epoch=store.epoch();
            for(int i=0;i<60;i++)api.call("/v1/records",DraftState.object("command_id",UUID.randomUUID().toString(),"entity_id",prefix+"-existing-"+i,"epoch",epoch,"base_version",0,"action","create","payload",PlainNote.payload("seed","old "+i)));
            SyncEngine.pullPages(api,store);
            for(int i=0;i<100;i++){if(i<40)repo.save(prefix+"-new-"+i,PlainNote.payload("create","body "+i),false);else if(i<80)repo.save(prefix+"-existing-"+(i-40),PlainNote.payload("update","body "+i),false);else repo.save(prefix+"-existing-"+(i-40),PlainNote.payload("seed","old "+(i-40)),true);}
            repo.prepareAll(epoch,api.base);java.util.List<JSONObject> entries=store.outbox(false);java.util.Collections.reverse(entries);check(entries.size()==100,"missing independent commands");SyncEngine.pushEntries(api,store,entries);check(store.outbox(false).isEmpty(),"some draft commands not acknowledged");SyncEngine.pullPages(api,store);repo.reconcileAll(epoch,api.base);
            for(JSONObject draft:store.drafts())check(!DraftState.dirty(draft)&&draft.isNull("inflight"),"server acknowledgement not reflected");LocalStore reopened=new LocalStore(context,name);try{check(reopened.drafts().size()==100,"draft count after HTTP/reopen");int live=0;for(JSONObject value:reopened.records())if(value.optString("id").startsWith(prefix))live++;check(live==80,"wrong live result after 40 creates 40 updates 20 deletes");}finally{reopened.close();}
            reporter.passed("HTTP 100 independent draft CRUD converge and survive reopen");passed++;
            AttachmentCache files=new AttachmentCache(context,new java.io.File(context.getCacheDir(),"draft-scope-"+UUID.randomUUID()));byte[] bytes=("synthetic attachment "+UUID.randomUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8);JSONObject original=files.stageTest(new java.io.ByteArrayInputStream(bytes),epoch,"http://127.0.0.1:4199");String id=original.getString("id");files.refresh(api,epoch);check(files.item(id).getString("upload_state").equals("failed"),"wrong scope was not paused");JSONArray remote=api.call("/v1/attachments",null).getJSONArray("attachments");for(int i=0;i<remote.length();i++)check(!id.equals(remote.getJSONObject(i).getString("id")),"attachment leaked to cloned epoch origin");check(files.cached(files.item(id)),"local file lost");files.stageTest(new java.io.ByteArrayInputStream(bytes),epoch,api.base);files.refresh(api,epoch);check(files.item(id).getString("upload_state").equals("complete"),"explicit restage did not upload");
            reporter.passed("HTTP attachment scope blocks clone upload until explicit restage");passed++;
        }finally{store.close();}return passed;
    }
}
