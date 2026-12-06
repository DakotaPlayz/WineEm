package io.github.dakotaplayz.wineem;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.widget.Button;
import android.widget.Toast;
import java.io.File;
import java.io.InputStream;
import java.io.FileOutputStream;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import android.os.Bundle;
import android.os.Build;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.ScrollView;
import android.graphics.Color;
import java.util.Locale;

public final class MainActivity extends Activity {
    private static final int PICK_EXE=100, EXPORT_EXE=101;
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private TextView executable;
    private Button importButton, exportButton;
    private File selected;
    private TextView input;
    private TextView devices;
    private static boolean gamepad(int source) {
        return (source & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD
            || (source & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK
            || (source & InputDevice.SOURCE_DPAD) == InputDevice.SOURCE_DPAD;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        ScrollView scroll = new ScrollView(this);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(32,48,32,32);
        panel.setBackgroundColor(Color.rgb(20,22,30));
        scroll.addView(panel);
        setContentView(scroll);
        add(panel,"WineEm",32);
        add(panel,"0.2.0-dev • Compatibility launcher",16);
        add(panel,"Target: Wizard101\nRuntime: not installed\nDevice: "+Build.MODEL+"\nABIs: "+String.join(", ",Build.SUPPORTED_ABIS),16);
        add(panel,"Windows executable",22);
        executable=add(panel,"No executable imported",16);
        importButton=new Button(this); importButton.setText("Import Windows EXE"); panel.addView(importButton);
        importButton.setOnClickListener(v -> {
            Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(i,PICK_EXE);
        });
        exportButton=new Button(this); exportButton.setText("Export for local runtime testing"); exportButton.setEnabled(false); panel.addView(exportButton);
        exportButton.setOnClickListener(v -> {
            Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/octet-stream").addCategory(Intent.CATEGORY_OPENABLE);
            i.putExtra(Intent.EXTRA_TITLE,"wineem-test.exe"); startActivityForResult(i,EXPORT_EXE);
        });
        Button runtime=new Button(this); runtime.setText("Open installed Winlator (external test runtime)"); panel.addView(runtime);
        runtime.setOnClickListener(v -> {
            Intent i=getPackageManager().getLaunchIntentForPackage("com.winlator");
            if(i!=null) startActivity(i); else Toast.makeText(this,"Official Winlator is not installed. Embedded runtime is not available yet.",Toast.LENGTH_LONG).show();
        });
        selected=new File(getFilesDir(),"selected.exe");
        if(selected.isFile()) inspectSelected();
        add(panel,"Controller diagnostics",22);
        devices=add(panel,"",16);
        input=add(panel,"Connect a controller and press a button or move a stick.",16);
        refreshDevices();
    }
    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if(result!=RESULT_OK || data==null || data.getData()==null) return;
        Uri uri=data.getData();
        if(request==PICK_EXE) {
            importButton.setEnabled(false); exportButton.setEnabled(false);
            executable.setText("Inspecting executable…");
            worker.execute(() -> {
                File pending=new File(getFilesDir(),"pending.exe");
                try(InputStream in=getContentResolver().openInputStream(uri); FileOutputStream out=new FileOutputStream(pending)) {
                    if(in==null) throw new java.io.IOException("Unable to open document");
                    byte[] buffer=new byte[65536]; long total=0; int n;
                    while((n=in.read(buffer))!=-1) { total+=n; if(total>536870912L) throw new java.io.IOException("Executable exceeds 512 MiB"); out.write(buffer,0,n); }
                    out.close();
                    PeInfo info=PeInfo.read(pending);
                    java.nio.file.Files.move(pending.toPath(),selected.toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                    runOnUiThread(() -> {showInfo(info); importButton.setEnabled(true);});
                } catch(Exception e) {
                    pending.delete();
                    runOnUiThread(() -> { executable.setText("Import failed: "+e.getMessage()); importButton.setEnabled(true); exportButton.setEnabled(selected.isFile()); });
                }
            });
        } else if(request==EXPORT_EXE && selected.isFile()) {
            importButton.setEnabled(false); exportButton.setEnabled(false);
            worker.execute(() -> {
                String message;
                try(java.io.OutputStream out=getContentResolver().openOutputStream(uri,"w")) {
                    if(out==null) throw new java.io.IOException("Unable to open destination");
                    java.nio.file.Files.copy(selected.toPath(),out); message="Export complete";
                } catch(Exception e) { message="Export failed: "+e.getMessage(); }
                final String status=message;
                runOnUiThread(() -> {importButton.setEnabled(true); exportButton.setEnabled(true); Toast.makeText(this,status,Toast.LENGTH_LONG).show();});
            });
        }
    }
    private void inspectSelected() {
        try {showInfo(PeInfo.read(selected));}
        catch(java.io.IOException e) {executable.setText("Stored executable invalid: "+e.getMessage());}
    }
    private void showInfo(PeInfo info) {
        executable.setText(info.architecture+" • "+info.format+" • "+info.bytes+" bytes\nValidated PE header. Embedded Windows execution is not available yet.");
        exportButton.setEnabled(true);
    }
    @Override protected void onDestroy() {worker.shutdown(); super.onDestroy();}
    private TextView add(LinearLayout parent,String value,int size) {
        TextView view=new TextView(this);
        view.setText(value); view.setTextSize(size); view.setTextColor(Color.WHITE);
        view.setPadding(0,12,0,12); parent.addView(view); return view;
    }
    @Override protected void onResume() { super.onResume(); if(devices!=null) refreshDevices(); }
    private void refreshDevices() {
        StringBuilder names=new StringBuilder("Detected controllers:");
        for(int id:InputDevice.getDeviceIds()) {
            InputDevice d=InputDevice.getDevice(id);
            if(d!=null && !d.isVirtual() && gamepad(d.getSources())) names.append("\n").append(d.getName());
        }
        if(names.toString().equals("Detected controllers:")) names.append(" none");
        devices.setText(names.toString());
    }
    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        if(input!=null && gamepad(e.getSource()) && (KeyEvent.isGamepadButton(e.getKeyCode()) || (e.getKeyCode()>=KeyEvent.KEYCODE_DPAD_UP && e.getKeyCode()<=KeyEvent.KEYCODE_DPAD_CENTER))) {
            refreshDevices();
            input.setText(KeyEvent.keyCodeToString(e.getKeyCode())+" "+(e.getAction()==KeyEvent.ACTION_DOWN?"DOWN":"UP"));
            return true;
        }
        return super.dispatchKeyEvent(e);
    }
    private float axis(MotionEvent e,int axis) {
        InputDevice d=e.getDevice();
        InputDevice.MotionRange r=d==null?null:d.getMotionRange(axis,e.getSource());
        float v=e.getAxisValue(axis);
        return r!=null && Math.abs(v)<=r.getFlat()?0:v;
    }
    @Override public boolean onGenericMotionEvent(MotionEvent e) {
        if(input!=null && gamepad(e.getSource()) && e.getAction()==MotionEvent.ACTION_MOVE) {
            refreshDevices();
            input.setText(String.format(Locale.US,"Left: %.2f / %.2f\nRight Z/RZ: %.2f / %.2f\nRX/RY: %.2f / %.2f\nD-pad: %.2f / %.2f\nTriggers: %.2f / %.2f",axis(e,MotionEvent.AXIS_X),axis(e,MotionEvent.AXIS_Y),axis(e,MotionEvent.AXIS_Z),axis(e,MotionEvent.AXIS_RZ),axis(e,MotionEvent.AXIS_RX),axis(e,MotionEvent.AXIS_RY),axis(e,MotionEvent.AXIS_HAT_X),axis(e,MotionEvent.AXIS_HAT_Y),axis(e,MotionEvent.AXIS_LTRIGGER),axis(e,MotionEvent.AXIS_RTRIGGER)));
            return true;
        }
        return super.onGenericMotionEvent(e);
    }
}
