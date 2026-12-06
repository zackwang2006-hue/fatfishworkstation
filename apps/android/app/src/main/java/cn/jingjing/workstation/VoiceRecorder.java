package cn.jingjing.workstation;

import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import java.io.File;
import java.io.RandomAccessFile;
import java.util.concurrent.atomic.AtomicBoolean;

/** App-visible, bounded PCM capture. No microphone starts until start() is explicitly called. */
final class VoiceRecorder {
    static final int RATE = 16000, MAX_SECONDS = 60, MAX_SAMPLES = RATE * MAX_SECONDS;
    interface Source { void start() throws Exception; int read(short[] samples) throws Exception; void stop(); void close(); }
    interface Factory { Source create() throws Exception; }
    interface Listener { void progress(int samples); void finished(File wav, int samples, String error); }
    // Instrumentation may supply synthetic PCM; production always uses the native source.
    static Factory sourceFactory = NativeSource::new;
    private final File file;
    private final Listener listener;
    private final AtomicBoolean stopping = new AtomicBoolean(), cancelled = new AtomicBoolean();
    private volatile Source source;
    private volatile boolean active;
    private Thread worker;

    VoiceRecorder(File file, Listener listener) { this.file = file; this.listener = listener; }
    synchronized void start() {
        if (worker != null) throw new IllegalStateException("录音已经开始，请先停止或取消。");
        active = true;
        worker = new Thread(this::capture, "jingjing-voice-capture");
        worker.start();
    }
    boolean active() { return active; }
    void stop() { stopping.set(true); Source current = source; if (current != null) current.stop(); }
    void cancel() { cancelled.set(true); stop(); }
    private void capture() {
        int samples = 0;
        String error = "";
        try {
            if (!file.getParentFile().isDirectory() && !file.getParentFile().mkdirs()) throw new java.io.IOException("无法创建临时录音目录");
            try (RandomAccessFile output = new RandomAccessFile(file, "rw")) {
                output.setLength(0);
                output.write(new byte[44]);
                source = sourceFactory.create();
                if (!stopping.get()) source.start();
                short[] chunk = new short[1600];
                while (!stopping.get() && samples < MAX_SAMPLES) {
                    int count = source.read(chunk);
                    if (stopping.get()) break;
                    if (count < 0) throw new java.io.IOException("录音设备中断或被其他应用占用");
                    if (count == 0) continue;
                    if (count > chunk.length) throw new java.io.IOException("录音设备返回非法样本");
                    count = Math.min(count, MAX_SAMPLES - samples);
                    byte[] bytes = new byte[count * 2];
                    for (int i = 0; i < count; i++) { bytes[i * 2] = (byte) chunk[i]; bytes[i * 2 + 1] = (byte) (chunk[i] >>> 8); }
                    output.write(bytes);
                    samples += count;
                    listener.progress(samples);
                }
                if (!cancelled.get() && samples > 0) { output.seek(0); output.write(header(samples)); output.getFD().sync(); }
            }
        } catch (Exception failure) { if (!cancelled.get()) error = failure instanceof SecurityException ? "麦克风权限已关闭，请允许权限后重新录音。" : "录音未完成，请检查麦克风权限和设备后重试。"; }
        finally {
            Source current = source;
            if (current != null) { try { current.stop(); } catch (RuntimeException ignored) {} try { current.close(); } catch (RuntimeException ignored) {} }
            source = null;
            active = false;
            if (cancelled.get() || !error.isEmpty() || samples == 0) { file.delete(); listener.finished(null, samples, cancelled.get() ? "录音已取消，未上传。" : error.isEmpty() ? "没有录到声音，请重新开始。" : error); }
            else listener.finished(file, samples, "");
        }
    }
    static byte[] header(int samples) {
        java.nio.ByteBuffer bytes = java.nio.ByteBuffer.allocate(44).order(java.nio.ByteOrder.LITTLE_ENDIAN);
        bytes.put(new byte[]{'R','I','F','F'}).putInt(36 + samples * 2).put(new byte[]{'W','A','V','E','f','m','t',' '});
        bytes.putInt(16).putShort((short) 1).putShort((short) 1).putInt(RATE).putInt(RATE * 2).putShort((short) 2).putShort((short) 16);
        bytes.put(new byte[]{'d','a','t','a'}).putInt(samples * 2);
        return bytes.array();
    }
    private static final class NativeSource implements Source {
        private final AudioRecord audio;
        @android.annotation.SuppressLint("MissingPermission") // VoiceActivity checks runtime permission before explicit start.
        NativeSource() {
            int minimum = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            if (minimum <= 0) throw new IllegalStateException("麦克风不支持所需录音格式");
            audio = new AudioRecord.Builder().setAudioSource(MediaRecorder.AudioSource.VOICE_RECOGNITION)
                .setAudioFormat(new AudioFormat.Builder().setSampleRate(RATE).setChannelMask(AudioFormat.CHANNEL_IN_MONO).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
                .setBufferSizeInBytes(Math.max(minimum, 6400)).build();
            if (audio.getState() != AudioRecord.STATE_INITIALIZED) { audio.release(); throw new IllegalStateException("麦克风初始化失败"); }
        }
        public void start() { audio.startRecording(); }
        public int read(short[] samples) { return audio.read(samples, 0, samples.length, AudioRecord.READ_BLOCKING); }
        public void stop() { try { if (audio.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING) audio.stop(); } catch (RuntimeException ignored) {} }
        public void close() { audio.release(); }
    }
}
