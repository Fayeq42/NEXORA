package com.nexora.nexora

import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder

/** Keeps the process eligible for microphone/camera while an ACTIVE call runs with the app in the background
 *  (Android 14+ requires a foreground service of a matching type). Started by Dart only after the user
 *  granted the permissions and while the app UI is visible. */
class CallForegroundService : Service() {
    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(i: Intent?, flags: Int, startId: Int): Int {
        val callId = i?.getStringExtra("call_id") ?: ""
        val name = i?.getStringExtra("name") ?: "NEXORA"
        val video = i?.getBooleanExtra("video", false) ?: false
        val n = NativeBridge.buildOngoing(this, callId, name)
        val id = NativeBridge.notifId(callId)
        try {
            if (Build.VERSION.SDK_INT >= 30) {
                var type = ServiceInfo.FOREGROUND_SERVICE_TYPE_PHONE_CALL or ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
                if (video) type = type or ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA
                startForeground(id, n, type)
            } else if (Build.VERSION.SDK_INT == 29) {
                startForeground(id, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_PHONE_CALL)
            } else startForeground(id, n)
        } catch (e: Exception) {  // permission missing / background start not allowed: call continues without the service
            stopSelf()
        }
        return START_NOT_STICKY
    }
}
