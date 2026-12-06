package cn.jingjing.workstation;

import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/** Uses native HTTP: no CORS override, no forged Host or Origin headers, no redirects. */
final class Api {
    static final class Failure extends Exception {
        final String code; final int status;
        Failure(String code, int status) { super(code); this.code = code; this.status = status; }
    }
    final String base, token;
    private boolean protocolChecked;
    Api(String base, String token) throws Exception { this.base = validateUrl(base); this.token = token; }
    static String validateUrl(String input) throws Exception {
        URI uri = new URI(input.trim());
        if (!("https".equals(uri.getScheme()) || "http".equals(uri.getScheme())) || uri.getHost() == null || uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null || !(uri.getPath().isEmpty() || "/".equals(uri.getPath())))
            throw new IllegalArgumentException("后台地址需为完整的 http(s)://主机:端口，不能含路径或密码");
        return input.trim().replaceAll("/+$", "");
    }
    JSONObject call(String path, JSONObject body) throws Exception {
        if (path.startsWith("/v1/") && !path.equals("/v1/capabilities")) ensureCapabilities();
        return request(path, body);
    }
    synchronized void ensureCapabilities() throws Exception {
        if (protocolChecked) return;
        JSONObject value;
        try { value = request("/v1/capabilities", null); } catch(Failure error) { if(error.status==404)throw new Failure("UNSUPPORTED_PROTOCOL",404);throw error; }
        RecordProtocol.validateCapabilities(value);
        protocolChecked = true;
    }
    private JSONObject request(String path, JSONObject body) throws Exception {
        HttpURLConnection connection = (HttpURLConnection)new URL(base + path).openConnection();
        connection.setConnectTimeout(8000); connection.setReadTimeout(12000); connection.setInstanceFollowRedirects(false);
        connection.setRequestProperty("Accept", "application/json"); connection.setRequestProperty("Authorization", "Bearer " + token);
        connection.setRequestProperty("X-Jingjing-Protocol", "4");
        try {
            if (body != null) {
                connection.setRequestMethod("POST"); connection.setDoOutput(true);
                connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                byte[] bytes = body.toString().getBytes(StandardCharsets.UTF_8); connection.setFixedLengthStreamingMode(bytes.length);
                try (java.io.OutputStream output = connection.getOutputStream()) { output.write(bytes); }
            }
            int code = connection.getResponseCode();
            InputStream input = code >= 200 && code < 300 ? connection.getInputStream() : connection.getErrorStream();
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            if (input != null) try (InputStream stream = input) {
                byte[] block = new byte[8192]; int length;
                while ((length = stream.read(block)) != -1) { if (bytes.size() + length > 4 * 1024 * 1024) throw new Failure("RESPONSE_TOO_LARGE", 0); bytes.write(block, 0, length); }
            }
            JSONObject result;
            try { result = new JSONObject(bytes.toString(StandardCharsets.UTF_8.name())); }
            catch (Exception invalid) { throw new Failure("INVALID_RESPONSE", code); }
            if (code < 200 || code >= 300) throw new Failure(result.optString("error", "HTTP_" + code), code);
            return result;
        } finally { connection.disconnect(); }
    }
    HttpURLConnection binaryConnection(String path) throws Exception {
        ensureCapabilities();
        HttpURLConnection connection = (HttpURLConnection)new URL(base + path).openConnection();
        connection.setConnectTimeout(8000); connection.setReadTimeout(20000); connection.setInstanceFollowRedirects(false);
        connection.setRequestProperty("Authorization", "Bearer " + token); connection.setRequestProperty("X-Jingjing-Protocol", "4"); return connection;
    }
    JSONObject upload(java.io.File file, JSONObject item, String epoch) throws Exception {
        String path = "/v1/attachments/" + item.getString("id") + "?filename=" + java.net.URLEncoder.encode(item.getString("filename"), "UTF-8") + "&epoch=" + java.net.URLEncoder.encode(epoch, "UTF-8");
        HttpURLConnection connection = binaryConnection(path);
        try {
            connection.setRequestMethod("PUT"); connection.setDoOutput(true); connection.setRequestProperty("Content-Type", item.getString("mime")); connection.setFixedLengthStreamingMode(file.length());
            try (InputStream input = new java.io.FileInputStream(file); java.io.OutputStream output = connection.getOutputStream()) { byte[] buffer = new byte[65536]; int count; while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count); }
            int status = connection.getResponseCode(); InputStream input = status >= 200 && status < 300 ? connection.getInputStream() : connection.getErrorStream();
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            if (input != null) try (InputStream stream = input) { byte[] buffer = new byte[4096]; int count; while ((count = stream.read(buffer)) != -1) { if (output.size() + count > 65536) throw new Failure("INVALID_RESPONSE", status); output.write(buffer, 0, count); } }
            JSONObject result = new JSONObject(output.toString("UTF-8"));
            if (status < 200 || status >= 300) throw new Failure(result.optString("error", "HTTP_" + status), status);
            return result;
        } finally { connection.disconnect(); }
    }
}
