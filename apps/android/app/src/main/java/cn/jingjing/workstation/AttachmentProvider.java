package cn.jingjing.workstation;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import org.json.JSONObject;
import java.io.FileNotFoundException;

/** Only explicit, temporary read grants for one SHA-256 file; no path traversal or writes. */
public final class AttachmentProvider extends ContentProvider {
    @Override public boolean onCreate() { return true; }
    private String id(Uri uri) throws FileNotFoundException { if (uri.getPathSegments().size() != 1 || !uri.getLastPathSegment().matches("[a-f0-9]{64}")) throw new FileNotFoundException("invalid attachment"); return uri.getLastPathSegment(); }
    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (!"r".equals(mode)) throw new FileNotFoundException("read only");
        try { AttachmentCache cache = new AttachmentCache(getContext()); String id = id(uri); JSONObject item = cache.item(id); if (item == null || !cache.verify(id, item.getLong("size"))) throw new FileNotFoundException("uncached attachment"); return ParcelFileDescriptor.open(cache.file(id), ParcelFileDescriptor.MODE_READ_ONLY); }
        catch (Exception error) { throw new FileNotFoundException("attachment unavailable"); }
    }
    @Override public String getType(Uri uri) { try { JSONObject item = new AttachmentCache(getContext()).item(id(uri)); return item == null ? "application/octet-stream" : item.getString("mime"); } catch (Exception error) { return "application/octet-stream"; } }
    @Override public Cursor query(Uri uri, String[] projection, String selection, String[] args, String order) {
        MatrixCursor cursor = new MatrixCursor(new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE});
        try { JSONObject item = new AttachmentCache(getContext()).item(id(uri)); if (item != null) cursor.addRow(new Object[]{item.getString("filename"), item.getLong("size")}); } catch (Exception ignored) {} return cursor;
    }
    @Override public Uri insert(Uri uri, ContentValues values) { throw new UnsupportedOperationException("read only"); }
    @Override public int update(Uri uri, ContentValues values, String selection, String[] args) { throw new UnsupportedOperationException("read only"); }
    @Override public int delete(Uri uri, String selection, String[] args) { throw new UnsupportedOperationException("read only"); }
}
