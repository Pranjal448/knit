package io.github.knit;

import android.content.Context;
import android.content.pm.PackageManager;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.hardware.input.InputManager;
import android.media.AudioDeviceCallback;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.os.Build;
import android.util.Log;
import android.view.InputDevice;
import java.util.LinkedHashMap;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** What this device can lend to the others and take from them, kept up to date while things are plugged in and pulled out. */
final class Ports {
    private static volatile JSONArray now; private static boolean watching; private static volatile String told = "";
    /** Sound parts by the name of their port. */
    private static final Map<String, Integer> SOUND = new LinkedHashMap<>();
    static JSONArray list(Context c) { JSONArray a = now; if (a == null) { watch(c.getApplicationContext()); a = now = look(c.getApplicationContext()); } return a; }
    /** Looks again; the others hear of it only if something is different. */
    static void changed(Context c) { Knit k = Knit.of(c); k.work.execute(() -> { JSONArray a = look(c.getApplicationContext()); String s = a.toString(); now = a; if (!s.equals(told)) { told = s; k.state(); } }); }
    private static synchronized void watch(Context c) {
        if (watching) return; watching = true; Knit k = Knit.of(c); c.getSystemService(AudioManager.class).registerAudioDeviceCallback(new AudioDeviceCallback() { @Override public void onAudioDevicesAdded(AudioDeviceInfo[] a) { changed(c); } @Override public void onAudioDevicesRemoved(AudioDeviceInfo[] a) { changed(c); } }, k.main);
        c.getSystemService(CameraManager.class).registerAvailabilityCallback(new CameraManager.AvailabilityCallback() { @Override public void onCameraAvailable(String id) { changed(c); } @Override public void onCameraUnavailable(String id) { } }, k.main);
        c.getSystemService(InputManager.class).registerInputDeviceListener(new InputManager.InputDeviceListener() { @Override public void onInputDeviceAdded(int i) { changed(c); } @Override public void onInputDeviceRemoved(int i) { changed(c); } @Override public void onInputDeviceChanged(int i) { changed(c); } }, k.main);
    }
    private static JSONObject port(String id, String kind, String name, boolean main) { return Knit.o("id", id, "kind", kind, "name", name, "main", main); }
    private static JSONArray look(Context c) {
        JSONArray a = new JSONArray(); PackageManager pm = c.getPackageManager(); AudioManager m = c.getSystemService(AudioManager.class); Map<String, Integer> sound = new LinkedHashMap<>();
        for (AudioDeviceInfo d : m.getDevices(AudioManager.GET_DEVICES_INPUTS)) { String n = d.getType() == AudioDeviceInfo.TYPE_BUILTIN_MIC ? "Built-in microphone" : outer(d, "microphone"); if (n == null || d.getType() == AudioDeviceInfo.TYPE_BLUETOOTH_SCO && Build.VERSION.SDK_INT < 31) continue; String id = "mic:" + d.getType() + (d.getType() == AudioDeviceInfo.TYPE_BUILTIN_MIC ? "" : ":" + d.getProductName()); if (sound.putIfAbsent(id, d.getId()) == null) a.put(port(id, "mic", n, d.getType() == AudioDeviceInfo.TYPE_BUILTIN_MIC)); }
        if (Build.VERSION.SDK_INT >= 29) a.put(port("sound", "sound", "What it plays, there too", true));
        try { CameraManager cm = c.getSystemService(CameraManager.class); int back = 0, front = 0, more = 0; for (String s : cm.getCameraIdList()) { Integer f = cm.getCameraCharacteristics(s).get(CameraCharacteristics.LENS_FACING); String n = f != null && f == CameraCharacteristics.LENS_FACING_BACK ? "Back camera" + (back++ > 0 ? " " + back : "") : f != null && f == CameraCharacteristics.LENS_FACING_FRONT ? "Front camera" + (front++ > 0 ? " " + front : "") : "Plugged-in camera" + (more++ > 0 ? " " + more : ""); a.put(port("cam:" + s, "cam", n, a.length() == 0)); } } catch (Exception e) { Log.w("Knit", "cameras", e); }
        a.put(port("screen", "screen", "Its screen", true)); if (pm.hasSystemFeature(PackageManager.FEATURE_TOUCHSCREEN)) a.put(port("touch", "mouse", "Its glass as a touchpad", false));
        for (int i : InputDevice.getDeviceIds()) { InputDevice d = InputDevice.getDevice(i); if (d == null || d.isVirtual() || Build.VERSION.SDK_INT >= 29 && !d.isExternal()) continue; String k = kind(d); if (k != null) a.put(port(k + ":" + d.getDescriptor(), k, d.getName(), false)); }
        boolean first = true; for (AudioDeviceInfo d : m.getDevices(AudioManager.GET_DEVICES_OUTPUTS)) { String n = d.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER ? "Loudspeaker" : d.getType() == AudioDeviceInfo.TYPE_BLUETOOTH_SCO ? null : outer(d, "headphones"); if (n == null) continue; String id = "speaker:" + d.getType() + (d.getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER ? "" : ":" + d.getProductName()); if (sound.putIfAbsent(id, d.getId()) == null) { a.put(port(id, "speaker", n, first)); first = false; } }
        a.put(port("show", "show", "screen", true)); if (Hands.on() != null) a.put(port("hands", "hands", "touch and keyboard", true)); synchronized (SOUND) { SOUND.clear(); SOUND.putAll(sound); } return a;
    }
    /** The name of something that was plugged in, or null for parts that nobody would call a device. */
    private static String outer(AudioDeviceInfo d, String what) {
        CharSequence p = d.getProductName(); String n = p == null || p.toString().equals(Build.MODEL) || p.toString().trim().isEmpty() ? "" : p.toString().trim(); switch (d.getType()) {
            case AudioDeviceInfo.TYPE_WIRED_HEADSET: return "Wired headset"; case AudioDeviceInfo.TYPE_WIRED_HEADPHONES: return "Wired headphones"; case AudioDeviceInfo.TYPE_USB_DEVICE: case AudioDeviceInfo.TYPE_USB_HEADSET: case AudioDeviceInfo.TYPE_USB_ACCESSORY: return n.isEmpty() ? "USB " + what : n; case AudioDeviceInfo.TYPE_BLUETOOTH_A2DP: case AudioDeviceInfo.TYPE_BLUETOOTH_SCO: return n.isEmpty() ? "Bluetooth " + what : n; case AudioDeviceInfo.TYPE_HDMI: case AudioDeviceInfo.TYPE_HDMI_ARC: return "HDMI"; case AudioDeviceInfo.TYPE_AUX_LINE: case AudioDeviceInfo.TYPE_LINE_ANALOG: case AudioDeviceInfo.TYPE_DOCK: return "Line"; case 26: case 27: case 30: return n.isEmpty() ? "Bluetooth " + what : n; default: return null; }
    }
    static String kind(InputDevice d) { int s = d.getSources(); if ((s & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD || (s & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK) return "pad"; if ((s & InputDevice.SOURCE_MOUSE) == InputDevice.SOURCE_MOUSE || (s & InputDevice.SOURCE_MOUSE_RELATIVE) == InputDevice.SOURCE_MOUSE_RELATIVE) return "mouse"; /* the second while it is lent */ return (s & InputDevice.SOURCE_KEYBOARD) == InputDevice.SOURCE_KEYBOARD && d.getKeyboardType() == InputDevice.KEYBOARD_TYPE_ALPHABETIC ? "keys" : null; }
    static AudioDeviceInfo sound(Context c, String port, boolean in) { Integer id; synchronized (SOUND) { id = SOUND.get(port); } if (id != null) for (AudioDeviceInfo d : c.getSystemService(AudioManager.class).getDevices(in ? AudioManager.GET_DEVICES_INPUTS : AudioManager.GET_DEVICES_OUTPUTS)) if (d.getId() == id) return d; return null; }
    static JSONObject find(Context c, String id) { JSONArray a = list(c); for (int i = 0; i < a.length(); i++) if (id.equals(a.optJSONObject(i).optString("id"))) return a.optJSONObject(i); return null; }

    // the owner's yes
    private static final Map<String, Long> asked = new java.util.concurrent.ConcurrentHashMap<>();
    /** What was plugged on this very device needs no second question. */
    static void mine(String port) { asked.put(port, android.os.SystemClock.elapsedRealtime()); }
    static boolean allowed(Context c, String kind, String port) { Long t = asked.get(port); return t != null && android.os.SystemClock.elapsedRealtime() - t < 60000 || Knit.of(c).p.getBoolean("lend-" + kind, false); }
    static void put(JSONObject o, String k, Object v) { try { o.put(k, v); } catch (JSONException e) { throw new IllegalArgumentException(e); } }
}
