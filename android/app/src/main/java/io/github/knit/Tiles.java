package io.github.knit;

import android.app.PendingIntent;
import android.content.Intent;
import android.os.Build;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;

/** Buttons for Android's quick settings. */
abstract class Tiles extends TileService {
    abstract Intent where();
    @Override public void onStartListening() { Tile t = getQsTile(); if (t == null) return; t.setState(Knit.of(this).on() ? Tile.STATE_ACTIVE : Tile.STATE_INACTIVE); if (Build.VERSION.SDK_INT >= 29) t.setSubtitle(Knit.of(this).on() ? Knit.of(this).laptop() : "Not connected"); t.updateTile(); }
    @SuppressWarnings("deprecation") @Override public void onClick() { if (Knit.of(this).paired()) Keep.start(this); Intent i = where().addFlags(Intent.FLAG_ACTIVITY_NEW_TASK); if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(PendingIntent.getActivity(this, getClass().hashCode(), i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT)); else startActivityAndCollapse(i); }
    public static final class Clip extends Tiles { @Override Intent where() { return new Intent(this, ClipActivity.class); } }
    public static final class Pad extends Tiles { @Override Intent where() { return new Intent(this, PadActivity.class); } }
    public static final class See extends Tiles { @Override Intent where() { return new Intent(this, ViewActivity.class).putExtra("of", "laptop").putExtra("mode", "screen"); } }
    public static final class Show extends Tiles { @Override Intent where() { return new Intent(this, ShowActivity.class); } }
}
