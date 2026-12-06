package cn.jingjing.workstation;

import android.content.Context;
import android.graphics.*;
import android.view.View;
import org.json.JSONObject;
import java.util.*;

/** Manual attention values only. Missing values are gaps, never inferred ability. */
final class LifeRadar extends View {
    private final List<JSONObject> axes;private final Paint p=new Paint(3);
    LifeRadar(Context context,List<JSONObject> nodes){super(context);axes=new ArrayList<>(nodes);setContentDescription("手动关注程度雷达图，空值显示未设置");}
    @Override protected void onDraw(Canvas c){super.onDraw(c);float d=getResources().getDisplayMetrics().density,cx=getWidth()/2f,cy=getHeight()/2f,r=Math.min(getWidth(),getHeight())*.31f;int n=axes.size();p.setTextSize(12*d);if(n<3){p.setColor(0xffb5cddd);c.drawText("至少添加三个方向后展示雷达",12*d,cy,p);return;}int count=Math.min(12,n);for(int ring=1;ring<=4;ring++){Path path=new Path();for(int i=0;i<count;i++){double a=-Math.PI/2+Math.PI*2*i/count;float x=cx+(float)Math.cos(a)*r*ring/4,y=cy+(float)Math.sin(a)*r*ring/4;if(i==0)path.moveTo(x,y);else path.lineTo(x,y);}path.close();p.setStyle(Paint.Style.STROKE);p.setColor(0xff456174);c.drawPath(path,p);}p.setStyle(Paint.Style.FILL);for(int i=0;i<count;i++){JSONObject row=axes.get(i),value=row.optJSONObject("content");double a=-Math.PI/2+Math.PI*2*i/count;float x=cx+(float)Math.cos(a)*r,y=cy+(float)Math.sin(a)*r;p.setColor(0xff456174);c.drawLine(cx,cy,x,y,p);boolean missing=value.isNull("attention");String name=row.optString("title");if(name.length()>6)name=name.substring(0,6)+"…";String text=name+(missing?" · 未设":" · "+value.optInt("attention"));float tx=cx+(float)Math.cos(a)*(r+18*d)-p.measureText(text)/2,ty=cy+(float)Math.sin(a)*(r+18*d);p.setColor(0xffdce8f3);c.drawText(text,tx,ty,p);if(!missing){float f=value.optInt("attention")/100f;p.setColor(0xff8be2dc);c.drawLine(cx,cy,cx+(x-cx)*f,cy+(y-cy)*f,p);c.drawCircle(cx+(x-cx)*f,cy+(y-cy)*f,4*d,p);}}}
}
