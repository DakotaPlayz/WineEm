package io.github.dakotaplayz.wineem;

import android.app.Activity;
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
        add(panel,"0.1.0-dev • Compatibility launcher",16);
        add(panel,"Target: Wizard101\nRuntime: not installed\nDevice: "+Build.MODEL+"\nABIs: "+String.join(", ",Build.SUPPORTED_ABIS),16);
        add(panel,"Controller diagnostics",22);
        devices=add(panel,"",16);
        input=add(panel,"Connect a controller and press a button or move a stick.",16);
        refreshDevices();
    }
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
