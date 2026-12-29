package io.github.knit;

import android.media.AudioTrack;
import android.media.MediaCodec;
import android.media.MediaFormat;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Unpacks sound that came over the internet and plays it. */
final class Opus {
    private final MediaCodec m; private final AudioTrack to; private final MediaCodec.BufferInfo b = new MediaCodec.BufferInfo(); private long time;
    private static ByteBuffer eight(long v) { ByteBuffer x = ByteBuffer.allocate(8).order(ByteOrder.nativeOrder()).putLong(v); x.flip(); return x; }
    Opus(AudioTrack t) throws IOException {
        to = t; MediaFormat f = MediaFormat.createAudioFormat("audio/opus", 48000, 2); ByteBuffer h = ByteBuffer.allocate(19).order(ByteOrder.LITTLE_ENDIAN).put("OpusHead".getBytes()).put((byte) 1).put((byte) 2).putShort((short) 312).putInt(48000).putShort((short) 0).put((byte) 0); h.flip(); f.setByteBuffer("csd-0", h); f.setByteBuffer("csd-1", eight(6500000)); f.setByteBuffer("csd-2", eight(80000000));
        m = MediaCodec.createDecoderByType("audio/opus"); m.configure(f, null, null, 0); m.start();
    }
    void play(byte[] d) {
        int i = m.dequeueInputBuffer(20000); if (i >= 0) { m.getInputBuffer(i).put(d); m.queueInputBuffer(i, 0, d.length, time, 0); time += 20000; } int o;
        while ((o = m.dequeueOutputBuffer(b, 0)) != MediaCodec.INFO_TRY_AGAIN_LATER) if (o >= 0) { ByteBuffer x = m.getOutputBuffer(o); x.position(b.offset); x.limit(b.offset + b.size); to.write(x, b.size, AudioTrack.WRITE_NON_BLOCKING); m.releaseOutputBuffer(o, false); }
    }
    void close() { try { m.stop(); } catch (IllegalStateException e) { /* it had failed */ } m.release(); }
}
