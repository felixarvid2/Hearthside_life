package com.hearthside.life;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import androidx.activity.result.ActivityResult;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/** Saves a text file where the player chooses, with the system's document picker (src/ui/kit/saveFile.ts). Needs no permission. */
@CapacitorPlugin(name = "SaveFile")
public class SaveFilePlugin extends Plugin {

    /** The text waits here while the picker is open: a whole world is too large for the state Android keeps of a paused app. */
    private File pending() {
        return new File(getContext().getCacheDir(), "save-file.tmp");
    }

    @PluginMethod
    public void saveText(PluginCall call) {
        String name = call.getString("name");
        String text = call.getString("text");
        if (name == null || text == null) {
            call.reject("A file name and text are needed.");
            return;
        }
        try (OutputStream out = new FileOutputStream(pending())) {
            out.write(text.getBytes(StandardCharsets.UTF_8));
        } catch (IOException e) {
            call.reject("There is no room to prepare the file.", e);
            return;
        }
        call.getData().remove("text");
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("application/json")
            .putExtra(Intent.EXTRA_TITLE, name);
        try {
            startActivityForResult(call, intent, "picked");
        } catch (RuntimeException e) {
            pending().delete();
            call.reject("This device has no app for choosing where to save files.", e);
        }
    }

    /** `call` is null when Android ended the app while the picker was open; the file is written all the same. */
    @ActivityCallback
    private void picked(PluginCall call, ActivityResult result) {
        Uri target = result.getData() == null ? null : result.getData().getData();
        if (result.getResultCode() != Activity.RESULT_OK || target == null) {
            pending().delete();
            if (call != null) call.resolve(new JSObject().put("saved", false));
            return;
        }
        execute(() -> {
            // "wt": an existing file the player picks is emptied first, so nothing of a longer old file is left at the end
            try (InputStream in = new FileInputStream(pending()); OutputStream out = getContext().getContentResolver().openOutputStream(target, "wt")) {
                if (out == null) throw new IOException("The chosen place cannot be written to.");
                byte[] buffer = new byte[64 * 1024];
                for (int n = in.read(buffer); n >= 0; n = in.read(buffer)) out.write(buffer, 0, n);
                out.flush();
                if (call != null) call.resolve(new JSObject().put("saved", true));
            } catch (IOException | RuntimeException e) {
                if (call != null) call.reject("The file could not be written: " + e.getMessage(), e);
            } finally {
                pending().delete();
            }
        });
    }
}
