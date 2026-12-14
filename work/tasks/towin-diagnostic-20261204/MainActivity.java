package ru.elish.slotdiag;

import android.app.Activity;
import android.os.Bundle;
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
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class MainActivity extends Activity {
    private static final String INFO = "Диагностика загрузки Windows. Результаты доступны для копирования.";
    private static final int LOG_LIMIT = 8192;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        int padding = Math.round(24 * getResources().getDisplayMetrics().density);
        panel.setPadding(padding, padding, padding, padding);

        TextView title = new TextView(this);
        title.setText("Диагностика слотов elish");
        title.setTextSize(24);
        title.setAccessibilityHeading(true);
        panel.addView(title);

        Button read = new Button(this);
        read.setText("Прочитать состояние через Magisk");
        panel.addView(read);

        Button image = new Button(this);
        image.setText("Сверить образ Windows в слоте B");
        panel.addView(image);

        TextView report = new TextView(this);
        report.setTextIsSelectable(true);
        report.setText(INFO);
        report.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        panel.addView(report);

        ScrollView scroll = new ScrollView(this);
        scroll.addView(panel);
        setContentView(scroll);

        read.setOnClickListener(view -> runProbe(false, read, image, report));
        image.setOnClickListener(view -> runProbe(true, read, image, report));
    }

    private void runProbe(boolean compareImage, Button read, Button image, TextView report) {
        read.setEnabled(false);
        image.setEnabled(false);
        report.setText(compareImage ? "Ожидание Magisk и чтение образа из слота B…"
                : "Ожидание Magisk и Boot Control HAL…");
        new Thread(() -> {
            String result = inspect(compareImage);
            runOnUiThread(() -> {
                if (!isDestroyed()) {
                    report.setText(result);
                    read.setEnabled(true);
                    image.setEnabled(true);
                }
            });
        }, "elish-slot-diagnostics").start();
    }

    private String inspect(boolean compareImage) {
        Process child = null;
        File log = null;
        try {
            String command;
            try (InputStream script = getAssets().open("read-slots.sh")) {
                command = readText(script, LOG_LIMIT);
            }
            if (compareImage) {
                command = "set -- image\n" + command;
            }
            log = File.createTempFile("slots-", ".log", getCacheDir());
            child = new ProcessBuilder("su", "-c", command)
                    .redirectErrorStream(true)
                    .redirectOutput(log)
                    .start();
            child.getOutputStream().close();
            boolean exited = child.waitFor(25, TimeUnit.SECONDS);
            try (InputStream stream = new FileInputStream(log)) {
                String status = exited ? statusForExitCode(child.exitValue(), compareImage)
                        : "Время ожидания истекло. Ниже доступная часть отчёта.";
                return status + "\n\n" + readText(stream, LOG_LIMIT);
            }
        } catch (IOException error) {
            return "Не удалось выполнить диагностику. Проверьте доступность Magisk.";
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            return "Диагностика прервана.";
        } finally {
            if (child != null && child.isAlive()) {
                child.destroyForcibly();
            }
            if (log != null) {
                log.delete();
            }
        }
    }

    private static String readText(InputStream stream, int limit) throws IOException {
        ByteArrayOutputStream text = new ByteArrayOutputStream();
        byte[] buffer = new byte[1024];
        while (text.size() < limit) {
            int count = stream.read(buffer, 0, Math.min(buffer.length, limit - text.size()));
            if (count < 0) {
                break;
            }
            text.write(buffer, 0, count);
        }
        return new String(text.toByteArray(), StandardCharsets.UTF_8);
    }

    private static String statusForExitCode(int code, boolean compareImage) {
        switch (code) {
            case 0:
                return compareImage
                        ? "Начало слота B совпало с проверенным образом bdfsid. Выбор слота и загрузку Windows ещё нужно проверить."
                        : "Чтение завершено. Ответы и коды команд приведены ниже.";
            case 20:
                return "Для чтения состояния нужен доступ через Magisk.";
            case 21:
                return "Диагностика предназначена для elish с серийным номером ELISH_SERIAL.";
            case 22:
                return "Дождитесь окончания загрузки Android и повторите чтение.";
            case 23:
                return "Утилита bootctl недоступна.";
            case 24:
                return "Не удалось прочитать образ из слота B.";
            case 25:
                return "Начало слота B отличается от проверенного образа bdfsid.";
            default:
                return "Magisk завершил запрос с кодом " + code + ".";
        }
    }
}
