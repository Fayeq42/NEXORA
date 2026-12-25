# Optional: UnifiedPush client
Not applied by default. UnifiedPush needs a **distributor app** on the phone (for example ntfy) and a push server that distributor can reach; NEXORA's server POSTs to the endpoint URL the distributor provides. That endpoint host must itself be reachable from the phone and from the NEXORA server. A public distributor server may be blocked on the same networks you are trying to serve: self-host or choose one you have tested.
1. `tools/apply_android_overlay.sh --with-unifiedpush` copies `UpRegistrar.kt`.
2. Gradle (manual): `implementation("org.unifiedpush.android:connector:<current 3.x version>")` (check the project's current instructions for the repository).
3. Manifest (manual): declare `.NexoraUpService` with the connector's push-event intent filter exactly as the library documentation for your version specifies.
4. Backend: optionally restrict endpoints with `UNIFIEDPUSH_ALLOWED_HOSTS`. The server rejects non-https, private, loopback and link-local targets (SSRF protection).
Status: written from documentation, never compiled, never delivered a message.
