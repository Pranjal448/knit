package io.github.knit;

import android.Manifest;
import android.annotation.SuppressLint;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Matrix;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.util.Size;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.TextView;
import androidx.activity.ComponentActivity;
import androidx.camera.core.Camera;
import androidx.camera.core.CameraSelector;
import androidx.camera.core.FocusMeteringAction;
import androidx.camera.core.ImageAnalysis;
import androidx.camera.core.ImageCapture;
import androidx.camera.core.ImageCaptureException;
import androidx.camera.core.ImageProxy;
import androidx.camera.core.Preview;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.camera.view.PreviewView;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/** The scanner of the laptop: it sees the picture there, takes pages from there or here, and keeps them there. */
@SuppressLint("ClickableViewAccessibility") public final class SnapActivity extends ComponentActivity {
    private Knit k; private Ui ui; private PreviewView view; private ImageCapture shot; private Camera cam; private volatile Line line; private String sid; private TextView count, words; private int pages; private boolean torch, busy, gone; private long last; private final ExecutorService one = Executors.newSingleThreadExecutor();
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); k = Knit.of(this); ui = new Ui(this); sid = getIntent().getStringExtra("sid"); getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); FrameLayout f = new FrameLayout(this); f.setBackgroundColor(0xFF000000); view = new PreviewView(this); view.setScaleType(PreviewView.ScaleType.FIT_CENTER); f.addView(view, -1, -1); words = ui.text("Scanner of " + k.laptop() + ". Tap the page to make it sharp.", 14, 0xFFFFFFFF, false); words.setGravity(Gravity.CENTER); words.setPadding(ui.dp(16), ui.dp(48), ui.dp(16), ui.dp(8)); words.setShadowLayer(6, 0, 1, 0xFF000000); f.addView(words, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP));
        android.widget.LinearLayout low = ui.row(); low.setGravity(Gravity.CENTER); low.setPadding(0, 0, 0, ui.dp(34)); low.addView(ui.button(R.drawable.i_close, "Finish", 0xFFFFFFFF, this::finish)); count = ui.text("0 pages", 14, 0xFFFFFFFF, false); View s = new View(this); s.setBackground(ui.press(0xFFFFFFFF, 36)); s.setContentDescription("Take the page"); s.setOnClickListener(v -> shoot()); low.addView(s, ui.gap(ui.dp(72), ui.dp(72), 40, 0, 40, 0)); low.addView(ui.button(R.drawable.i_torch, "Light", 0xFFFFFFFF, () -> torch(!torch))); f.addView(low, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM)); FrameLayout.LayoutParams p = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL); p.bottomMargin = ui.dp(116); f.addView(count, p); setContentView(f);
        view.setOnTouchListener((v, e) -> { if (e.getAction() == android.view.MotionEvent.ACTION_UP && cam != null) { cam.getCameraControl().startFocusAndMetering(new FocusMeteringAction.Builder(view.getMeteringPointFactory().createPoint(e.getX(), e.getY())).build()); v.performClick(); } return true; }); if (Streams.may(this, Manifest.permission.CAMERA)) begin(); else requestPermissions(new String[] {Manifest.permission.CAMERA}, 1);
    }
    @Override public void onRequestPermissionsResult(int n, String[] p, int[] r) { super.onRequestPermissionsResult(n, p, r); if (Streams.may(this, Manifest.permission.CAMERA)) begin(); else { k.say("Without the camera there is no scanner."); finish(); } }
    private void begin() {
        if (Streams.cam != null) Streams.cam(this, false, false); k.work.execute(() -> { Line l = null; try { l = k.open(Knit.o("ch", "snap", "sid", sid), 0); line = l; if (gone) { l.closeNow(); return; } while (true) { Line.Frame f = l.get(); if (f.o == null) continue; JSONObject o = f.o; runOnUiThread(() -> { if (o.optBoolean("shoot")) shoot(); if (o.has("torch")) torch(o.optBoolean("torch")); if (o.has("zoom") && cam != null) cam.getCameraControl().setLinearZoom((float) o.optDouble("zoom")); if (o.has("pages")) { pages = o.optInt("pages"); count(); } if (o.has("say")) words.setText(o.optString("say")); if (o.optBoolean("end")) finish(); }); } } catch (java.io.IOException e) { Log.i("Knit", "snap: " + e); } finally { if (l != null) l.closeNow(); } runOnUiThread(() -> { if (!gone) { k.say("The laptop has ended the scan."); finish(); } }); });
        var f = ProcessCameraProvider.getInstance(this); f.addListener(() -> { try { ProcessCameraProvider p = f.get(); if (gone) return; Preview v = new Preview.Builder().build(); v.setSurfaceProvider(view.getSurfaceProvider()); shot = new ImageCapture.Builder().setCaptureMode(ImageCapture.CAPTURE_MODE_MAXIMIZE_QUALITY).setJpegQuality(94).build(); @SuppressWarnings("deprecation") ImageAnalysis a = new ImageAnalysis.Builder().setTargetResolution(new Size(480, 640)).setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888).setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).build(); a.setAnalyzer(one, this::look); p.unbindAll(); cam = p.bindToLifecycle(this, CameraSelector.DEFAULT_BACK_CAMERA, v, shot, a); Line l = line; if (l != null) l.put(Knit.o("torch", cam.getCameraInfo().hasFlashUnit())); } catch (ExecutionException | InterruptedException | RuntimeException e) { Log.w("Knit", "snap", e); k.say("The camera does not start."); finish(); } }, getMainExecutor());
    }
    /** About eight small pictures a second for the laptop. */
    private void look(ImageProxy i) { try (i) { Line l = line; long now = System.currentTimeMillis(); if (l == null || now - last < 120 || l.waiting() > 60000) return; last = now; Bitmap b = i.toBitmap(); int r = i.getImageInfo().getRotationDegrees(); if (r != 0) { Matrix m = new Matrix(); m.postRotate(r); b = Bitmap.createBitmap(b, 0, 0, b.getWidth(), b.getHeight(), m, false); } ByteArrayOutputStream o = new ByteArrayOutputStream(); b.compress(Bitmap.CompressFormat.JPEG, 60, o); l.data(o.toByteArray(), o.size()); } catch (RuntimeException e) { Log.w("Knit", "look", e); } }
    private void torch(boolean on) { if (cam != null && cam.getCameraInfo().hasFlashUnit()) { torch = on; cam.getCameraControl().enableTorch(on); } }
    private void count() { count.setText(pages + (pages == 1 ? " page" : " pages")); }
    private void shoot() {
        if (shot == null || busy) return; busy = true; view.animate().alpha(.3f).setDuration(60).withEndAction(() -> view.animate().alpha(1).setDuration(120)); File f = new File(getCacheDir(), "page-" + System.currentTimeMillis() + ".jpg"); shot.takePicture(new ImageCapture.OutputFileOptions.Builder(f).build(), one, new ImageCapture.OnImageSavedCallback() {
            @Override public void onImageSaved(ImageCapture.OutputFileResults r) { try { send(f); } catch (Exception e) { Log.w("Knit", "page", e); String w = e.getMessage() != null && e.getMessage().contains(" ") ? e.getMessage() : "The page did not arrive."; k.say(w); } finally { f.delete(); busy = false; } }
            @Override public void onError(ImageCaptureException e) { busy = false; k.say("The picture was not taken."); } });
    }
    /** Upright, at most twelve million points. */
    private void send(File f) throws Exception { int x = new android.media.ExifInterface(f.getPath()).getAttributeInt(android.media.ExifInterface.TAG_ORIENTATION, 1), o = x == 6 ? 90 : x == 3 ? 180 : x == 8 ? 270 : 0; if (o != 0) { BitmapFactory.Options q = new BitmapFactory.Options(); q.inJustDecodeBounds = true; BitmapFactory.decodeFile(f.getPath(), q); q.inSampleSize = (long) q.outWidth * q.outHeight > 16000000L ? 2 : 1; q.inJustDecodeBounds = false; Bitmap b = BitmapFactory.decodeFile(f.getPath(), q); Matrix m = new Matrix(); m.postRotate(o); b = Bitmap.createBitmap(b, 0, 0, b.getWidth(), b.getHeight(), m, true); try (FileOutputStream w = new FileOutputStream(f)) { b.compress(Bitmap.CompressFormat.JPEG, 94, w); } } Files.now(k, "laptop", Uri.fromFile(f), Knit.o("scan", sid)); runOnUiThread(() -> { pages++; count(); }); }
    @Override public boolean dispatchKeyEvent(KeyEvent e) { int c = e.getKeyCode(); if (c == KeyEvent.KEYCODE_VOLUME_UP || c == KeyEvent.KEYCODE_VOLUME_DOWN) { if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) shoot(); return true; } return super.dispatchKeyEvent(e); }
    @Override protected void onDestroy() { gone = true; Line l = line; if (l != null) l.closeNow(); one.shutdown(); super.onDestroy(); }
}
