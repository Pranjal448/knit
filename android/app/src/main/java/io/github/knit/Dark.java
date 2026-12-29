package io.github.knit;

import android.app.Activity;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

/** A dark page with a title row, for everything that is held in the hand: touchpad, terminal, controller, pen. */
abstract class Dark extends Activity {
    static final int INK = 0xFFE8ECF3, SOFT = 0xFF8A94A3, FIELD = 0xFF191E26, KEY = 0xFF2B323D, GREEN = 0xFF7FD6CE, RED = 0xFFFF8A80;
    Knit k; Ui ui; LinearLayout page, top; TextView title; private final Runnable watch = this::fresh;
    /** @param name null: the name of the laptop, red while it is not connected */
    void begin(Bundle b, String name, boolean whole) {
        super.onCreate(b); k = Knit.of(this); ui = new Ui(this); getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); page = ui.column(); page.setBackgroundColor(0xFF0E1116); top = ui.row(); top.addView(ui.button(R.drawable.i_back, "Back", INK, this::finish)); title = ui.one(ui.text(name == null ? "" : name, 17, INK, true)); title.setTag(name); top.addView(title, Ui.fill(1)); top.setPadding(ui.dp(4), ui.dp(4), ui.dp(4), ui.dp(4)); page.addView(top); setContentView(page); getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        if (Build.VERSION.SDK_INT >= 30) { getWindow().setDecorFitsSystemWindows(false); if (whole) { WindowInsetsController c = getWindow().getInsetsController(); if (c != null) { c.hide(WindowInsets.Type.systemBars()); c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE); } } page.setOnApplyWindowInsetsListener((v, in) -> { android.graphics.Insets i = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime()); v.setPadding(i.left, i.top, i.right, i.bottom); return in; }); } else if (whole) page.setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }
    void put(int icon, String name, Runnable r) { top.addView(ui.button(icon, name, INK, r)); }
    void fresh() { String n = (String) title.getTag(); boolean on = k.on(); title.setText(on ? n == null ? k.laptop() : n : "Not connected"); title.setTextColor(on ? INK : RED); }
    @Override protected void onStart() { super.onStart(); k.watchers.add(watch); k.hurry(); fresh(); }
    @Override protected void onStop() { super.onStop(); k.watchers.remove(watch); }
}
