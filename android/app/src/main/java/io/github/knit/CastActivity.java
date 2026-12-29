package io.github.knit;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.media.projection.MediaProjectionConfig;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Bundle;
import org.json.JSONObject;

/** Asks the owner of this phone, with Android's own question, whether the screen may be shown. Nothing starts without that yes. */
public final class CastActivity extends Activity {
    private static JSONObject order; private static boolean sound; private boolean listens; private JSONObject mine;
    static void ask(Context c, JSONObject m) { order = m; Keep.front(c, new Intent(c, CastActivity.class).addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION), m.optString("who", "A device") + " wants to see this screen", "Tap, then allow it"); }
    /** The same question, for the sound of this phone. */
    static void sound(Context c, JSONObject m) { sound = true; order = m; Keep.front(c, new Intent(c, CastActivity.class).addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION), m.optString("who", "A device") + " wants to hear this device", "Tap, then allow it"); }
    static void sound(Activity a) { sound = true; order = new JSONObject(); a.startActivity(new Intent(a, CastActivity.class).addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION)); }
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); if (b != null) { finish(); return; } mine = order; order = null; listens = sound; sound = false; if (mine == null) { finish(); return; } if (listens && checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) { requestPermissions(new String[] {android.Manifest.permission.RECORD_AUDIO}, 4); return; } ask();
    }
    @Override public void onRequestPermissionsResult(int n, String[] p, int[] r) { super.onRequestPermissionsResult(n, p, r); if (r.length > 0 && r[0] == 0) ask(); else { refuse(); finish(); } }
    private void ask() { MediaProjectionManager m = getSystemService(MediaProjectionManager.class); try { startActivityForResult(Build.VERSION.SDK_INT >= 34 ? m.createScreenCaptureIntent(MediaProjectionConfig.createConfigForDefaultDisplay()) : m.createScreenCaptureIntent(), 3); } catch (RuntimeException e) { refuse(); finish(); }
    }
    private void refuse() { Knit k = Knit.of(this); JSONObject m = mine; if (m == null) return; if (listens) { if (m.has("sid")) Lend.refuse(this, m.optString("sid"), "It was not allowed on " + k.name() + "."); return; } k.work.execute(() -> { try { Line l = k.open(Knit.o("ch", "cast", "sid", m.optString("sid")), 8000); l.put(Knit.o("no", "It was not allowed on " + k.name() + ".")); l.close(); } catch (java.io.IOException e) { /* gone */ } }); }
    @Override protected void onActivityResult(int n, int r, Intent d) { super.onActivityResult(n, r, d); if (listens) { if (r == RESULT_OK && d != null) Streams.play(this, r, d, mine.has("sid") ? mine : null); else refuse(); } else if (r == RESULT_OK && d != null) Cast.start(this, mine, r, d); else refuse(); finish(); overridePendingTransition(0, 0); }
}
