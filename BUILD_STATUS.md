# BUILD_STATUS.md (V5, 0.5.0)

**Nothing in this project has been compiled, and the Flutter, Kotlin, Gradle, Docker, PostgreSQL, Redis, Firebase, Huawei, SMTP and pytest layers have not been executed.** The authoring environment had Python 3.12 (standard library only), OpenSSL and JDK 21: no Flutter/Dart, no Android SDK, no Kotlin compiler, no Docker, no pip packages, and sandbox networking was disabled. **No Google, Firebase, SMTP, Huawei, UnifiedPush or Iranian network was contacted by any test.** No sign-in, e-mail, push or call has been tested on a real device.

## Executed here (real results)
```
$ scripts/backend_test.sh --stdlib-only        (python -m unittest tests.test_stun tests.test_push_providers tests.test_reachability_tool
                                                 tests.test_security_primitives tests.test_patch_gradle tests.test_smtp_check)
Ran 57 tests in 16.6s    OK
$ python -m compileall -q backend/app backend/tests backend/migrations tools     -> OK
$ scripts/check_env.sh        -> correctly reported flutter / Android SDK missing (exit 1); JDK 21 detected
$ scripts/flutter_deps.sh     -> refused cleanly: "'flutter' not found" (exit 1)
Static checks: no undefined names in backend modules (AST scan), migration chain 0001→0002→0003, balanced brackets in Dart/Kotlin, well-formed XML, 266 UI strings present in English and Persian (Dari = Persian + overrides)
```
What those 57 tests prove (all against **local fakes on loopback**): STUN/TURN wire format and credentials; SSRF guard, UnifiedPush/Huawei clients, push dispatcher, Google key cache; reachability and SMTP-check tools; **e-mail validation, password policy, mail templates (injection-safe), SMTP client, log redaction, WebSocket tickets, production-config guard**; **Gradle patcher on Kotlin-DSL, Groovy and legacy template fixtures**. Bugs found by running them this release: e-mail validation accepted a trailing newline (fixed), Gradle patcher skipped Groovy `id "…"` syntax (fixed), `check_env.sh` mis-parsed the JDK version (fixed), `reachability.py --no-defaults` still probed FCM hosts (fixed, V4).

## Written but NOT executed
| Area | Detail |
|---|---|
| Backend integration tests | **107 pytest functions** (some parametrized): Google + e-mail auth, verification/login/throttling/reset/change, linking/unlinking, sessions and immediate logout, WebSocket tickets, web pages, maintenance job, privacy/uploads/push-token/log audits, plus all V1–V4 suites (updated to ticket-based WebSockets). Need `pip install -r requirements.txt -r requirements-dev.txt` (Argon2, FastAPI, SQLAlchemy…) |
| Migrations | `0003` (password credentials, e-mail tokens, session families); `tests/test_migration.py` compares columns to models; not run |
| Flutter | 21 tests and the app: e-mail sign-in/recovery/linking/session screens, ticket-based signaling, single-flight refresh. Need `flutter pub get && flutter test` |
| Kotlin / Gradle | unchanged from V4 plus the patched Gradle flow; never compiled. `tools/patch_gradle.py` is tested only on **hand-written fixtures** that imitate Flutter's templates; real generated files may differ |
| Scripts | bash scripts `bash -n` clean and partly run (above); **PowerShell scripts were not run at all** (no PowerShell available) |
| Mail | SMTP sending, SPF/DKIM/DMARC, deliverability: nothing real |

## Likely first problems (compile/runtime)
Dart: flutter_webrtc API details (data channel, stats keys, `setConfiguration`), `SecureSocket.secure`, record/switch syntax, `flutter analyze` warnings (unused imports/`withOpacity` infos). Kotlin/Gradle: see BUILD_GUIDE.md §8. Python: first `pytest` run will almost certainly reveal test or code mistakes (the suite was written without being run). Argon2 parameters (64 MiB) need a host with memory to spare.

## Feature status (V5 request)
| Requirement | State |
|---|---|
| Google Sign-In primary and intact | Implemented (unchanged flow; adds optional hint field `existing_email_account`, session label) |
| E-mail + password, Argon2id, verification, reset, recovery, rate limits, brute-force protection | Implemented, **untested end-to-end** |
| Account linking without e-mail-based merging; data preserved | Implemented (Google→e-mail and e-mail→Google, unlink); two existing accounts cannot be merged by design |
| Offline/outage behaviour and explicit logout | Implemented; logout/revocation now immediate; **not tested on a device** |
| FCM + Huawei Push Kit + UnifiedPush | As V4 (Huawei/UnifiedPush clients are uncompiled overlays); no promise for closed phones without a provider |
| Real Android build preparation | Scripts, Gradle patcher, analysis options, build guide, troubleshooting: **prepared, not run on Flutter** |
| Release security audit | `SECURITY_AUDIT.md` (self-review, not independent) |
| Persian/Dari | Strings added; **not native-reviewed**; web pages and e-mail templates included in the review list |

## Not implemented / open
Passkeys/2FA; e-mail address change; merging two existing accounts; breached-password lookup; CAPTCHA; multi-instance signaling and ticket store (single backend instance); opaque push payloads; real-time HTTPS fallback for call signaling; end-to-end encryption; iOS; release signing automation (manual steps in BUILD_GUIDE.md §7); store assets and privacy policy; **any statement that NEXORA works in Iran, or that e-mail verification reaches Iranian mailboxes, or that Google sign-in works there**. Those need the tests in IRAN_CONNECTIVITY_TESTING_GUIDE.md on real networks.
