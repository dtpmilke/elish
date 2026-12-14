package ru.elish.towin;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

public class MainActivity extends Activity {
    // Вся запись идёт только в BOOT_B и в файлы ниже.
    static final String SERIAL = "ELISH_SERIAL";
    static final String DEVICE = "elish";
    static final String BOOT_B = "/dev/block/by-name/boot_b";
    static final String BOOTCTL = "/data/adb/magisk/bootctl";
    static final String IMG_SHA1 = "3c130a934412797780af0cec9875b6fa1b852672";
    static final long IMG_SIZE = 1998848L;
    static final String TMP_IMG = "/data/local/tmp/elish-uefi.img";
    static final String DIR = "/sdcard/elish";
    static final String BAK = DIR + "/boot_b.orig.img";
    static final String BAK_SHA = DIR + "/boot_b.orig.img.sha1";
    static final String LOGF = DIR + "/towin.log";

    TextView status, logView;
    ScrollView scroll;
    Button bGo, bBack, bRef;
    final Handler ui = new Handler(Looper.getMainLooper());
    final StringBuilder pending = new StringBuilder();
    volatile boolean busy = false;

    static class T implements Runnable, View.OnClickListener, android.content.DialogInterface.OnClickListener {
        final MainActivity a; final int op, k; final String s; final boolean red;
        T(MainActivity a, int op, int k, String s, boolean red) {
            this.a = a; this.op = op; this.k = k; this.s = s; this.red = red;
        }
        public void run() {
            if (op == 0) a.runJob(k);
            else if (op == 1) { a.logView.append(s + "\n"); a.scroll.fullScroll(View.FOCUS_DOWN); }
            else if (op == 2) { a.status.setText(s); a.status.setTextColor(red ? Color.RED : Color.DKGRAY); }
        }
        public void onClick(View v) { a.clicked(k); }
        public void onClick(android.content.DialogInterface d, int w) { a.startJob(k); }
    }

    static class R { int rc = -1; String out = ""; }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(24, 48, 24, 24);
        status = new TextView(this);
        status.setTextSize(15);
        status.setTypeface(Typeface.DEFAULT_BOLD);
        root.addView(status);
        bGo = new Button(this); bGo.setText("Загрузить Windows");
        bBack = new Button(this); bBack.setText("Вернуть слот b Android");
        bRef = new Button(this); bRef.setText("Обновить статус");
        root.addView(bGo); root.addView(bBack); root.addView(bRef);
        scroll = new ScrollView(this);
        logView = new TextView(this);
        logView.setTextSize(11);
        logView.setTypeface(Typeface.MONOSPACE);
        logView.setTextIsSelectable(true);
        scroll.addView(logView);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1f));
        setContentView(root);

        bGo.setOnClickListener(new T(this, 10, 1, null, false));
        bBack.setOnClickListener(new T(this, 10, 2, null, false));
        bRef.setOnClickListener(new T(this, 10, 3, null, false));
        startJob(3);
    }

    void clicked(int kind) {
        if (kind == 1) confirm("Записать UEFI в boot_b, сделать слот b активным и перезагрузить в Windows?", 1);
        else if (kind == 2) confirm("Восстановить boot_b из бэкапа и сделать активным слот a (0)?", 2);
        else startJob(3);
    }

    void confirm(String msg, int kind) {
        new AlertDialog.Builder(this).setTitle("Подтверждение").setMessage(msg)
            .setPositiveButton("Да", new T(this, 11, kind, null, false))
            .setNegativeButton("Нет", null).show();
    }

    void startJob(int kind) {
        if (busy) { log("Занято, дождитесь окончания операции."); return; }
        busy = true;
        new Thread(new T(this, 0, kind, null, false)).start();
    }

    void runJob(int kind) {
        try {
            if (kind == 1) doBoot(); else if (kind == 2) doRestore(); else refresh();
        } catch (Throwable t) {
            log("ИСКЛЮЧЕНИЕ: " + t);
        } finally {
            flushLog();
            busy = false;
        }
    }

    // ---------- лог ----------
    void log(final String s) {
        String ts = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date());
        final String line = ts + " " + s;
        synchronized (pending) { pending.append(line).append("\n"); }
        ui.post(new T(this, 1, 0, line, false));
    }

    void flushLog() {
        String data;
        synchronized (pending) { data = pending.toString(); pending.setLength(0); }
        if (data.length() == 0) return;
        try {
            File f = new File(getCacheDir(), "pending.log");
            FileOutputStream o = new FileOutputStream(f);
            o.write(data.getBytes("UTF-8")); o.close();
            su0("mkdir -p " + DIR + " && cat " + f.getAbsolutePath() + " >> " + LOGF);
        } catch (Throwable t) { /* лог на диск не критичен */ }
    }

    void setStatus(final String s, final boolean red) {
        ui.post(new T(this, 2, 0, s, red));
    }

    // ---------- root ----------
    // Magisk не всегда монтирует su в /system/bin (так было после тёплой перезагрузки из Windows),
    // но /debug_ramdisk/su при этом работает — пробуем по очереди.
    static final String[] SU_PATHS = { "su", "/debug_ramdisk/su", "/sbin/su", "/system/xbin/su" };
    Process startSu() throws java.io.IOException {
        java.io.IOException last = null;
        for (int i = 0; i < SU_PATHS.length; i++) {
            // stderr вместе с stdout: так в лог попадает ответ самого su (отказ Magisk и т.п.)
            try { return new ProcessBuilder(SU_PATHS[i]).redirectErrorStream(true).start(); }
            catch (java.io.IOException e) { last = e; }
        }
        throw last;
    }

    R su0(String cmd) {
        R r = new R();
        try {
            Process p = startSu();
            OutputStream os = p.getOutputStream();
            os.write(("{ " + cmd + " ; } 2>&1\necho RC=$?\nexit\n").getBytes("UTF-8"));
            os.flush(); os.close();
            BufferedReader br = new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"));
            StringBuilder sb = new StringBuilder();
            String l; int rc = -1;
            while ((l = br.readLine()) != null) {
                if (l.startsWith("RC=")) { try { rc = Integer.parseInt(l.substring(3).trim()); } catch (Exception e) {} }
                else sb.append(l).append("\n");
            }
            p.waitFor();
            r.rc = rc; r.out = sb.toString().trim();
        } catch (Throwable t) { r.rc = -1; r.out = "su error: " + t; }
        return r;
    }

    R su(String cmd) {
        log("$ " + cmd);
        R r = su0(cmd);
        String o = r.out;
        if (o.length() > 600) o = o.substring(0, 600) + "...";
        if (o.length() > 0) log(o);
        log("RC=" + r.rc);
        return r;
    }

    static String sha(String out) {
        for (String t : out.split("\\s+")) if (t.matches("[0-9a-f]{40}")) return t;
        return "";
    }

    static int num(String out) {
        for (String t : out.split("\\s+")) if (t.matches("[0-9]+")) return Integer.parseInt(t);
        return -1;
    }

    static long le(byte[] b, int o, int n) { long v = 0; for (int i = n - 1; i >= 0; i--) v = (v << 8) | (b[o + i] & 0xffL); return v; }

    // Активный слот (0=a, 1=b) по биту 50 атрибутов GPT, или -1 если не удалось.
    // get-active-boot-slot на этом планшете не работает (HAL boot@1.1, команде нужен 1.2),
    // поэтому читаем GPT напрямую: активный раздел слота помечен битом 50 (Qualcomm A/B).
    int activeSlot() {
        try {
            R lr = su0("readlink -f " + BOOT_B);
            String bp = lr.out.trim();
            if (lr.rc != 0 || bp.length() == 0) return -1;
            String disk = bp.replaceAll("[0-9]+$", "");                 // /dev/block/sde37 -> /dev/block/sde
            R d = su0("dd if=" + disk + " bs=4096 count=6 2>/dev/null | base64");
            if (d.rc != 0) return -1;
            byte[] g = android.util.Base64.decode(d.out.replaceAll("\\s", ""), android.util.Base64.DEFAULT);
            int sec = 4096, hdr = sec;
            if (g.length < hdr + 92 || g[hdr] != 'E' || g[hdr+1] != 'F' || g[hdr+2] != 'I' || g[hdr+3] != ' ') return -1;
            int base = (int)(le(g, hdr + 72, 8) * sec);                 // partition entries LBA
            int num = (int) le(g, hdr + 80, 4), esz = (int) le(g, hdr + 84, 4);
            int aBit = -1, bBit = -1;
            for (int i = 0; i < num; i++) {
                int off = base + i * esz;
                if (off + 128 > g.length) break;
                String name = new String(g, off + 56, 72, "UTF-16LE").replace("\0", "").trim();
                if (name.equals("boot_a")) aBit = (g[off + 54] >> 2) & 1;   // байт 6 атрибутов, бит 2 = бит 50
                else if (name.equals("boot_b")) bBit = (g[off + 54] >> 2) & 1;
            }
            if (bBit == 1 && aBit == 0) return 1;
            if (aBit == 1 && bBit == 0) return 0;
            return -1;
        } catch (Throwable t) { return -1; }
    }

    // ---------- проверки ----------
    String preflight() {
        R r = su("getprop ro.serialno");
        if (r.rc != 0 || !r.out.trim().equals(SERIAL)) return "serialno не " + SERIAL;
        r = su("getprop ro.product.device");
        if (r.rc != 0 || !r.out.trim().equals(DEVICE)) return "ro.product.device не " + DEVICE;
        r = su("id");
        if (r.rc != 0 || !r.out.contains("uid=0")) return "нет root (uid=0)";
        r = su("test -x " + BOOTCTL);
        if (r.rc != 0) return "нет " + BOOTCTL;
        r = su(BOOTCTL + " get-current-slot");
        if (r.rc != 0 || num(r.out) != 0) return "текущий слот не 0 (a): '" + r.out + "'";
        return null;
    }

    // Первый вызов su — это и есть запрос прав: Magisk показывает окно «Предоставить / Отказать».
    boolean requestRoot() {
        log("Запрос root у Magisk (если появится окно — нажмите «Предоставить»)...");
        R r = su("id");
        if (r.rc == 0 && r.out.contains("uid=0")) { log("root есть"); return true; }
        setStatus("Нет root. Нажмите «Предоставить» в окне Magisk или включите «elish -> Windows»"
            + " в Magisk → Суперпользователь, затем «Обновить статус».", true);
        return false;
    }

    void refresh() {
        log("--- обновление статуса ---");
        if (!requestRoot()) return;
        R c = su(BOOTCTL + " get-current-slot");
        int cur = num(c.out), act = activeSlot();
        log("активный слот (по GPT bit50): " + act);
        String ours;
        R h = su("head -c " + IMG_SIZE + " " + BOOT_B + " | sha1sum");
        if (h.rc != 0) ours = "не удалось прочитать";
        else ours = sha(h.out).equals(IMG_SHA1) ? "да" : "нет";
        R bk = su("test -f " + BAK + " && test -f " + BAK_SHA);
        String s = "Текущий слот: " + cur + "   Активный слот: " + (act < 0 ? "?" : act)
            + "\nUEFI в boot_b: " + ours + "\nБэкап boot_b: " + (bk.rc == 0 ? "есть" : "нет");
        boolean red = false;
        if (act == 1 && cur == 0) {
            s += "\nВНИМАНИЕ: активен слот b, а загружен a (ABL откатил слот или b включили вручную)!";
            red = true;
        }
        setStatus(s, red);
    }

    // ---------- загрузка в Windows ----------
    void doBoot() {
        log("=== Загрузить Windows ===");
        String e = preflight();
        if (e != null) { fail(e); return; }

        File cp = new File(getCacheDir(), "uefi.img");
        try {
            InputStream in = getAssets().open("uefi.img");
            FileOutputStream o = new FileOutputStream(cp);
            byte[] buf = new byte[65536]; int n;
            while ((n = in.read(buf)) > 0) o.write(buf, 0, n);
            o.close(); in.close();
        } catch (Throwable t) { fail("не удалось распаковать asset: " + t); return; }
        R r = su("cp " + cp.getAbsolutePath() + " " + TMP_IMG + " && chmod 644 " + TMP_IMG);
        if (r.rc != 0) { fail("cp образа"); return; }
        r = su("sha1sum " + TMP_IMG);
        if (r.rc != 0 || !sha(r.out).equals(IMG_SHA1)) { fail("sha1 образа в /data/local/tmp не совпал"); return; }

        if (bootbMatches()) {
            log("boot_b уже содержит наш UEFI, запись пропущена.");
        } else {
            r = su("mkdir -p " + DIR);
            if (r.rc != 0) { fail("mkdir " + DIR); return; }
            r = su("test -f " + BAK + " && test -f " + BAK_SHA);
            if (r.rc == 0) {
                log("Бэкап уже есть, не перезаписываем.");
            } else {
                r = su("dd if=" + BOOT_B + " of=" + BAK + " bs=4M");
                if (r.rc != 0) { su("rm -f " + BAK); fail("бэкап dd не удался"); return; }
                R sp = su("sha1sum " + BOOT_B);
                R sf = su("sha1sum " + BAK);
                String hp = sha(sp.out), hf = sha(sf.out);
                if (sp.rc != 0 || sf.rc != 0 || hp.length() != 40 || !hp.equals(hf)) {
                    su("rm -f " + BAK);
                    fail("sha1 бэкапа не совпал с разделом"); return;
                }
                r = su("echo " + hp + " > " + BAK_SHA);
                if (r.rc != 0) { su("rm -f " + BAK + " " + BAK_SHA); fail("запись .sha1"); return; }
                log("Бэкап готов: " + hp);
            }
            r = su("dd if=" + TMP_IMG + " of=" + BOOT_B + " bs=4M conv=fsync");
            su("sync");
            if (r.rc != 0 || !bootbMatches()) {
                log("Запись/проверка не удалась - восстанавливаю boot_b из бэкапа.");
                String re = restoreFromBackup();
                fail("запись в boot_b не удалась" + (re == null ? "; boot_b восстановлен из бэкапа" : "; ВОССТАНОВЛЕНИЕ НЕ УДАЛОСЬ: " + re));
                return;
            }
            log("Запись и проверка обратным чтением: OK");
        }

        r = su(BOOTCTL + " set-active-boot-slot 1");
        int act = activeSlot();
        log("активный слот после set 1 (GPT bit50): " + act);
        if (r.rc != 0 || act != 1) {
            su(BOOTCTL + " set-active-boot-slot 0");
            fail("не удалось сделать слот b активным (GPT bit50=" + act + "); возвращён слот 0"); return;
        }
        setStatus("Слот b активен. Перезагрузка в Windows через 3 с...", false);
        log("Перезагрузка через 3 с");
        flushLog();
        try { Thread.sleep(3000); } catch (InterruptedException ie) {}
        r = su("svc power reboot");
        if (r.rc != 0) { flushLog(); su("reboot"); }
    }

    boolean bootbMatches() {
        R h = su("head -c " + IMG_SIZE + " " + BOOT_B + " | sha1sum");
        return h.rc == 0 && sha(h.out).equals(IMG_SHA1);
    }

    // null = успех, иначе текст ошибки
    String restoreFromBackup() {
        R r = su("test -f " + BAK + " && test -f " + BAK_SHA);
        if (r.rc != 0) return "нет бэкапа";
        R sh = su("cat " + BAK_SHA);
        String want = sha(sh.out);
        if (sh.rc != 0 || want.length() != 40) return "некорректный .sha1";
        R sf = su("sha1sum " + BAK);
        if (sf.rc != 0 || !sha(sf.out).equals(want)) return "sha1 бэкапа не совпал с .sha1";
        r = su("dd if=" + BAK + " of=" + BOOT_B + " bs=4M conv=fsync");
        if (r.rc != 0) return "dd бэкапа не удался";
        su("sync");
        R sp = su("sha1sum " + BOOT_B);
        if (sp.rc != 0 || !sha(sp.out).equals(want)) return "sha1 раздела после восстановления не совпал";
        return null;
    }

    void doRestore() {
        log("=== Вернуть слот b Android ===");
        String e = preflight();
        if (e != null) { fail(e); return; }
        String re = restoreFromBackup();
        if (re != null) { fail(re); return; }
        R r = su(BOOTCTL + " set-active-boot-slot 0");
        int act = activeSlot();
        if (r.rc != 0 || act != 0) { fail("не удалось установить активным слот 0 (GPT bit50=" + act + ")"); return; }
        log("Готово: boot_b восстановлен, активен слот 0.");
        refresh();
    }

    void fail(String msg) {
        log("ОШИБКА: " + msg);
        setStatus("ОШИБКА: " + msg, true);
    }
}
