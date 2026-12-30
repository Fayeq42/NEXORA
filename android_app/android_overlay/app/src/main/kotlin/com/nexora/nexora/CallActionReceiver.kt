package com.nexora.nexora

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.telecom.DisconnectCause

/** Decline / Hang-up buttons on notifications. Works with the Flutter app not running. */
class CallActionReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        val id = intent.getStringExtra("call_id") ?: return
        if (intent.getBooleanExtra("hangup", false)) {
            NativeBridge.emitToDart("onNativeCallEnded", mapOf("call_id" to id, "reason" to "local"))
            NativeBridge.endConnection(ctx, id, DisconnectCause.LOCAL)
        } else {
            NexoraConnection.declineOverHttp(intent.getStringExtra("decline_url"), intent.getStringExtra("action_token"))
            NativeBridge.emitToDart("onNativeCallEnded", mapOf("call_id" to id, "reason" to "rejected"))
            NativeBridge.endConnection(ctx, id, DisconnectCause.REJECTED)
        }
    }
}
