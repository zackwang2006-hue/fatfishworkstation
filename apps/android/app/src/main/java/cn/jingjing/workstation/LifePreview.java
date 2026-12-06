package cn.jingjing.workstation;
import android.app.Activity;
import android.widget.LinearLayout;
import org.json.*;

final class LifePreview {
    static void render(Activity a,SyncEngine engine,LinearLayout parent,JSONObject value)throws Exception{if(!LifeContent.supported(value)){parent.addView(RichUi.text(a,"未知结构，只读保留：\n"+value.toString(2),14));return;}JSONObject c=value.getJSONObject("content");parent.addView(RichUi.text(a,c.getString("description"),16));if("life_node".equals(value.getString("type"))){parent.addView(RichUi.text(a,"父节点："+(c.isNull("parent_id")?"中心":c.getString("parent_id"))+"\n排序："+c.getInt("order")+"\n手动关注程度："+(c.isNull("attention")?"未设置":c.getInt("attention")),14));JSONArray items=c.getJSONArray("knowledge");for(int i=0;i<items.length();i++){JSONObject k=items.getJSONObject(i);parent.addView(RichUi.text(a,(k.getBoolean("completed")?"☑ ":"☐ ")+k.getString("title"),15));}}else{parent.addView(RichUi.text(a,(c.getString("kind").equals("record")?"经历记录":"目标")+" · "+(c.getBoolean("achieved")?"已达成 "+c.getString("date"):"待达成，日期未设置"),16));JSONArray photos=c.getJSONArray("photos");for(int i=0;i<photos.length();i++)RichUi.image(a,engine,parent,photos.getJSONObject(i));}}
}
