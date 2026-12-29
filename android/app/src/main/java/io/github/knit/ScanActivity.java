package io.github.knit;

import android.Manifest;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.widget.FrameLayout;
import android.widget.TextView;
import androidx.activity.ComponentActivity;
import androidx.camera.core.CameraSelector;
import androidx.camera.core.ImageAnalysis;
import androidx.camera.core.ImageProxy;
import androidx.camera.core.Preview;
import androidx.camera.core.resolutionselector.ResolutionSelector;
import androidx.camera.core.resolutionselector.ResolutionStrategy;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.camera.view.PreviewView;
import java.nio.ByteBuffer;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Reads the pairing code on the laptop's screen. */
public final class ScanActivity extends ComponentActivity {
    private PreviewView view; private TextView hint, allow; private final ExecutorService look = Executors.newSingleThreadExecutor(); private volatile boolean done; private boolean asked; private int turn;
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); Ui ui = new Ui(this); FrameLayout all = new FrameLayout(this); all.setBackgroundColor(0xFF000000); view = new PreviewView(this); view.setImplementationMode(PreviewView.ImplementationMode.COMPATIBLE); all.addView(view, -1, -1); FrameLayout over = new FrameLayout(this); all.addView(over, -1, -1); hint = ui.text("Point at the code on the laptop", 17, 0xFFFFFFFF, true); hint.setGravity(Gravity.CENTER); hint.setShadowLayer(8, 0, 1, 0xCC000000); hint.setPadding(ui.dp(60), ui.dp(24), ui.dp(60), 0); over.addView(hint, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP)); over.addView(ui.button(R.drawable.i_back, "Back", 0xFFFFFFFF, this::finish), new FrameLayout.LayoutParams(ui.dp(56), ui.dp(56), Gravity.TOP | Gravity.START)); allow = ui.pill("Allow the camera", 0xFFFFFFFF, 0xFF16337F, this::permit); allow.setVisibility(android.view.View.GONE); over.addView(allow, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER)); setContentView(all); over.setFitsSystemWindows(true);
        if (Streams.may(this, Manifest.permission.CAMERA)) start(); else permit();
    }
    private void permit() { if (asked && !shouldShowRequestPermissionRationale(Manifest.permission.CAMERA)) { startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()))); return; } asked = true; requestPermissions(new String[] {Manifest.permission.CAMERA}, 1); }
    @Override public void onRequestPermissionsResult(int n, String[] p, int[] r) { super.onRequestPermissionsResult(n, p, r); if (Streams.may(this, Manifest.permission.CAMERA)) start(); else { hint.setText("The camera is needed for the code. You can also type the address instead."); allow.setVisibility(android.view.View.VISIBLE); } }
    private void start() {
        allow.setVisibility(android.view.View.GONE); var f = ProcessCameraProvider.getInstance(this); f.addListener(() -> { try { if (isDestroyed()) return; ProcessCameraProvider c = f.get(); Preview p = new Preview.Builder().build(); p.setSurfaceProvider(view.getSurfaceProvider()); ImageAnalysis a = new ImageAnalysis.Builder().setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).setResolutionSelector(new ResolutionSelector.Builder().setResolutionStrategy(new ResolutionStrategy(new android.util.Size(1280, 720), ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER)).build()).build(); a.setAnalyzer(look, this::see); c.unbindAll(); c.bindToLifecycle(this, c.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA) ? CameraSelector.DEFAULT_BACK_CAMERA : CameraSelector.DEFAULT_FRONT_CAMERA, p, a); } catch (Exception e) { hint.setText("The camera does not start. Type the address instead."); } }, getMainExecutor());
    }
    private void see(ImageProxy x) {
        try (x) { if (done) return; ImageProxy.PlaneProxy p = x.getPlanes()[0]; ByteBuffer b = p.getBuffer(); int w = x.getWidth(), h = x.getHeight(), s = p.getRowStride(); byte[] d = new byte[w * h]; for (int y = 0; y < h; y++) { b.position(y * s); b.get(d, y * w, Math.min(w, b.remaining())); } Read.Hit f = Read.live(new Read.Grey(d, w, h), turn++); if (f == null) return; if (Knit.read(f.text) == null) { runOnUiThread(() -> hint.setText("That is another code. In Knit on the laptop, press \"Add a device\".")); return; } done = true; runOnUiThread(() -> { setResult(RESULT_OK, new Intent().putExtra("code", f.text)); finish(); }); } catch (RuntimeException e) { android.util.Log.w("Knit", "picture skipped", e); }
    }
    @Override protected void onDestroy() { look.shutdown(); super.onDestroy(); }
}
