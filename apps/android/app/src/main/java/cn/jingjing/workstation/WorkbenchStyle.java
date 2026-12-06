package cn.jingjing.workstation;
import android.content.Context;
import android.graphics.drawable.GradientDrawable;
import android.widget.Button;
final class WorkbenchStyle {
    static boolean dusk(Context c){return c.getSharedPreferences("appearance",0).getBoolean("dusk",false);}
    static int background(Context c){return dusk(c)?0xff291e39:0xff101e30;}
    static void theme(Context c,boolean dusk){if(!c.getSharedPreferences("appearance",0).edit().putBoolean("dusk",dusk).commit())throw new IllegalStateException("外观保存失败");}
    static Button createButton(Context c){Button b=new Button(c,null,0);b.setGravity(android.view.Gravity.CENTER);button(b);return b;}
    static void button(Button b){float d=b.getResources().getDisplayMetrics().density;GradientDrawable shape=new GradientDrawable();shape.setColor(0x443f7290);shape.setCornerRadius(14*d);shape.setStroke((int)d,0x665f9fc1);b.setBackground(shape);b.setTextColor(0xffe6f1f7);b.setAllCaps(false);b.setTextSize(15);b.setMinHeight((int)(48*d));b.setPadding((int)(12*d),(int)(8*d),(int)(12*d),(int)(8*d));}
}
