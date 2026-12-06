package cn.jingjing.workstation;

import org.json.JSONArray;
import org.json.JSONObject;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;

/** Matches the shared schema: fixed UTC+08, original occurrence keys, exclusive query end. */
final class Schedule {
    static final long DAY = 86400000L;
    static final ZoneOffset ZONE = ZoneOffset.ofHours(8);
    static Long nullable(JSONObject object, String name) { return object.isNull(name) || !object.has(name) ? null : object.optLong(name); }
    static String date(long at) { return Instant.ofEpochMilli(at).atOffset(ZONE).format(DateTimeFormatter.ofPattern("yyyy-MM-dd")); }
    static String dateTime(long at) { return Instant.ofEpochMilli(at).atOffset(ZONE).format(DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm")); }
    static String time(long at) { return Instant.ofEpochMilli(at).atOffset(ZONE).format(DateTimeFormatter.ofPattern("HH:mm")); }
    static long parse(String value, boolean allDay) {
        try { String input = value.trim(); if (allDay) return LocalDate.parse(input.substring(0, 10)).atStartOfDay().toInstant(ZONE).toEpochMilli(); return LocalDateTime.parse(input, DateTimeFormatter.ofPattern("uuuu-MM-dd HH:mm").withResolverStyle(java.time.format.ResolverStyle.STRICT)).toInstant(ZONE).toEpochMilli(); }
        catch (Exception error) { throw new IllegalArgumentException("时间格式为 2026-12-01 09:00；全天日程可只填日期"); }
    }
    static JSONArray minutes(String value) throws Exception {
        JSONArray result = new JSONArray(); java.util.TreeSet<Integer> unique = new java.util.TreeSet<>(Comparator.reverseOrder());
        if (value.trim().isEmpty()) return result;
        for (String item : value.replace('，', ',').split(",")) { int number; try { number = Integer.parseInt(item.trim()); } catch (Exception error) { throw new IllegalArgumentException("提醒请输入逗号分隔的分钟数，例如 1440,60"); } if (number < 0 || number > 527040) throw new IllegalArgumentException("提醒提前量需在 0–527040 分钟内"); unique.add(number); }
        if (unique.size() > 32) throw new IllegalArgumentException("最多设置 32 个提醒"); for (int number : unique) result.put(number); return result;
    }
    static String minuteText(JSONArray values) { List<String> result = new ArrayList<>(); for (int i = 0; i < values.length(); i++) result.add(Integer.toString(values.optInt(i))); return String.join(",", result); }
    static JSONObject emptyEvent(long at) throws Exception {
        return new JSONObject().put("start_at", at).put("end_at", at + 3600000L).put("timezone", "Asia/Shanghai").put("all_day", false).put("description", "").put("location", "").put("source_url", "").put("completed", false).put("reminder_minutes", new JSONArray().put(1440).put(60)).put("checkpoints", new JSONArray()).put("recurrence", JSONObject.NULL).put("exceptions", new JSONArray());
    }
    static void validate(JSONObject event) throws Exception {
        Long start = nullable(event, "start_at"), end = nullable(event, "end_at");
        if (!event.optString("timezone").equals("Asia/Shanghai")) throw new IllegalArgumentException("当前只支持北京时间");
        JSONArray checkpoints = event.getJSONArray("checkpoints"); if (start == null && checkpoints.length() == 0) throw new IllegalArgumentException("请填写活动开始时间或至少一个关键节点");
        if (end != null && (start == null || end <= start)) throw new IllegalArgumentException("结束时间必须晚于开始时间");
        if (event.getBoolean("all_day") && start != null && (start + 8 * 3600000L) % DAY != 0) throw new IllegalArgumentException("全天活动需从北京时间零点开始");
        JSONObject recurrence = event.optJSONObject("recurrence");
        if (recurrence != null) { if (start == null || !(recurrence.getString("frequency").equals("daily") || recurrence.getString("frequency").equals("weekly")) || recurrence.getInt("interval") < 1 || recurrence.getInt("interval") > 365) throw new IllegalArgumentException("重复日程需要开始时间，间隔为 1–365"); Long until = nullable(recurrence, "until"); if (until != null && until < start) throw new IllegalArgumentException("重复结束时间不能早于首次开始"); }
        String source = event.getString("source_url"); if (!source.isEmpty()) { java.net.URI uri = new java.net.URI(source); if (!("https".equals(uri.getScheme()) || "http".equals(uri.getScheme())) || uri.getHost() == null || uri.getUserInfo() != null) throw new IllegalArgumentException("来源链接需为 http(s) 地址"); }
        for (int i = 0; i < checkpoints.length(); i++) { JSONObject checkpoint = checkpoints.getJSONObject(i); if (checkpoint.getString("title").trim().isEmpty()) throw new IllegalArgumentException("关键节点需要标题"); checkpoint.getLong("at"); checkpoint.getJSONArray("reminder_minutes"); }
    }
    static JSONObject payload(JSONObject record) throws Exception { RecordProtocol.requireEditable(record); JSONObject payload = new JSONObject().put("title", record.getString("title")); if (record.has("event")) payload.put("event", new JSONObject(record.getJSONObject("event").toString())); return payload; }
    static List<JSONObject> expand(List<JSONObject> records, long from, long to, boolean includeCancelled) throws Exception {
        List<JSONObject> output = new ArrayList<>();
        for (JSONObject record : records) {
            if (record.optBoolean("deleted") || record.optString("state").equals("pending_delete")) continue;
            JSONObject event = record.optJSONObject("event"); if (event == null) continue;
            Long base = nullable(event, "start_at"), baseEnd = nullable(event, "end_at"); JSONObject recurrence = event.optJSONObject("recurrence"); JSONArray checkpoints = event.getJSONArray("checkpoints");
            long step = recurrence == null ? 0 : (recurrence.getString("frequency").equals("weekly") ? 7 : 1) * DAY * recurrence.getInt("interval");
            long until = recurrence == null || recurrence.isNull("until") ? Long.MAX_VALUE : recurrence.getLong("until");
            HashMap<Long,JSONObject> exceptions = new HashMap<>(); JSONArray array = event.getJSONArray("exceptions"); for (int i = 0; i < array.length(); i++) exceptions.put(array.getJSONObject(i).getLong("occurrence_at"), array.getJSONObject(i));
            long minOffset = 0, maxOffset = base != null && baseEnd != null ? baseEnd - base : 0;
            if (base != null) for (int i = 0; i < checkpoints.length(); i++) { long delta = checkpoints.getJSONObject(i).getLong("at") - base; minOffset = Math.min(minOffset, delta); maxOffset = Math.max(maxOffset, delta); }
            java.util.TreeSet<Long> indices = new java.util.TreeSet<>();
            if (step == 0) indices.add(0L);
            else {
                long first = Math.max(0, Math.floorDiv(from - maxOffset - base, step) - 1), last = Math.max(first, Math.floorDiv(to - minOffset - base, step) + 1);
                if (last - first > 100000) throw new IllegalArgumentException("日程展开跨度超过本机上限，请缩小日期范围或拆分跨度过大的系列");
                for (long index = first; index <= last; index++) if (base + index * step <= until) indices.add(index);
                for (long original : exceptions.keySet()) if (original >= base && (original - base) % step == 0 && original <= until) indices.add((original - base) / step);
            }
            for (long index : indices) {
                Long original = base == null ? null : base + index * step; JSONObject exception = original == null ? null : exceptions.get(original);
                boolean cancelled = exception != null && exception.optBoolean("cancelled"); if (cancelled && !includeCancelled) continue;
                Long start = original; if (exception != null && !exception.isNull("start_at")) start = Long.valueOf(exception.getLong("start_at"));
                Long end = null; if (exception != null && !exception.isNull("end_at")) end = Long.valueOf(exception.getLong("end_at")); else if (baseEnd != null && start != null) end = Long.valueOf(start + baseEnd - base);
                boolean completed = event.getBoolean("completed") || (exception != null && exception.optBoolean("completed")); Long occurrence = step == 0 ? null : original;
                if (start != null && start < to && (end == null ? start >= from : end > from)) output.add(entry(record, event, "event", null, occurrence, start, end, completed, cancelled, record.getString("title"), event.getJSONArray("reminder_minutes")));
                for (int i = 0; i < checkpoints.length(); i++) {
                    JSONObject point = checkpoints.getJSONObject(i); long at = point.getLong("at") + (base == null || start == null ? 0 : start - base);
                    if (at >= from && at < to) output.add(entry(record, event, point.getString("kind"), point.getString("id"), occurrence, at, null, completed || point.getBoolean("completed"), cancelled, point.getString("title"), point.getJSONArray("reminder_minutes")));
                }
                if (output.size() > 20000) throw new IllegalArgumentException("日程数量超过当前显示范围，请缩小日期范围");
            }
        }
        output.sort(Comparator.comparingLong((JSONObject item) -> item.optLong("at")).thenComparing(item -> item.optString("id"))); return output;
    }
    private static JSONObject entry(JSONObject record, JSONObject event, String kind, String checkpoint, Long occurrence, long at, Long end, boolean completed, boolean cancelled, String title, JSONArray minutes) throws Exception {
        JSONArray id = new JSONArray().put(record.getString("id")).put(occurrence == null ? JSONObject.NULL : occurrence).put(checkpoint == null ? JSONObject.NULL : checkpoint);
        return new JSONObject().put("id", id.toString()).put("entity_id", record.getString("id")).put("version", record.getLong("version")).put("title", title).put("event_title", record.getString("title")).put("kind", kind).put("at", at).put("start_at", at).put("end_at", end == null ? JSONObject.NULL : end).put("occurrence_at", occurrence == null ? JSONObject.NULL : occurrence).put("checkpoint_id", checkpoint == null ? JSONObject.NULL : checkpoint).put("timezone", "Asia/Shanghai").put("all_day", kind.equals("event") && event.getBoolean("all_day")).put("description", event.getString("description")).put("location", event.getString("location")).put("source_url", event.getString("source_url")).put("completed", completed).put("cancelled", cancelled).put("reminder_minutes", new JSONArray(minutes.toString())).put("state", record.optString("state", "synced"));
    }
    static List<JSONObject> reminders(List<JSONObject> records, long from, long to, String epoch) throws Exception {
        // An early reminder may concern an occurrence after the requested reminder range.
        long max = 0;
        for (JSONObject record : records) { JSONObject event = record.optJSONObject("event"); if (event == null) continue; JSONArray minutes = event.getJSONArray("reminder_minutes"); for (int i = 0; i < minutes.length(); i++) max = Math.max(max, minutes.getLong(i) * 60000L); JSONArray points = event.getJSONArray("checkpoints"); for (int i = 0; i < points.length(); i++) { JSONArray offsets = points.getJSONObject(i).getJSONArray("reminder_minutes"); for (int j = 0; j < offsets.length(); j++) max = Math.max(max, offsets.getLong(j) * 60000L); } }
        List<JSONObject> output = new ArrayList<>();
        List<JSONObject> eligible = new ArrayList<>(); for (JSONObject record : records) if (!record.optString("state").equals("conflict") && !record.optString("state").equals("failed") && !record.optString("state").equals("awaiting_refresh")) eligible.add(record);
        for (JSONObject entry : expand(eligible, from - 9 * 3600000L, to + max, false)) {
            if (entry.getBoolean("completed")) continue;
            long target = entry.getLong("at") + (entry.getBoolean("all_day") ? 9 * 3600000L : 0); JSONArray offsets = entry.getJSONArray("reminder_minutes");
            for (int i = 0; i < offsets.length(); i++) {
                long minutes = offsets.getLong(i), fire = target - minutes * 60000L; if (fire < from || fire >= to) continue;
                JSONObject result = new JSONObject(entry.toString());
                JSONArray id = new JSONArray().put(epoch).put(entry.getString("entity_id")).put(entry.get("occurrence_at")).put(entry.get("checkpoint_id")).put(minutes).put(target);
                result.put("id", id.toString()).put("epoch", epoch).put("target_at", target).put("fire_at", fire).put("minutes", minutes); output.add(result);
            }
        }
        output.sort(Comparator.comparingLong((JSONObject item) -> item.optLong("fire_at")).thenComparing(item -> item.optString("id"))); return output;
    }
    static JSONObject exception(JSONObject event, long occurrence) throws Exception {
        JSONArray values = event.getJSONArray("exceptions"); for (int i = 0; i < values.length(); i++) if (values.getJSONObject(i).getLong("occurrence_at") == occurrence) return values.getJSONObject(i);
        JSONObject value = new JSONObject().put("occurrence_at", occurrence).put("cancelled", false).put("completed", false).put("start_at", JSONObject.NULL).put("end_at", JSONObject.NULL); values.put(value); return value;
    }
}
