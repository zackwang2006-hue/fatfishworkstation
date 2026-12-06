package cn.jingjing.workstation;

import android.content.Context;
import android.graphics.*;
import android.view.*;
import org.json.JSONObject;
import java.util.*;
import java.util.function.Consumer;

/** Real 3-D sphere coordinates, yaw/pitch rotation and perspective projection. */
final class LifeScene extends View {
    private final Paint paint=new Paint(3);private final List<JSONObject> nodes=new ArrayList<>();private final List<float[]> hits=new ArrayList<>();
    private final Map<String,RectF> drawnLabels=new LinkedHashMap<>();private Consumer<String> select;private String focus="";private double yaw=.25,pitch=-.15;private float zoom=1,downX,downY,lastX,lastY;private boolean moved,animating;
    private final ScaleGestureDetector scale;private long lastFrame;private boolean sampling;final ArrayList<Double> frameMs=new ArrayList<>();final ArrayList<Double> renderMs=new ArrayList<>();
    LifeScene(Context c){super(c);setContentDescription("人生地图三维球面，可拖动旋转、双指缩放、点选节点");scale=new ScaleGestureDetector(c,new ScaleGestureDetector.SimpleOnScaleGestureListener(){@Override public boolean onScale(ScaleGestureDetector d){zoom=Math.max(.55f,Math.min(1.6f,zoom*d.getScaleFactor()));moved=true;invalidate();return true;}});}
    void data(String selected,List<JSONObject> values,Consumer<String> callback){focus=selected;nodes.clear();nodes.addAll(values);select=callback;invalidate();}
    void animate(boolean value){animating=value;lastFrame=0;invalidate();}
    boolean animating(){return animating;}
    void sample(boolean value){sampling=value;if(value){frameMs.clear();renderMs.clear();}lastFrame=0;animate(value);}
    void rotate(double x,double y){yaw+=x;pitch=Math.max(-1.35,Math.min(1.35,pitch+y));invalidate();}
    void scaleBy(float amount){zoom=Math.max(.55f,Math.min(1.6f,zoom*amount));invalidate();}
    JSONObject geometry()throws Exception{org.json.JSONArray points=new org.json.JSONArray();for(int i=0;i<hits.size();i++){float[] p=hits.get(i);points.put(DraftState.object("id",nodes.get(i).optString("id"),"x",p[0],"y",p[1],"depth",p[2],"radius",p[3]));}org.json.JSONArray labels=new org.json.JSONArray();for(Map.Entry<String,RectF> entry:drawnLabels.entrySet()){RectF b=entry.getValue();labels.put(DraftState.object("id",entry.getKey(),"left",b.left,"top",b.top,"right",b.right,"bottom",b.bottom));}return DraftState.object("focus",focus,"yaw",yaw,"pitch",pitch,"zoom",zoom,"points",points,"labels",labels,"mounted",isAttachedToWindow());}
    @Override protected void onDraw(Canvas canvas){long begin=System.nanoTime();super.onDraw(canvas);if(sampling&&lastFrame!=0)frameMs.add((begin-lastFrame)/1e6);lastFrame=begin;if(animating)yaw+=.008;float density=getResources().getDisplayMetrics().density,cx=getWidth()/2f,cy=getHeight()/2f,r=Math.min(getWidth(),getHeight())*.32f*zoom;canvas.drawColor(0xff102638);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(density);paint.setColor(0x446ba3bd);canvas.drawOval(cx-r,cy-r*.55f,cx+r,cy+r*.55f,paint);canvas.drawCircle(cx,cy,r,paint);paint.setStyle(Paint.Style.FILL);hits.clear();int n=nodes.size();
        ArrayList<Integer> order=new ArrayList<>();for(int i=0;i<n;i++){double y=1-2*(i+.5)/Math.max(1,n),rad=Math.sqrt(1-y*y),phi=i*2.399963229728653;double x=rad*Math.cos(phi),z=rad*Math.sin(phi),x1=x*Math.cos(yaw)+z*Math.sin(yaw),z1=-x*Math.sin(yaw)+z*Math.cos(yaw),y1=y*Math.cos(pitch)-z1*Math.sin(pitch),z2=y*Math.sin(pitch)+z1*Math.cos(pitch);float perspective=(float)(3/(3-z2));hits.add(new float[]{cx+(float)x1*r*perspective,cy+(float)y1*r*perspective,(float)z2,Math.max(6*density,9*density*perspective)});order.add(i);}order.sort(Comparator.comparingDouble(i->hits.get(i)[2]));ArrayList<RectF> obstacles=new ArrayList<>();drawnLabels.clear();RectF center=new RectF(cx-21*density,cy-21*density,cx+21*density,cy+21*density);drawnLabels.put("__focus",center);obstacles.add(center);
        for(int i:order){float[] p=hits.get(i);paint.setColor(0x305eabbf);paint.setStrokeWidth(density);canvas.drawLine(cx,cy,p[0],p[1],paint);paint.setColor(p[2]<0?0xff41708e:0xff86d9e4);canvas.drawCircle(p[0],p[1],p[3],paint);float space=p[3]+3*density;obstacles.add(new RectF(p[0]-space,p[1]-space,p[0]+space,p[1]+space));}
        // Draw labels last. Reserve every projected point and the focus before placing text.
        // Foreground nodes get first choice; omitted labels remain available in the list.
        paint.setTextSize(12*density);Paint.FontMetrics metrics=paint.getFontMetrics();Collections.reverse(order);
        for(int i:order){float[] p=hits.get(i);String text=nodes.get(i).optString("title");if(text.length()>11)text=text.substring(0,10)+"…";float pad=2*density,w=paint.measureText(text)+2*pad,h=metrics.descent-metrics.ascent+2*pad,gap=p[3]+5*density;RectF[] choices={new RectF(p[0]-w/2,p[1]+gap,p[0]+w/2,p[1]+gap+h),new RectF(p[0]-w/2,p[1]-gap-h,p[0]+w/2,p[1]-gap),new RectF(p[0]+gap,p[1]-h/2,p[0]+gap+w,p[1]+h/2),new RectF(p[0]-gap-w,p[1]-h/2,p[0]-gap,p[1]+h/2)};
            for(RectF bounds:choices){if(bounds.left<0||bounds.top<0||bounds.right>getWidth()||bounds.bottom>getHeight())continue;boolean blocked=false;for(RectF obstacle:obstacles)if(RectF.intersects(bounds,obstacle)){blocked=true;break;}if(blocked)continue;obstacles.add(bounds);drawnLabels.put(nodes.get(i).optString("id"),bounds);paint.setColor(0xffdfeff8);canvas.drawText(text,bounds.left+pad,bounds.top+pad-metrics.ascent,paint);break;}}
        paint.setColor(0xffb2e9ed);canvas.drawCircle(cx,cy,18*density,paint);paint.setColor(0xff102638);paint.setTextSize(12*density);canvas.drawText("焦点",cx-12*density,cy+4*density,paint);if(sampling)renderMs.add((System.nanoTime()-begin)/1e6);if(animating)postInvalidateOnAnimation();
    }
    @Override public boolean onTouchEvent(MotionEvent event){scale.onTouchEvent(event);float x=event.getX(),y=event.getY();switch(event.getActionMasked()){case MotionEvent.ACTION_DOWN:downX=lastX=x;downY=lastY=y;moved=false;getParent().requestDisallowInterceptTouchEvent(true);return true;case MotionEvent.ACTION_MOVE:if(Math.hypot(x-downX,y-downY)>8)moved=true;if(!scale.isInProgress()){rotate((x-lastX)/180.,(y-lastY)/180.);}lastX=x;lastY=y;return true;case MotionEvent.ACTION_UP:if(!moved&&!scale.isInProgress()){float best=28*getResources().getDisplayMetrics().density;int found=-1;for(int i=0;i<hits.size();i++){float[] p=hits.get(i);float distance=(float)Math.hypot(x-p[0],y-p[1]);if(distance<best){best=distance;found=i;}}if(found>=0&&select!=null)select.accept(nodes.get(found).optString("id"));performClick();}getParent().requestDisallowInterceptTouchEvent(false);return true;case MotionEvent.ACTION_CANCEL:getParent().requestDisallowInterceptTouchEvent(false);return true;default:return true;}}
    @Override public boolean performClick(){super.performClick();return true;}
}
