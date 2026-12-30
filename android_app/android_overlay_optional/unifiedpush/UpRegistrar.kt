package com.nexora.nexora

import android.content.Context
import org.json.JSONObject
import org.unifiedpush.android.connector.FailedReason
import org.unifiedpush.android.connector.PushService
import org.unifiedpush.android.connector.UnifiedPush
import org.unifiedpush.android.connector.data.PushEndpoint
import org.unifiedpush.android.connector.data.PushMessage

// OPTIONAL UnifiedPush client (connector library 3.x). NOT part of the default build, NOT compiled or tested.
// The connector API changed between major versions: verify every name below against https://unifiedpush.org before use.
object UpRegistrar {
    @JvmStatic fun register(ctx: Context, distributor: String): String? {
        UnifiedPush.saveDistributor(ctx, distributor)
        UnifiedPush.register(ctx)   // the endpoint arrives asynchronously in NexoraUpService.onNewEndpoint
        return ctx.getSharedPreferences("nexora", Context.MODE_PRIVATE).getString("up_endpoint", null)
    }
    @JvmStatic fun unregister(ctx: Context, ignored: String): String? { UnifiedPush.unregister(ctx); return null }
}

class NexoraUpService : PushService() {
    override fun onNewEndpoint(endpoint: PushEndpoint, instance: String) {
        getSharedPreferences("nexora", MODE_PRIVATE).edit().putString("up_endpoint", endpoint.url).apply()
        NativeBridge.emitToDart("onPushToken", mapOf("provider" to "unifiedpush", "token" to endpoint.url))
    }
    override fun onMessage(message: PushMessage, instance: String) {
        val json = try { JSONObject(String(message.content)) } catch (e: Exception) { return }
        NativeBridge.onPush(applicationContext, json.keys().asSequence().associateWith { json.optString(it) })
    }
    override fun onRegistrationFailed(reason: FailedReason, instance: String) {}
    override fun onUnregistered(instance: String) {
        getSharedPreferences("nexora", MODE_PRIVATE).edit().remove("up_endpoint").apply()
    }
}
