package com.nexora.nexora

import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

class NexoraFcmService : FirebaseMessagingService() {
    override fun onMessageReceived(msg: RemoteMessage) {
        NativeBridge.onPush(applicationContext, msg.data)
    }

    override fun onNewToken(token: String) {
        // The Flutter side re-reads and re-registers the token on every start / resume.
        getSharedPreferences("nexora", MODE_PRIVATE).edit().putBoolean("fcm_token_changed", true).apply()
    }
}
