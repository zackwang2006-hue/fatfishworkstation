package cn.jingjing.workstation;
import android.content.Context;
import android.net.Uri;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebResourceResponse;
import android.webkit.WebResourceRequest;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import android.util.Base64;

final class Wallpaper {
    static String document(JSONObject file)throws Exception{
        String policy="default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none'; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'";
        String head="<meta http-equiv=\"Content-Security-Policy\" content=\""+policy+"\"><meta name=\"referrer\" content=\"no-referrer\"><style>html,body{margin:0;width:100%;height:100%;overflow:hidden}img{width:100%;height:100%;object-fit:cover}</style>";
        return head+(file.getString("mime").equals("text/html")?file.getString("content"):"<img src=\"data:"+file.getString("mime")+";base64,"+file.getString("content")+"\">");
    }
    static android.util.AtomicFile file(Context c){return new android.util.AtomicFile(new File(c.getFilesDir(),"wallpaper.json"));}
    static void save(Context context,Uri uri)throws Exception{
        String mime=context.getContentResolver().getType(uri);if(!java.util.List.of("image/jpeg","image/png","image/gif","image/webp","text/html").contains(mime==null?"":mime))throw new IllegalArgumentException("请选择 JPG、PNG、GIF、WebP 或 HTML");
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();try(InputStream in=context.getContentResolver().openInputStream(uri)){if(in==null)throw new IOException();byte[] buffer=new byte[8192];int n;while((n=in.read(buffer))!=-1){if(bytes.size()+n>8*1024*1024)throw new IllegalArgumentException("背景不能超过 8 MiB");bytes.write(buffer,0,n);}}
        JSONObject value=new JSONObject().put("mime",mime).put("content",mime.equals("text/html")?bytes.toString("UTF-8"):Base64.encodeToString(bytes.toByteArray(),Base64.NO_WRAP));android.util.AtomicFile f=file(context);FileOutputStream out=null;try{out=f.startWrite();out.write(value.toString().getBytes(StandardCharsets.UTF_8));f.finishWrite(out);}catch(Exception e){f.failWrite(out);throw e;}
    }
    static WebView view(Context context)throws Exception{
        if(!file(context).getBaseFile().exists())return null;
        String html=document(new JSONObject(new String(file(context).readFully(),StandardCharsets.UTF_8)));WebView web=new WebView(context);
        web.setBackgroundColor(0xff0b1525);web.setImportantForAccessibility(android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);web.setFocusable(false);
        web.getSettings().setJavaScriptEnabled(false);web.getSettings().setAllowFileAccess(false);web.getSettings().setAllowContentAccess(false);web.getSettings().setBlockNetworkLoads(true);web.getSettings().setDomStorageEnabled(false);web.getSettings().setSupportMultipleWindows(false);
        web.setWebViewClient(new WebViewClient(){@Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return true;}@Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){return new WebResourceResponse("text/plain","UTF-8",new ByteArrayInputStream(new byte[0]));}});
        web.loadDataWithBaseURL(null,html,"text/html","UTF-8",null);return web;
    }
}
