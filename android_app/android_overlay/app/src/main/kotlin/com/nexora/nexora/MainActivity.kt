package com.nexora.nexora

import android.app.KeyguardManager
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.telecom.DisconnectCause
import android.telecom.TelecomManager
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private val kg get() = getSystemService(KEYGUARD_SERVICE) as KeyguardManager

    override fun configureFlutterEngine(engine: FlutterEngine) {
        super.configureFlutterEngine(engine)
        NativeBridge.ensureChannels(this); NativeBridge.registerAccount(this)
        val ch = MethodChannel(engine.dartExecutor.binaryMessenger, "nexora/native")
        NativeBridge.channel = ch
        AudioRouter.watch(this) { NativeBridge.emitToDart("onAudioRoutesChanged", mapOf("routes" to AudioRouter.routes(this))) }
        ch.setMethodCallHandler { call, res ->
            fun s(k: String) = call.argument<String>(k) ?: ""
            when (call.method) {
                "getPendingAction" -> { res.success(NativeBridge.pendingAction); NativeBridge.pendingAction = null }
                "showIncoming" -> { NativeBridge.showIncoming(this, call.arguments<Map<String, String>>() ?: emptyMap()); res.success(null) }
                "dismissIncoming" -> { NativeBridge.dismiss(this, s("call_id")); res.success(null) }
                "callAnswered" -> {  // Dart accepted (incoming) or peer answered (outgoing)
                    NativeBridge.connections[s("call_id")]?.setActive()
                    NativeBridge.dismiss(this, s("call_id"))
                    NativeBridge.postOngoing(this, s("call_id"), s("name")); res.success(null)
                }
                "startOutgoing" -> {
                    try {
                        val tm = getSystemService(TelecomManager::class.java)
                        val info = Bundle().apply { putString("call_id", s("call_id")); putString("from_username", s("username")); putString("from_name", s("name")); putString("kind", s("kind")) }
                        val extras = Bundle().apply {
                            putParcelable(TelecomManager.EXTRA_PHONE_ACCOUNT_HANDLE, NativeBridge.handle(this@MainActivity))
                            putBundle(TelecomManager.EXTRA_OUTGOING_CALL_EXTRAS, info)
                        }
                        tm.placeCall(Uri.fromParts("sip", s("username") + "@nexora", null), extras); res.success(true)
                    } catch (e: Exception) { res.success(false) }  // call still works without Telecom
                }
                "endCall" -> { NativeBridge.endConnection(this, s("call_id"), DisconnectCause.LOCAL); res.success(null) }
                "showMissed" -> { NativeBridge.showMissed(this, s("call_id"), s("name"), s("username")); res.success(null) }
                "getAudioRoutes" -> res.success(AudioRouter.routes(this))
                "setAudioRoute" -> res.success(AudioRouter.set(this, s("route")))
                "resetAudio" -> { AudioRouter.reset(this); res.success(null) }
                "isDeviceLocked" -> res.success(kg.isKeyguardLocked)
                "clearLockScreenFlags" -> { clearLockFlags(); res.success(null) }
                "canUseFullScreenIntent" -> res.success(Build.VERSION.SDK_INT < 34 ||
                    getSystemService(android.app.NotificationManager::class.java).canUseFullScreenIntent())
                "openFullScreenIntentSettings" -> {
                    if (Build.VERSION.SDK_INT >= 34) startActivity(Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, Uri.parse("package:$packageName")))
                    res.success(null)
                }
                "startCallService" -> {
                    try {
                        startForegroundService(Intent(this, CallForegroundService::class.java).putExtra("call_id", s("call_id"))
                            .putExtra("name", s("name")).putExtra("video", call.argument<Boolean>("video") ?: false)); res.success(true)
                    } catch (e: Exception) { res.success(false) }
                }
                "stopCallService" -> { stopService(Intent(this, CallForegroundService::class.java)); res.success(null) }
                "powerInfo" -> {
                    val pm = getSystemService(android.os.PowerManager::class.java)
                    res.success(mapOf("manufacturer" to Build.MANUFACTURER.lowercase(), "ignoringBatteryOptimizations" to pm.isIgnoringBatteryOptimizations(packageName)))
                }
                "openBatterySettings" -> {  // opens the system list (no special permission needed, Play-policy friendly)
                    try { startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)); } catch (e: Exception) {
                        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
                    }
                    res.success(null)
                }
                "lastPushTestAt" -> res.success(getSharedPreferences("nexora", MODE_PRIVATE).getLong("push_test_at", 0L))
                "pushCapabilities" -> res.success(mapOf(
                    "gms" to installed("com.google.android.gms"),
                    "hms" to (installed("com.huawei.hwid") && hasClass("com.nexora.nexora.HmsRegistrar")),   // class exists only if the optional HMS overlay was applied
                    "unifiedpush" to distributors()))
                "registerPush" -> registerPush(s("provider"), s("arg"), res)
                "unregisterPush" -> { callRegistrar(s("provider"), "unregister", ""); res.success(null) }
                "tokenChanged" -> {
                    val p = getSharedPreferences("nexora", MODE_PRIVATE)
                    res.success(p.getBoolean("fcm_token_changed", false)); p.edit().putBoolean("fcm_token_changed", false).apply()
                }
                else -> res.notImplemented()
            }
        }
        handleIntent(intent)
    }

    private fun installed(pkg: String) = try { packageManager.getPackageInfo(pkg, 0); true } catch (e: Exception) { false }
    private fun hasClass(n: String) = try { Class.forName(n); true } catch (e: Throwable) { false }
    private fun distributors(): List<String> = try {
        packageManager.queryBroadcastReceivers(Intent("org.unifiedpush.android.distributor.REGISTER"), 0).map { it.activityInfo.packageName }.distinct()
    } catch (e: Exception) { emptyList() }

    /** Optional providers live in overlay classes (HmsRegistrar / UpRegistrar); reflection keeps the default build free of their SDKs. */
    private fun registrarClass(provider: String) = if (provider == "hms") "com.nexora.nexora.HmsRegistrar" else "com.nexora.nexora.UpRegistrar"
    private fun callRegistrar(provider: String, method: String, arg: String): String? = try {
        Class.forName(registrarClass(provider)).getMethod(method, android.content.Context::class.java, String::class.java).invoke(null, applicationContext, arg) as? String
    } catch (e: Throwable) { null }
    private fun registerPush(provider: String, arg: String, res: MethodChannel.Result) {
        Thread { val out = callRegistrar(provider, "register", arg); runOnUiThread { res.success(out) } }.start()   // HMS token fetch blocks
    }

    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); setIntent(intent); handleIntent(intent) }

    private fun handleIntent(i: Intent?) {
        val action = i?.getStringExtra(NativeBridge.EXTRA_ACTION) ?: return
        // Show over the lock screen ONLY for call-launched starts; Dart clears this when the call ends.
        if (Build.VERSION.SDK_INT >= 27) { setShowWhenLocked(true); setTurnScreenOn(true) }
        val m = mapOf("action" to action, "call_id" to (i.getStringExtra("call_id") ?: ""), "kind" to (i.getStringExtra("kind") ?: ""),
            "from_username" to (i.getStringExtra("from_username") ?: ""), "from_name" to (i.getStringExtra("from_name") ?: ""))
        i.removeExtra(NativeBridge.EXTRA_ACTION)
        NativeBridge.pendingAction = m
        NativeBridge.channel?.invokeMethod("onNativeAction", m)
    }

    /** Drop lock-screen visibility; if the device is still locked, send the task away so the keyguard returns. */
    private fun clearLockFlags() {
        if (Build.VERSION.SDK_INT >= 27) { setShowWhenLocked(false); setTurnScreenOn(false) }
        if (kg.isKeyguardLocked) moveTaskToBack(true)
    }

    override fun onResume() { super.onResume(); NativeBridge.appInForeground = true }
    override fun onPause() { NativeBridge.appInForeground = false; super.onPause() }
}
