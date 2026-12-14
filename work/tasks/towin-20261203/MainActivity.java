package ru.elish.towin;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.lang.ref.WeakReference;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public class MainActivity extends Activity {
    private static final String[] SU_PATHS = {
        "su", "/debug_ramdisk/su", "/sbin/su", "/system/xbin/su"
    };
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static final String WAITING = "Ожидаю разрешение Magisk и ответ Android…";
    private static WeakReference<MainActivity> visibleActivity = new WeakReference<>(null);
    private static boolean rebootInProgress;
    private static String lastStatus = "";

    private Button rebootButton;
    private TextView status;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(24), dp(24), dp(24), dp(24));

        addText(content, "Загрузка Windows", 28, 0).setAccessibilityHeading(true);
        addText(content,
                "Подключите планшет по USB и запустите на ПК boot-windows.ps1. "
                + "Дождитесь сообщения WAITING_FOR_FASTBOOT и нажмите кнопку ниже.", 16, 12);

        rebootButton = new Button(this);
        rebootButton.setText("Перейти в Fastboot");
        LinearLayout.LayoutParams buttonLayout =
                new LinearLayout.LayoutParams(-1, -2);
        buttonLayout.topMargin = dp(20);
        content.addView(rebootButton, buttonLayout);
        status = addText(content, "", 16, 12);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        rebootButton.setOnClickListener(view -> new AlertDialog.Builder(this)
                .setTitle("Перезагрузить планшет?")
                .setMessage("Сохраните работу в Android. Windows запустит скрипт на ПК, "
                        + "когда планшет перейдёт в Fastboot.")
                .setNegativeButton("Отмена", null)
                .setPositiveButton("Перезагрузить", (dialog, action) -> requestFastboot())
                .show());

        ScrollView screen = new ScrollView(this);
        screen.addView(content);
        setContentView(screen);
    }

    @Override
    protected void onStart() {
        super.onStart();
        visibleActivity = new WeakReference<>(this);
        showStatus();
    }

    @Override
    protected void onStop() {
        if (visibleActivity.get() == this) {
            visibleActivity.clear();
        }
        super.onStop();
    }

    private void showStatus() {
        status.setText(lastStatus);
        rebootButton.setEnabled(!rebootInProgress);
    }

    private TextView addText(LinearLayout content, String text, int size, int topMargin) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(size);
        LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(-1, -2);
        layout.topMargin = dp(topMargin);
        content.addView(view, layout);
        return view;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void requestFastboot() {
        if (rebootInProgress) {
            return;
        }
        rebootInProgress = true;
        lastStatus = WAITING;
        showStatus();
        Context app = getApplicationContext();
        new Thread(() -> {
            String result;
            try {
                result = runReboot(app);
            } catch (IOException error) {
                result = "Не удалось запустить команду. Проверьте доступность Magisk.";
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                result = "Ожидание прервано. Проверьте экран планшета.";
            }
            String message = result;
            MAIN.post(() -> {
                rebootInProgress = false;
                lastStatus = message;
                MainActivity activity = visibleActivity.get();
                if (activity != null) {
                    activity.showStatus();
                }
            });
        }, "elish-fastboot").start();
    }

    private static String runReboot(Context app) throws IOException, InterruptedException {
        String command;
        try (InputStream script = app.getAssets().open("reboot-to-fastboot.sh")) {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            byte[] buffer = new byte[1024];
            int count;
            while ((count = script.read(buffer)) != -1) {
                bytes.write(buffer, 0, count);
            }
            command = new String(bytes.toByteArray(), StandardCharsets.UTF_8);
        }
        File log = File.createTempFile("fastboot-", ".log", app.getCacheDir());
        Process process = null;
        try {
            process = startSu(command, log);
            process.getOutputStream().close();
            boolean exited = process.waitFor(45, TimeUnit.SECONDS);
            String output;
            try (FileInputStream stream = new FileInputStream(log)) {
                byte[] buffer = new byte[2048];
                int count = stream.read(buffer);
                output = count < 0 ? "" : new String(buffer, 0, count, StandardCharsets.UTF_8);
            }
            return describeResult(exited, exited ? process.exitValue() : -1, output);
        } finally {
            if (process != null && process.isAlive()) {
                process.destroyForcibly();
            }
            log.delete();
        }
    }

    private static Process startSu(String command, File log) throws IOException {
        IOException lastError = null;
        for (String executable : SU_PATHS) {
            try {
                return new ProcessBuilder(executable, "-c", command)
                        .redirectErrorStream(true)
                        .redirectOutput(log)
                        .start();
            } catch (IOException error) {
                lastError = error;
            }
        }
        throw new IOException("su unavailable", lastError);
    }

    private static String describeResult(boolean exited, int code, String output) {
        if (output.startsWith("REBOOT_REQUEST\n") || output.contains("\nREBOOT_REQUEST\n")) {
            if (exited && (code != 0 || output.contains("Failed to reboot"))) {
                return "Android не подтвердил перезагрузку. Проверьте экран планшета.";
            }
            return "Запрос передан Android. Подтверждение Fastboot появится на ПК.";
        }
        if (code == 21) {
            return "Устройство не совпадает с настроенным elish. Перезагрузка отменена.";
        }
        if (!exited) {
            return "Ответ Magisk не получен. Проверьте запрос суперпользователя.";
        }
        return "Доступ суперпользователя не получен. Проверьте разрешение в Magisk.";
    }
}
