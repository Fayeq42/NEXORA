package com.nexora.nexora

import android.app.*
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.graphics.drawable.Icon
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.telecom.*
import io.flutter.plugin.common.MethodChannel
import java.util.concurrent.ConcurrentHashMap

/** Shared state + notification/Telecom helpers used by the FCM service, the ConnectionService,
 *  the action receiver and MainActivity. */
object NativeBridge {
    const val CH_INCOMING = "nexora_incoming_calls"
    const val CH_MISSED = "nexora_missed_calls"
    const val CH_ONGOING = "nexora_ongoing_calls"
    const val EXTRA_ACTION = "nexora_action"   // "answer" | "incoming"
    private const val RING_MS = 45_000L

    @Volatile var channel: MethodChannel? = null
    @Volatile var appInForeground = false
    @Volatile var pendingAction: Map<String, String>? = null
    val connections = ConcurrentHashMap<String, NexoraConnection>()
    val infos = ConcurrentHashMap<String, Map<String, String>>()
    /** call_ids already cancelled/expired: a late or reordered push for them must not ring (push delivery order is not guaranteed). */
    private val cancelled = ConcurrentHashMap<String, Long>()
    private const val CLOCK_TRUST_MS = 10 * 60_000L

    /** Single entry point for every push provider (FCM, Huawei, UnifiedPush). Providers only transport the data map. */
    fun onPush(ctx: Context, d: Map<String, String>) {
        when (d["type"]) {
            // While the app UI is in the foreground the WebSocket path shows the in-app call screen.
            "incoming_call" -> if (!appInForeground) showIncoming(ctx, d)
            "call_cancel" -> handleCancel(ctx, d)
            "push_test" -> ctx.getSharedPreferences("nexora", Context.MODE_PRIVATE).edit().putLong("push_test_at", System.currentTimeMillis()).apply()
        }
    }

    /** Expired only if both timestamps are plausible against this device's clock; with a wrong clock we do not drop (the server's cancel push covers it). */
    private fun isExpired(info: Map<String, String>): Boolean {
        val exp = info["expires_at"]?.toLongOrNull() ?: return false
        val sent = info["sent_at"]?.toLongOrNull() ?: return false
        val now = System.currentTimeMillis()
        if (Math.abs(now - sent) > CLOCK_TRUST_MS) return false
        return now > exp + 5_000
    }

    fun notifId(callId: String) = callId.hashCode() and 0x7fffffff
    fun missedNotifId(callId: String) = (callId.hashCode() and 0x3fffffff) + 1

    fun handle(ctx: Context): PhoneAccountHandle =
        PhoneAccountHandle(ComponentName(ctx, CallConnectionService::class.java), "nexora_self_managed")

    fun registerAccount(ctx: Context) {
        val tm = ctx.getSystemService(TelecomManager::class.java)
        val acc = PhoneAccount.builder(handle(ctx), "NEXORA")
            .setCapabilities(PhoneAccount.CAPABILITY_SELF_MANAGED)
            .addSupportedUriScheme(PhoneAccount.SCHEME_SIP)
            .build()
        tm.registerPhoneAccount(acc)
    }

    fun ensureChannels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CH_INCOMING, ctx.getString(R.string.ch_incoming), NotificationManager.IMPORTANCE_HIGH).apply {
            description = ctx.getString(R.string.ch_incoming_desc)
            lockscreenVisibility = Notification.VISIBILITY_PUBLIC
            enableVibration(true)
            setSound(android.media.RingtoneManager.getDefaultUri(android.media.RingtoneManager.TYPE_RINGTONE),
                android.media.AudioAttributes.Builder().setUsage(android.media.AudioAttributes.USAGE_NOTIFICATION_RINGTONE)
                    .setContentType(android.media.AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
        })
        nm.createNotificationChannel(NotificationChannel(CH_MISSED, ctx.getString(R.string.ch_missed), NotificationManager.IMPORTANCE_DEFAULT))
        nm.createNotificationChannel(NotificationChannel(CH_ONGOING, ctx.getString(R.string.ch_ongoing), NotificationManager.IMPORTANCE_LOW))
    }

    private fun activityIntent(ctx: Context, action: String, info: Map<String, String>, rc: Int): PendingIntent {
        val i = Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra(EXTRA_ACTION, action)
            putExtra("call_id", info["call_id"]); putExtra("kind", info["kind"])
            putExtra("from_username", info["from_username"]); putExtra("from_name", info["from_name"])
        }
        return PendingIntent.getActivity(ctx, rc, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    }

    /** Entry point for an incoming call while the app UI is not in the foreground. Idempotent per call_id. */
    fun showIncoming(ctx: Context, info: Map<String, String>) {
        val id = info["call_id"] ?: return
        if (cancelled.containsKey(id)) return                       // cancel/timeout push arrived first
        if (isExpired(info)) {                                       // delayed push: the caller already gave up
            cancelled[id] = System.currentTimeMillis()
            if (info["kind"] != "test") showMissed(ctx, id, info["from_name"], info["from_username"])   // same notification id as the cancel push: no duplicate
            return
        }
        if (infos.putIfAbsent(id, info) != null) return             // duplicate delivery (WebSocket + push, or two providers)
        ensureChannels(ctx); registerAccount(ctx)
        val tm = ctx.getSystemService(TelecomManager::class.java)
        val extras = Bundle().apply {
            putParcelable(TelecomManager.EXTRA_PHONE_ACCOUNT_HANDLE, handle(ctx))
            putBundle(TelecomManager.EXTRA_INCOMING_CALL_EXTRAS, Bundle().apply { info.forEach { (k, v) -> putString(k, v) } })
        }
        try { tm.addNewIncomingCall(handle(ctx), extras) }
        catch (e: Exception) { postIncomingNotification(ctx, info) }  // Telecom refused: plain full-screen notification
    }

    fun postIncomingNotification(ctx: Context, info: Map<String, String>) {
        ensureChannels(ctx)
        val id = info["call_id"] ?: return
        val name = info["from_name"]?.takeIf { it.isNotBlank() } ?: "@" + info["from_username"]
        val video = info["kind"] == "video"
        val title = ctx.getString(when (info["kind"]) { "test" -> R.string.incoming_test; "video" -> R.string.incoming_video; else -> R.string.incoming_voice })
        val answer = activityIntent(ctx, "answer", info, notifId(id) + 1)
        val full = activityIntent(ctx, "incoming", info, notifId(id) + 2)
        val declineI = Intent(ctx, CallActionReceiver::class.java).putExtra("call_id", id)
            .putExtra("decline_url", info["decline_url"]).putExtra("action_token", info["action_token"])
        val decline = PendingIntent.getBroadcast(ctx, notifId(id) + 3, declineI, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val b = Notification.Builder(ctx, CH_INCOMING)
            .setSmallIcon(R.drawable.ic_stat_nexora).setContentTitle(name).setContentText(title)
            .setCategory(Notification.CATEGORY_CALL).setOngoing(true).setAutoCancel(false)
            .setTimeoutAfter(RING_MS).setVisibility(Notification.VISIBILITY_PUBLIC)
            .setFullScreenIntent(full, true).setContentIntent(full)
        if (Build.VERSION.SDK_INT >= 31) {
            val person = Person.Builder().setName(name).build()
            b.setStyle(Notification.CallStyle.forIncomingCall(person, decline, answer))
        } else {
            b.addAction(Notification.Action.Builder(Icon.createWithResource(ctx, R.drawable.ic_stat_nexora), ctx.getString(R.string.decline), decline).build())
            b.addAction(Notification.Action.Builder(Icon.createWithResource(ctx, R.drawable.ic_stat_nexora), ctx.getString(R.string.answer), answer).build())
        }
        ctx.getSystemService(NotificationManager::class.java).notify(notifId(id), b.build())
    }

    fun buildOngoing(ctx: Context, callId: String, name: String): Notification {
        ensureChannels(ctx)
        val back = activityIntent(ctx, "incoming", mapOf("call_id" to callId), notifId(callId) + 4)
        val hang = PendingIntent.getBroadcast(ctx, notifId(callId) + 5,
            Intent(ctx, CallActionReceiver::class.java).putExtra("call_id", callId).putExtra("hangup", true),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val b = Notification.Builder(ctx, CH_ONGOING).setSmallIcon(R.drawable.ic_stat_nexora)
            .setContentTitle(name).setContentText(ctx.getString(R.string.ongoing)).setOngoing(true)
            .setCategory(Notification.CATEGORY_CALL).setContentIntent(back)
        if (Build.VERSION.SDK_INT >= 31) b.setStyle(Notification.CallStyle.forOngoingCall(Person.Builder().setName(name).build(), hang))
        return b.build()
    }

    fun postOngoing(ctx: Context, callId: String, name: String) {
        ctx.getSystemService(NotificationManager::class.java).notify(notifId(callId), buildOngoing(ctx, callId, name))
    }

    fun showMissed(ctx: Context, callId: String, name: String?, username: String?) {
        ensureChannels(ctx)
        val who = name?.takeIf { it.isNotBlank() } ?: "@$username"
        val open = PendingIntent.getActivity(ctx, missedNotifId(callId),
            Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val n = Notification.Builder(ctx, CH_MISSED).setSmallIcon(R.drawable.ic_stat_nexora)
            .setContentTitle(ctx.getString(R.string.missed_call)).setContentText(who)
            .setCategory(Notification.CATEGORY_MISSED_CALL).setAutoCancel(true).setContentIntent(open).build()
        ctx.getSystemService(NotificationManager::class.java).notify(missedNotifId(callId), n)
    }

    fun dismiss(ctx: Context, callId: String) {
        ctx.getSystemService(NotificationManager::class.java).cancel(notifId(callId))
        infos.remove(callId)
    }

    /** Remote side cancelled / timed out while ringing. */
    fun handleCancel(ctx: Context, d: Map<String, String>) {
        val id = d["call_id"] ?: return
        val now = System.currentTimeMillis()
        cancelled[id] = now; cancelled.entries.removeIf { now - it.value > 10 * 60_000L }
        connections.remove(id)?.let { it.setDisconnected(DisconnectCause(DisconnectCause.MISSED)); it.destroy() }
        dismiss(ctx, id)
        if (d["missed"] == "1" && !appInForeground) showMissed(ctx, id, d["from_name"], d["from_username"])
    }

    fun endConnection(ctx: Context, callId: String, cause: Int) {
        connections.remove(callId)?.let { it.setDisconnected(DisconnectCause(cause)); it.destroy() }
        dismiss(ctx, callId)
    }

    fun emitToDart(method: String, args: Map<String, Any?>) {
        android.os.Handler(android.os.Looper.getMainLooper()).post { channel?.invokeMethod(method, args) }
    }
}
