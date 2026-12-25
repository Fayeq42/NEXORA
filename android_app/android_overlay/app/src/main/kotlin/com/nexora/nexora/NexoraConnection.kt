package com.nexora.nexora

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.telecom.Connection
import android.telecom.DisconnectCause
import android.telecom.TelecomManager
import java.net.HttpURLConnection
import java.net.URL

class NexoraConnection(private val ctx: Context, val info: Map<String, String>, val incoming: Boolean) : Connection() {
    private val callId = info["call_id"] ?: ""
    private val displayName get() = info["from_name"]?.takeIf { it.isNotBlank() } ?: info["from_username"] ?: "NEXORA"

    init {
        connectionProperties = PROPERTY_SELF_MANAGED
        audioModeIsVoip = true
        connectionCapabilities = CAPABILITY_MUTE
        setAddress(Uri.fromParts("sip", (info["from_username"] ?: "unknown") + "@nexora", null), TelecomManager.PRESENTATION_ALLOWED)
        setCallerDisplayName(displayName, TelecomManager.PRESENTATION_ALLOWED)
    }

    override fun onShowIncomingCallUi() = NativeBridge.postIncomingNotification(ctx, info)

    /** Answer from system UI / headset button: bring the Flutter UI up and let Dart accept the call. */
    override fun onAnswer() {
        setActive()
        NativeBridge.dismiss(ctx, callId)
        NativeBridge.postOngoing(ctx, callId, displayName)
        val i = Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .putExtra(NativeBridge.EXTRA_ACTION, "answer").putExtra("call_id", callId)
            .putExtra("kind", info["kind"]).putExtra("from_username", info["from_username"]).putExtra("from_name", info["from_name"])
        ctx.startActivity(i)
    }

    override fun onReject() {
        declineOverHttp(info["decline_url"], info["action_token"])
        NativeBridge.emitToDart("onNativeCallEnded", mapOf("call_id" to callId, "reason" to "rejected"))
        finish(DisconnectCause.REJECTED)
    }

    override fun onDisconnect() {  // e.g. headset hang-up, or system ended the call
        NativeBridge.emitToDart("onNativeCallEnded", mapOf("call_id" to callId, "reason" to "local"))
        finish(DisconnectCause.LOCAL)
    }

    override fun onAbort() = finish(DisconnectCause.CANCELED)

    private fun finish(cause: Int) {
        setDisconnected(DisconnectCause(cause)); destroy()
        NativeBridge.connections.remove(callId); NativeBridge.dismiss(ctx, callId)
    }

    companion object {
        fun declineOverHttp(url: String?, token: String?) {
            if (url.isNullOrBlank() || token.isNullOrBlank()) return
            Thread {
                try {
                    (URL(url).openConnection() as HttpURLConnection).apply {
                        requestMethod = "POST"; connectTimeout = 5000; readTimeout = 5000
                        setRequestProperty("Authorization", "Bearer $token")
                        doOutput = false; responseCode; disconnect()
                    }
                } catch (_: Exception) { /* best effort: server ring timeout will end the call */ }
            }.start()
        }
    }
}
