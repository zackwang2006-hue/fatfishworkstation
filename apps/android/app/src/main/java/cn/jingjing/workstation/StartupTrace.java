package cn.jingjing.workstation;
import android.os.SystemClock;import org.json.JSONObject;import java.util.LinkedHashMap;
/** Process-local timings only; contains no user data and never writes a diagnostic file. */
final class StartupTrace {
 private static final LinkedHashMap<String,Long> marks=new LinkedHashMap<>();
 static synchronized void mark(String phase){if(!marks.containsKey(phase)){long at=SystemClock.elapsedRealtime()-android.os.Process.getStartElapsedRealtime();marks.put(phase,at);android.util.Log.i("WhaleStartup",phase+"="+at);}}
 static synchronized JSONObject snapshot(){return new JSONObject(marks);}
}
