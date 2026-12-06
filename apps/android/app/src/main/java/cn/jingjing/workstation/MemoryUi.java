package cn.jingjing.workstation;
import android.app.*;import android.view.*;import android.widget.*;import org.json.*;

/** Shared native layout and exact rendered text inspection, never a replacement DB snapshot. */
final class MemoryUi {
 static final String HISTORY_IMPACT="此次更正/删除后，之前的聊天仍可查看，但不再自动提供给模型；其他有效记忆保留。";
 static LinearLayout column(Activity activity){LinearLayout view=new LinearLayout(activity);view.setOrientation(LinearLayout.VERTICAL);return view;}
 static LinearLayout shell(Activity activity,String heading,Runnable back){LinearLayout root=column(activity);root.setPadding(20,16,20,16);root.setBackgroundColor(0xff122438);root.setOnApplyWindowInsetsListener((view,insets)->{view.setPadding(20+insets.getSystemWindowInsetLeft(),16+insets.getSystemWindowInsetTop(),20+insets.getSystemWindowInsetRight(),16+insets.getSystemWindowInsetBottom());return insets;});root.addView(RichUi.button(activity,"返回",back));root.addView(RichUi.text(activity,heading,24));return root;}
 static LinearLayout scroll(Activity activity,LinearLayout root){ScrollView scroll=new ScrollView(activity);LinearLayout body=column(activity);scroll.addView(body);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));return body;}
 static TextView text(Activity activity,LinearLayout parent,String value){TextView text=RichUi.text(activity,value,15);text.setTextIsSelectable(true);parent.addView(text);return text;}
 static Button button(Activity activity,LinearLayout parent,String label,Runnable action){Button button=RichUi.button(activity,label,action);parent.addView(button);return button;}
 static EditText input(Activity activity,LinearLayout parent,String label,String value){text(activity,parent,label);EditText input=new EditText(activity);input.setTextColor(0xffe7eff9);input.setHintTextColor(0xffa5b8cf);input.setText(value);input.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE);input.setMinLines(2);input.setMaxLines(8);input.setContentDescription(label);parent.addView(input);return input;}
 static String rendered(View view){StringBuilder out=new StringBuilder();collect(view,out);return out.toString();}
 private static void collect(View view,StringBuilder text){if(view instanceof TextView)text.append(((TextView)view).getText()).append('\n');if(view instanceof ViewGroup){ViewGroup group=(ViewGroup)view;for(int i=0;i<group.getChildCount();i++)collect(group.getChildAt(i),text);}}
 static boolean click(View view,String label){if(view instanceof Button&&((Button)view).getText().toString().equals(label)){if(!view.isEnabled())throw new IllegalStateException("此操作尚未启用");view.performClick();return true;}if(view instanceof ViewGroup){ViewGroup group=(ViewGroup)view;for(int i=0;i<group.getChildCount();i++)if(click(group.getChildAt(i),label))return true;}return false;}
}
