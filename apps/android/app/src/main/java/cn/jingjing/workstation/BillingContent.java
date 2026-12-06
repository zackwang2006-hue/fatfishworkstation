package cn.jingjing.workstation;

import org.json.*;
import java.math.*;
import java.time.*;
import java.util.*;

/** Exact money and protocol-4 bill validation. No rounding or currency conversion. */
final class BillingContent {
    static final String[] CURRENCIES={"CNY","USD","EUR","HKD","JPY"};
    static final String[] INSTITUTIONS={"wechat","alipay","boc","cmb","jxrcb","cash","other"};
    static final String[] KINDS={"expense","income","refund","transfer","fee"};
    static void bad()throws Exception{throw new Api.Failure("INVALID_PAYLOAD",0);}
    static void exact(JSONObject v,String... names)throws Exception{Set<String> keys=new HashSet<>(Arrays.asList(names));if(v.length()!=keys.size())bad();for(Iterator<String> i=v.keys();i.hasNext();)if(!keys.remove(i.next()))bad();}
    static String str(JSONObject c,String key,int max)throws Exception{Object value=c.get(key);if(!(value instanceof String)||((String)value).length()>max)bad();return (String)value;}
    static void member(String s,String... values)throws Exception{if(!Arrays.asList(values).contains(s))bad();}
    static void id(Object s,boolean nullable)throws Exception{if(nullable&&s==JSONObject.NULL)return;if(!(s instanceof String)||!((String)s).matches("[A-Za-z0-9_-]{1,100}"))bad();}
    static void validate(String type,JSONObject c)throws Exception{
        if(type.equals("bill_account")){exact(c,"institution","kind","currency","owned","description");member(str(c,"institution",20),INSTITUTIONS);member(str(c,"kind",20),"bank","wallet","cash","other");member(str(c,"currency",3),CURRENCIES);if(!(c.get("owned") instanceof Boolean))bad();str(c,"description",20000);return;}
        if(!type.equals("bill_entry"))bad();exact(c,"kind","date","amount_minor","currency","account_id","counter_account_id","related_entry_id","category","description","sources");
        String kind=str(c,"kind",20);member(kind,KINDS);String date=str(c,"date",10);if(!date.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}")||LocalDate.parse(date).getYear()<1)bad();Object amount=c.get("amount_minor");if(!(amount instanceof Number))bad();BigDecimal n=new BigDecimal(amount.toString());if(n.scale()>0&&n.stripTrailingZeros().scale()>0||n.compareTo(BigDecimal.ONE)<0||n.compareTo(new BigDecimal("9000000000000"))>0)bad();member(str(c,"currency",3),CURRENCIES);id(c.get("account_id"),false);id(c.get("counter_account_id"),true);id(c.get("related_entry_id"),true);
        if(kind.equals("transfer")){if(c.isNull("counter_account_id")||c.getString("account_id").equals(c.getString("counter_account_id"))||!c.isNull("related_entry_id"))bad();}else if(kind.equals("refund")){if(c.isNull("related_entry_id")||!c.isNull("counter_account_id"))bad();}else if(!c.isNull("counter_account_id")||!c.isNull("related_entry_id"))bad();
        str(c,"category",100);str(c,"description",20000);JSONArray sources=c.getJSONArray("sources");if(sources.length()>100)bad();Set<String> seen=new HashSet<>();for(int i=0;i<sources.length();i++){JSONObject source=sources.getJSONObject(i);exact(source,"import_id","row_id");id(source.get("import_id"),false);id(source.get("row_id"),false);if(!seen.add(source.getString("import_id")+"/"+source.getString("row_id")))bad();}
    }
    static JSONObject account(String title)throws Exception{return DraftState.object("title",title,"type","bill_account","content_version",1,"content",DraftState.object("institution","cash","kind","cash","currency","CNY","owned",true,"description",""));}
    static JSONObject entry(String title,String account,String currency)throws Exception{return DraftState.object("title",title,"type","bill_entry","content_version",1,"content",DraftState.object("kind","expense","date",LocalDate.now(ZoneOffset.ofHours(8)).toString(),"amount_minor",1,"currency",currency,"account_id",account,"counter_account_id",null,"related_entry_id",null,"category","未分类","description","","sources",new JSONArray()));}
    static long parseMoney(String value,String currency){int scale=currency.equals("JPY")?0:2;if(!value.matches("[0-9]+(?:\\.[0-9]+)?"))throw new IllegalArgumentException("金额请填写正数，不能使用指数或千分位");BigDecimal n=new BigDecimal(value).movePointRight(scale);long result=n.longValueExact();if(result<1||result>9000000000000L)throw new IllegalArgumentException("金额超出支持范围");return result;}
    static String money(long minor,String currency){return BigDecimal.valueOf(minor,currency.equals("JPY")?0:2).toPlainString();}
    static String kind(String kind){switch(kind){case "income":return "收入";case "refund":return "退款";case "transfer":return "本人账户互转";case "fee":return "手续费";default:return "消费";}}
    static String name(List<JSONObject> records,String id){for(JSONObject record:records)if(record.optString("id").equals(id))return record.optString("title","未命名账户");return "关联记录尚未缓存";}
    static JSONObject report(List<JSONObject> records,String month,String currency)throws Exception{long income=0,expense=0,fee=0,refund=0,transfer=0;int count=0;JSONObject categories=new JSONObject();for(JSONObject r:records){if(r.optBoolean("deleted")||!r.optString("type").equals("bill_entry"))continue;JSONObject c=r.getJSONObject("content");if((month!=null&&!c.getString("date").startsWith(month+"-"))||!c.getString("currency").equals(currency))continue;count++;long a=c.getLong("amount_minor");switch(c.getString("kind")){case "income":income=Math.addExact(income,a);break;case "expense":expense=Math.addExact(expense,a);break;case "fee":fee=Math.addExact(fee,a);break;case "refund":refund=Math.addExact(refund,a);break;case "transfer":transfer=Math.addExact(transfer,a);break;}if(Arrays.asList("expense","fee","refund").contains(c.getString("kind"))){String category=c.getString("category");if(category.isEmpty())category="未分类";long signed=c.getString("kind").equals("refund")?-a:a;categories.put(category,Math.addExact(categories.optLong(category),signed));}}return DraftState.object("income_minor",income,"expense_minor",expense,"fee_minor",fee,"refund_minor",refund,"transfer_minor",transfer,"net_expense_minor",Math.subtractExact(Math.addExact(expense,fee),refund),"categories",categories,"entry_count",count);}
}
