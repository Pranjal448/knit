package io.github.knit;

import android.app.Activity;
import android.os.Bundle;

/** Comes to the front for a blink, because Android lets only the app in front read the clipboard, and sends it to the laptop. */
public final class ClipActivity extends Activity {
    private boolean done;
    @Override protected void onCreate(Bundle b) { super.onCreate(b); }
    @Override public void onWindowFocusChanged(boolean on) { super.onWindowFocusChanged(on); if (!on || done) return; done = true; Knit k = Knit.of(this); if (k.paired()) Keep.start(this); Phone.give(this, k, "laptop", (ok, s) -> k.say(s)); finish(); overridePendingTransition(0, 0); }
}
