package io.github.knit;

import android.app.Activity;
import android.app.Dialog;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.WindowInsets;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;

/** Everything that can be plugged into something else, on whatever device it is. */
public final class PlugActivity extends Activity {
    private static final Object[][] GROUPS = {{"Cameras", "cam", ""}, {"Microphones", "mic", ""}, {"Sound", "sound", "out"}, {"Screens", "screen", ""}, {"Keyboards, mice, controllers", "keys", "mouse pad"}};
    private static final Map<String, String> TO = new LinkedHashMap<>(); static { TO.put("vcam", "As a camera for programs"); TO.put("vmic", "As a microphone for programs"); TO.put("speaker", "Hear it from"); TO.put("show", "See it on"); TO.put("hands", "Use it on"); TO.put("vpad", "Use it on"); }
    private static final String[] CUT = {"Loudspeaker of ", "Microphone for programs on ", "Camera for programs on ", "Types and clicks on ", "Controller for games on ", "Shown on the screen of "};
    private Knit k; private Ui ui; private LinearLayout list; private String shown = ""; private final Runnable watch = this::look; private Dialog sheet;
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); k = Knit.of(this); ui = new Ui(this); LinearLayout page = ui.column(), top = ui.row(); page.setBackgroundColor(ui.colour(R.color.back)); top.setPadding(ui.dp(6), ui.dp(8), ui.dp(12), ui.dp(4)); top.addView(ui.button(R.drawable.i_back, "Back", ui.colour(R.color.ink), this::finish)); top.addView(ui.text("Connections", 22, ui.colour(R.color.ink), true), Ui.fill(1)); page.addView(top); ScrollView s = new ScrollView(this); list = ui.column(); android.widget.FrameLayout mid = new android.widget.FrameLayout(this); mid.addView(list, new android.widget.FrameLayout.LayoutParams(Math.min(getResources().getDisplayMetrics().widthPixels, ui.dp(620)), -2, Gravity.CENTER_HORIZONTAL)); s.addView(mid); page.addView(s, Ui.rest()); setContentView(page);
        if (Build.VERSION.SDK_INT >= 30) { getWindow().setDecorFitsSystemWindows(false); android.view.WindowInsetsController c = getWindow().getInsetsController(); if (c != null && !ui.night()) c.setSystemBarsAppearance(24, 24); page.setOnApplyWindowInsetsListener((v, in) -> { android.graphics.Insets i = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout()); v.setPadding(i.left, i.top, i.right, i.bottom); return in; }); }
    }
    @Override protected void onStart() { super.onStart(); k.watchers.add(watch); k.hurry(); shown = ""; look(); }
    @Override protected void onStop() { super.onStop(); k.watchers.remove(watch); }
    static int icon(String kind) { switch (kind) { case "cam": return R.drawable.i_cam; case "mic": return R.drawable.i_mic; case "screen": return R.drawable.i_see; case "keys": return R.drawable.i_keyboard; case "mouse": return R.drawable.i_pad; case "pad": return R.drawable.i_game; default: return R.drawable.i_sound; } }
    private boolean mine(JSONObject r) { return r.optJSONArray("from") != null && r.optJSONArray("from").optString(0).equals(k.id()); }
    private void look() {
        String now = k.on() + k.board.toString(); if (now.equals(shown)) return; shown = now; list.removeAllViews(); int soft = ui.colour(R.color.soft); TextView t = ui.text(k.on() ? "Whatever is plugged into one device works on the others. Tap a thing and choose where. It stays connected, and comes back by itself." : "Not connected to " + k.laptop() + " right now.", 14.5f, soft, false); t.setPadding(ui.dp(24), ui.dp(4), ui.dp(24), ui.dp(12)); list.addView(t); if (!k.on()) return; int n = 0;
        for (Object[] g : GROUPS) { List<JSONObject> all = new ArrayList<>(); for (int i = 0; i < k.board.length(); i++) { JSONObject r = k.board.optJSONObject(i); if (r == null) continue; String d = r.optString("kind"); if ((d.equals(g[1]) || !((String) g[2]).isEmpty() && (" " + g[2] + " ").contains(" " + d + " ")) && r.optJSONArray("now").length() + r.optJSONArray("can").length() > 0) all.add(r); }
            if (all.isEmpty()) continue; n++; all.sort((a, b) -> rank(a) - rank(b)); TextView h = ui.text((String) g[0], 14, soft, true); h.setPadding(ui.dp(24), ui.dp(8), 0, ui.dp(6)); h.setAccessibilityHeading(true); list.addView(h); LinearLayout c = ui.column(); c.setBackground(Ui.round(ui.colour(R.color.card), ui.dp(20))); c.setPadding(ui.dp(12), ui.dp(6), ui.dp(12), ui.dp(6)); list.addView(c, ui.gap(-1, -2, 12, 0, 12, 10)); for (JSONObject r : all) row(c, r); }
        if (n == 0) { TextView e = ui.text("Nothing to connect yet. The cameras, microphones, loudspeakers, screens, keyboards and mice of all your devices appear here.", 16, soft, false); e.setGravity(Gravity.CENTER); e.setPadding(ui.dp(36), ui.dp(48), ui.dp(36), 0); list.addView(e); }
    }
    private int rank(JSONObject r) { return (r.optJSONArray("now").length() > 0 ? 0 : 2) + (mine(r) ? 0 : 1); }
    private void row(LinearLayout c, JSONObject r) {
        JSONArray now = r.optJSONArray("now"); boolean can = r.optJSONArray("can").length() > 0; c.addView(ui.line(icon(r.optString("kind")), r.optString("name"), (mine(r) ? "This " + (k.tablet() ? "tablet" : "phone") : r.optString("of")) + (r.optBoolean("away") ? ", pulled out" : ""), () -> { if (can) where(r); }));
        for (int i = 0; i < now.length(); i++) { JSONObject n = now.optJSONObject(i); LinearLayout l = ui.row(); l.setPadding(ui.dp(30), 0, 0, 0); l.addView(ui.icon(n.optBoolean("on") ? R.drawable.i_check : R.drawable.i_clock, ui.colour(n.optBoolean("on") ? R.color.main : R.color.soft)), ui.gap(ui.dp(20), ui.dp(20), 0, 0, 12, 0)); LinearLayout w = ui.column(); w.addView(ui.text(n.optString("text"), 15, ui.colour(n.optBoolean("on") ? R.color.main : R.color.ink), true)); if (!n.optString("say").isEmpty()) w.addView(ui.text(n.optString("say"), 13, ui.colour(R.color.soft), false)); l.addView(w, Ui.fill(1)); l.addView(ui.button(R.drawable.i_close, "Unplug: " + n.optString("text"), ui.colour(R.color.soft), () -> k.ask("laptop", "unplug", n.optString("key"), (ok, s) -> { if (!s.isEmpty()) ui.say(s, null, null); }))); c.addView(l); }
    }
    private void where(JSONObject r) {
        LinearLayout l = ui.column(); JSONArray can = r.optJSONArray("can"); for (Map.Entry<String, String> e : TO.entrySet()) { boolean first = true; for (int i = 0; i < can.length(); i++) { JSONObject x = can.optJSONObject(i); if (!x.optString("kind").equals(e.getKey())) continue; if (first) { l.addView(ui.label(e.getValue())); first = false; } String s = x.optString("text"); for (String q : CUT) if (s.startsWith(q)) s = s.substring(q.length()); String to = x.optJSONArray("to").optString(0); boolean me = to.equals(k.id()); JSONObject d = k.device(to); l.addView(ui.line(to.equals("laptop") ? R.drawable.i_laptop : d != null && d.optString("what").equals("tablet") ? R.drawable.i_tablet : d != null && (d.optString("what").equals("computer") || d.optString("what").equals("browser")) ? R.drawable.i_laptop : R.drawable.i_phone, me ? s + " (here)" : s, null, () -> { sheet.dismiss(); plug(r, x); })); } }
        sheet = ui.sheet(r.optString("name"), l);
    }
    private void plug(JSONObject r, JSONObject x) { if (mine(r)) Ports.mine(r.optJSONArray("from").optString(1)); k.ask("laptop", "plug", Knit.o("from", r.optJSONArray("from"), "to", x.optJSONArray("to")), (ok, s) -> { if (!isDestroyed()) ui.say(!s.isEmpty() ? s : ok ? "Connected" : "That did not work.", null, null); }); }
}
