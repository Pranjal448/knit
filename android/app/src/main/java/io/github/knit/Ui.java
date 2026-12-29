package io.github.knit;

import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.os.Build;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.function.Consumer;

/** Small building blocks of the screens. */
final class Ui {
    final Activity a; Ui(Activity a) { this.a = a; }
    int dp(float x) { return Math.round(x * a.getResources().getDisplayMetrics().density); }
    int colour(int id) { return a.getColor(id); }
    static GradientDrawable round(int colour, float r) { GradientDrawable g = new GradientDrawable(); g.setColor(colour); g.setCornerRadius(r); return g; }
    Drawable press(int colour, float r) { return new RippleDrawable(ColorStateList.valueOf(0x33888888), round(colour, dp(r)), round(0xFFFFFFFF, dp(r))); }
    TextView text(String s, float size, int colour, boolean strong) { TextView t = new TextView(a); t.setText(s); t.setTextSize(size); t.setTextColor(colour); if (strong) t.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL)); return t; }
    TextView one(TextView t) { t.setSingleLine(true); t.setEllipsize(TextUtils.TruncateAt.END); return t; }
    ImageView icon(int id, int colour) { ImageView v = new ImageView(a); v.setImageResource(id); v.setImageTintList(ColorStateList.valueOf(colour)); return v; }
    /** Round button with a drawing; at least 48 wide for a finger. */
    ImageView button(int id, String name, int colour, Runnable work) { ImageView v = icon(id, colour); v.setScaleType(ImageView.ScaleType.CENTER); v.setContentDescription(name); if (Build.VERSION.SDK_INT >= 26) v.setTooltipText(name); v.setBackground(press(0, 24)); v.setLayoutParams(new LinearLayout.LayoutParams(dp(48), dp(48))); v.setOnClickListener(x -> work.run()); return v; }
    /** Drawing with a word below. */
    LinearLayout tool(int id, String name, int colour, Runnable work) { LinearLayout l = column(); l.setGravity(Gravity.CENTER); l.setBackground(press(0, 14)); l.setPadding(dp(4), dp(8), dp(4), dp(8)); l.addView(icon(id, colour), new LinearLayout.LayoutParams(dp(24), dp(24))); TextView t = one(text(name, 12, colour, false)); t.setGravity(Gravity.CENTER); t.setPadding(0, dp(4), 0, 0); l.addView(t); l.setContentDescription(name); l.setOnClickListener(x -> work.run()); return l; }
    TextView pill(String name, int back, int front, Runnable work) { TextView t = text(name, 15, front, true); t.setGravity(Gravity.CENTER); t.setPadding(dp(22), 0, dp(22), 0); t.setMinHeight(dp(48)); t.setBackground(press(back, 24)); t.setOnClickListener(x -> work.run()); return t; }
    TextView pill(String name, int icon, int back, int front, Runnable work) { TextView t = pill(name, back, front, work); Drawable d = a.getDrawable(icon).mutate(); d.setTint(front); d.setBounds(0, 0, dp(20), dp(20)); t.setCompoundDrawablesRelative(d, null, null, null); t.setCompoundDrawablePadding(dp(10)); return t; }
    LinearLayout row() { LinearLayout l = new LinearLayout(a); l.setGravity(Gravity.CENTER_VERTICAL); return l; }
    LinearLayout column() { LinearLayout l = new LinearLayout(a); l.setOrientation(LinearLayout.VERTICAL); return l; }
    static LinearLayout.LayoutParams fill(float weight) { return new LinearLayout.LayoutParams(0, -2, weight); }
    static LinearLayout.LayoutParams rest() { return new LinearLayout.LayoutParams(-1, 0, 1); }
    static LinearLayout.LayoutParams size(int w, int h) { return new LinearLayout.LayoutParams(w, h); }
    LinearLayout.LayoutParams gap(int w, int h, float left, float top, float right, float bottom) { LinearLayout.LayoutParams p = size(w, h); p.setMargins(dp(left), dp(top), dp(right), dp(bottom)); return p; }

    boolean night() { return (a.getResources().getConfiguration().uiMode & android.content.res.Configuration.UI_MODE_NIGHT_MASK) == android.content.res.Configuration.UI_MODE_NIGHT_YES; }

    /** A panel from below. */
    Dialog sheet(String title, View inside) {
        Dialog d = new Dialog(a); d.requestWindowFeature(Window.FEATURE_NO_TITLE); LinearLayout l = column(); float r = dp(22); GradientDrawable g = new GradientDrawable(); g.setColor(colour(R.color.card)); g.setCornerRadii(new float[] {r, r, r, r, 0, 0, 0, 0}); l.setBackground(g); l.setPadding(dp(20), dp(18), dp(20), dp(14));
        if (title != null) { TextView t = text(title, 19, colour(R.color.ink), true); t.setPadding(0, 0, 0, dp(10)); l.addView(t); } ScrollView s = new ScrollView(a); s.addView(inside); l.addView(s, new LinearLayout.LayoutParams(-1, -2));
        l.setOnApplyWindowInsetsListener((v, in) -> { int b = Build.VERSION.SDK_INT >= 30 ? in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime()).bottom : in.getSystemWindowInsetBottom(); v.setPadding(dp(20), dp(18), dp(20), dp(14) + b); return in; });
        d.setContentView(l); Window w = d.getWindow(); w.setBackgroundDrawable(null); w.setGravity(Gravity.BOTTOM); w.setLayout(Math.min(a.getResources().getDisplayMetrics().widthPixels, dp(560)), ViewGroup.LayoutParams.WRAP_CONTENT); w.setWindowAnimations(android.R.style.Animation_InputMethod); if (Build.VERSION.SDK_INT >= 30) w.setDecorFitsSystemWindows(false); w.setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE); if (!a.isFinishing()) d.show(); return d;
    }
    /** One line of a menu. */
    View line(int icon, String name, String below, Runnable work) { LinearLayout l = row(); l.setMinimumHeight(dp(54)); l.setPadding(dp(4), dp(6), dp(4), dp(6)); l.setBackground(press(0, 12)); l.addView(icon(icon, colour(R.color.soft)), gap(dp(24), dp(24), 2, 0, 18, 0)); LinearLayout c = column(); c.addView(text(name, 16, colour(R.color.ink), false)); if (below != null) c.addView(text(below, 13, colour(R.color.soft), false)); l.addView(c, fill(1)); l.setOnClickListener(v -> work.run()); return l; }
    /** A choice of a few words side by side. */
    LinearLayout choice(String[] names, int chosen, Consumer<Integer> work) {
        LinearLayout l = row(); l.setBackground(round(colour(R.color.back), dp(14))); l.setPadding(dp(4), dp(4), dp(4), dp(4)); TextView[] all = new TextView[names.length];
        for (int n = 0; n < names.length; n++) { int me = n; TextView t = text(names[n], 14, 0, true); t.setGravity(Gravity.CENTER); t.setMinHeight(dp(42)); t.setPadding(dp(4), dp(4), dp(4), dp(4)); all[n] = t; t.setOnClickListener(v -> { mark(all, me); work.accept(me); }); l.addView(t, new LinearLayout.LayoutParams(0, -1, 1)); } mark(all, chosen); return l;
    }
    private void mark(TextView[] all, int chosen) { for (int n = 0; n < all.length; n++) { boolean on = n == chosen; all[n].setBackground(on ? round(colour(R.color.main), dp(11)) : press(0, 11)); all[n].setTextColor(colour(on ? R.color.onmain : R.color.ink)); all[n].setSelected(on); } }
    /** Grey when off, green when on, on light and dark pages. */
    static android.widget.Switch dress(android.widget.Switch s, int on, int off) { int[][] st = {{android.R.attr.state_checked}, {}}; s.setThumbTintList(new ColorStateList(st, new int[] {on, 0xFFF4F6F8})); s.setTrackTintList(new ColorStateList(st, new int[] {on & 0x80FFFFFF, off})); s.setTrackTintMode(android.graphics.PorterDuff.Mode.SRC_IN); return s; }
    /** A line with a switch. */
    View turn(int icon, String name, String below, boolean on, Consumer<Boolean> work) { LinearLayout l = (LinearLayout) line(icon, name, below, () -> { }); android.widget.Switch s = dress(new android.widget.Switch(a), colour(R.color.main), 0xFF9AA5B1); s.setClickable(false); s.setChecked(on); s.setContentDescription(name); l.addView(s); l.setOnClickListener(v -> { s.setChecked(!s.isChecked()); work.accept(s.isChecked()); }); return l; }
    /** A slider that says its value while it moves; at most ten orders a second go out. */
    android.widget.SeekBar slide(String name, int max, int now, Consumer<Integer> work) { android.widget.SeekBar b = new android.widget.SeekBar(a); b.setMax(max); b.setProgress(now); b.setContentDescription(name); b.setMinimumHeight(dp(44)); long[] last = {0}; b.setOnSeekBarChangeListener(new android.widget.SeekBar.OnSeekBarChangeListener() { @Override public void onStartTrackingTouch(android.widget.SeekBar s) { s.setTag(true); } @Override public void onStopTrackingTouch(android.widget.SeekBar s) { work.accept(s.getProgress()); s.postDelayed(() -> s.setTag(null), 900); } @Override public void onProgressChanged(android.widget.SeekBar s, int v, boolean user) { long t = System.currentTimeMillis(); if (user && t - last[0] > 100) { last[0] = t; work.accept(v); } } }); return b; }
    /** Its place unless a finger is on it. */
    static void at(android.widget.SeekBar b, int v) { if (b.getTag() == null && b.getProgress() != v) b.setProgress(v); }
    TextView label(String s) { TextView t = text(s, 13, colour(R.color.soft), false); t.setPadding(dp(2), dp(14), 0, dp(6)); return t; }
    EditText field(String hint, String value) { EditText e = new EditText(a); e.setHint(hint); e.setText(value); e.setTextSize(16); e.setTextColor(colour(R.color.ink)); e.setHintTextColor(colour(R.color.soft)); e.setSingleLine(true); e.setBackground(round(colour(R.color.back), dp(14))); e.setPadding(dp(14), dp(12), dp(14), dp(12)); return e; }

    private View note; private final android.os.Handler later = new android.os.Handler(android.os.Looper.getMainLooper());
    /** A message at the bottom, with a button if there is something to do. */
    void say(String s, String act, Runnable work) {
        ViewGroup root = a.findViewById(android.R.id.content); if (note != null) root.removeView(note); later.removeCallbacksAndMessages(null); LinearLayout l = row(); l.setBackground(round(0xFF2B322E, dp(14))); l.setPadding(dp(18), dp(6), dp(8), dp(6)); l.setMinimumHeight(dp(52)); l.setElevation(dp(8)); TextView t = text(s, 14.5f, 0xFFF2F5F3, false); t.setPadding(0, dp(8), dp(10), dp(8)); l.addView(t, fill(1)); if (act != null) { TextView b = pill(act, 0, 0xFF7FE0AE, () -> { gone(root); work.run(); }); b.setPadding(dp(14), 0, dp(14), 0); l.addView(b); }
        FrameLayout.LayoutParams p = new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM); int b = 0; if (Build.VERSION.SDK_INT >= 23 && root.getRootWindowInsets() != null) b = root.getRootWindowInsets().getSystemWindowInsetBottom(); p.setMargins(dp(14), 0, dp(14), b + dp(96)); root.addView(l, p); note = l; l.setAlpha(0); l.animate().alpha(1).setDuration(140); l.announceForAccessibility(s); later.postDelayed(() -> gone(root), act != null ? 7000 : Math.max(3200, 1800 + 70 * s.length()));
    }
    private void gone(ViewGroup root) { if (note != null) root.removeView(note); note = null; }

    void ask(String title, String text, String yes, Runnable work) { LinearLayout l = column(); if (text != null) l.addView(text(text, 15, colour(R.color.soft), false)); LinearLayout b = row(); Dialog[] d = {null}; b.addView(pill("Cancel", colour(R.color.back), colour(R.color.ink), () -> d[0].dismiss()), gap(0, -2, 0, 0, 5, 0)); b.addView(pill(yes, colour(R.color.main), colour(R.color.onmain), () -> { d[0].dismiss(); work.run(); }), gap(0, -2, 5, 0, 0, 0)); for (int n = 0; n < 2; n++) ((LinearLayout.LayoutParams) b.getChildAt(n).getLayoutParams()).weight = 1; b.setPadding(0, dp(16), 0, 0); l.addView(b); d[0] = sheet(title, l); }
    void askWords(String title, String value, String hint, String yes, String[] ideas, Consumer<String> work) {
        LinearLayout l = column(); EditText e = field(hint, value); l.addView(e, new LinearLayout.LayoutParams(-1, -2)); Dialog[] d = {null}; if (ideas.length > 0) { l.addView(label("From the page")); for (String i : ideas) { TextView t = one(text(i, 15, colour(R.color.ink), false)); t.setPadding(dp(12), dp(11), dp(12), dp(11)); t.setBackground(press(0, 10)); t.setOnClickListener(v -> { e.setText(i); e.setSelection(e.length()); }); l.addView(t, new LinearLayout.LayoutParams(-1, -2)); } }
        Runnable go = () -> { d[0].dismiss(); work.accept(e.getText().toString()); }; e.setOnEditorActionListener((v, n, k) -> { go.run(); return true; }); e.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_DONE); l.addView(pill(yes, colour(R.color.main), colour(R.color.onmain), go), gap(-1, -2, 0, 16, 0, 0)); d[0] = sheet(title, l); e.selectAll(); e.requestFocus(); d[0].getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE | android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
    }
}
