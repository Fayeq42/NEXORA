package com.nexora.nexora

import android.content.Context
import android.media.AudioDeviceCallback
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Build

object AudioRouter {
    private fun am(c: Context) = c.getSystemService(Context.AUDIO_SERVICE) as AudioManager

    private fun typeOf(d: AudioDeviceInfo): String? = when (d.type) {
        AudioDeviceInfo.TYPE_BUILTIN_EARPIECE -> "earpiece"
        AudioDeviceInfo.TYPE_BUILTIN_SPEAKER -> "speaker"
        AudioDeviceInfo.TYPE_BLUETOOTH_SCO -> "bluetooth"
        AudioDeviceInfo.TYPE_WIRED_HEADSET, AudioDeviceInfo.TYPE_WIRED_HEADPHONES, AudioDeviceInfo.TYPE_USB_HEADSET -> "wired"
        else -> if (Build.VERSION.SDK_INT >= 31 && d.type == AudioDeviceInfo.TYPE_BLE_HEADSET) "bluetooth" else null
    }

    fun routes(c: Context): List<String> =
        am(c).getDevices(AudioManager.GET_DEVICES_OUTPUTS).mapNotNull { typeOf(it) }.distinct()

    fun set(c: Context, route: String): Boolean {
        val a = am(c)
        if (Build.VERSION.SDK_INT >= 31) {
            val dev = a.availableCommunicationDevices.firstOrNull { typeOf(it) == route } ?: return false
            return a.setCommunicationDevice(dev)
        }
        @Suppress("DEPRECATION")
        when (route) {
            "speaker" -> { a.stopBluetoothSco(); a.isBluetoothScoOn = false; a.isSpeakerphoneOn = true }
            "bluetooth" -> { a.isSpeakerphoneOn = false; a.startBluetoothSco(); a.isBluetoothScoOn = true }
            else -> { a.stopBluetoothSco(); a.isBluetoothScoOn = false; a.isSpeakerphoneOn = false }
        }
        return true
    }

    fun reset(c: Context) {
        val a = am(c)
        @Suppress("DEPRECATION")
        if (Build.VERSION.SDK_INT >= 31) a.clearCommunicationDevice()
        else { a.stopBluetoothSco(); a.isBluetoothScoOn = false; a.isSpeakerphoneOn = false }
    }

    fun watch(c: Context, onChange: () -> Unit) {
        am(c).registerAudioDeviceCallback(object : AudioDeviceCallback() {
            override fun onAudioDevicesAdded(added: Array<out AudioDeviceInfo>?) = onChange()
            override fun onAudioDevicesRemoved(removed: Array<out AudioDeviceInfo>?) = onChange()
        }, android.os.Handler(android.os.Looper.getMainLooper()))
    }
}
