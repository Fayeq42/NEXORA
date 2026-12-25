package com.nexora.nexora

import android.telecom.*

class CallConnectionService : ConnectionService() {
    private fun toMap(b: android.os.Bundle?): Map<String, String> =
        b?.keySet()?.mapNotNull { k -> b.getString(k)?.let { k to it } }?.toMap() ?: emptyMap()

    override fun onCreateIncomingConnection(acc: PhoneAccountHandle?, request: ConnectionRequest?): Connection {
        val info = toMap(request?.extras?.getBundle(TelecomManager.EXTRA_INCOMING_CALL_EXTRAS))
        val c = NexoraConnection(applicationContext, info, true)
        c.setRinging()
        info["call_id"]?.let { NativeBridge.connections[it] = c }
        return c
    }

    override fun onCreateIncomingConnectionFailed(acc: PhoneAccountHandle?, request: ConnectionRequest?) {
        val info = toMap(request?.extras?.getBundle(TelecomManager.EXTRA_INCOMING_CALL_EXTRAS))
        NativeBridge.postIncomingNotification(applicationContext, info)  // still alert the user
    }

    override fun onCreateOutgoingConnection(acc: PhoneAccountHandle?, request: ConnectionRequest?): Connection {
        val info = toMap(request?.extras?.getBundle(TelecomManager.EXTRA_OUTGOING_CALL_EXTRAS))
        val c = NexoraConnection(applicationContext, info, false)
        c.setDialing()
        info["call_id"]?.let { NativeBridge.connections[it] = c }
        return c
    }
}
