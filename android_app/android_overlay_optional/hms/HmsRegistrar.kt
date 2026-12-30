package com.nexora.nexora

import android.content.Context
import com.huawei.hms.aaid.HmsInstanceId
import com.huawei.hms.push.HmsMessageService
import com.huawei.hms.push.RemoteMessage
import org.json.JSONObject

// OPTIONAL Huawei Push Kit client. NOT part of the default build, NOT compiled or tested.
// API names follow Huawei's public Push Kit docs from memory: verify against the current HMS Core Push SDK before use.
object HmsRegistrar {
    @JvmStatic fun register(ctx: Context, appId: String): String? = try {
        ctx.getSharedPreferences("nexora", Context.MODE_PRIVATE).edit().putString("hms_app_id", appId).apply()
        HmsInstanceId.getInstance(ctx).getToken(appId, "HCM")?.takeIf { it.isNotEmpty() }   // blocking: invoked from a worker thread
    } catch (e: Exception) { null }

    @JvmStatic fun unregister(ctx: Context, ignored: String): String? {
        val appId = ctx.getSharedPreferences("nexora", Context.MODE_PRIVATE).getString("hms_app_id", null) ?: return null
        try { HmsInstanceId.getInstance(ctx).deleteToken(appId, "HCM") } catch (_: Exception) {}
        return null
    }
}

class NexoraHmsService : HmsMessageService() {
    override fun onMessageReceived(msg: RemoteMessage) {
        val json = try { JSONObject(msg.data) } catch (e: Exception) { return }   // server sends the payload as a JSON string in `data`
        NativeBridge.onPush(applicationContext, json.keys().asSequence().associateWith { json.optString(it) })
    }
    override fun onNewToken(token: String) { NativeBridge.emitToDart("onPushToken", mapOf("provider" to "hms", "token" to token)) }
}
