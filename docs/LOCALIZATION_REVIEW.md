# Persian (fa) and Dari (prs) wording review sheet

**Status: NOT reviewed by native speakers.** The text below was written and self-checked by the development assistant. Persian (Iran) and Dari (Afghanistan) share one script and most vocabulary; Dari values here are the Persian text plus a small set of overrides (marked **differs**).
A native speaker of each variety must review every row before release. Persian and Dari should be reviewed by *different* reviewers, because a Persian reviewer may not notice Iranian-isms in Dari text and vice-versa.

## Reviewer checklist
- Meaning matches the English (especially safety/privacy/connectivity sentences).
- Register is consistent (polite/neutral, same pronoun form).
- Dari rows: Afghan spelling and vocabulary (e.g. کمره, انترنت, معلومات), not Iranian-only terms.
- Button labels are short enough to fit; no truncation at large font sizes.
- Numbers: the app shows Western digits in times and statistics in all languages; decide if Persian digits are wanted.
- Brand name: UI uses Latin `NEXORA`; Persian strings use «نکسورا» in running text. Confirm preferred transliteration.

## Known open questions
- `earpiece` is shown as «گوشی» (handset) - ambiguous with «phone»; consider «گوشی تلفن» / a clearer term.
- `mute`/`unmute` use «بی‌صدا» / «باصدا»; confirm natural wording for a call button.
- `rtt` «تأخیر رفت‌وبرگشت» is technical; consider «زمان پاسخ شبکه».
- Android notification text (Kotlin resources) exists only for `fa`; Android does not resolve `prs`, so Dari users see the Persian notification text.
- `oem_help` names phone brands; check that settings terms match the Persian/Dari UI of those brands.

## Strings

| key | English | Persian | Dari (effective) | Dari differs |
|---|---|---|---|---|
| `tagline` | Call anyone, anywhere | با هر کسی، در هر جا تماس بگیرید | با هر کسی، در هر جای دنیا صحبت کنید | **differs** |
| `welcome_sub` | Private internet voice and video calls across borders. | تماس صوتی و تصویری اینترنتی و خصوصی در سراسر جهان. | تماس صوتی و تصویری اینترنتی و خصوصی در سراسر جهان. |  |
| `get_started` | Get started | شروع | شروع |  |
| `continue_google` | Continue with Google | ادامه با گوگل | ادامه با گوگل |  |
| `login_title` | Sign in | ورود | ورود |  |
| `login_hint` | Use your Google account. NEXORA never sees your Google password. | از حساب گوگل خود استفاده کنید. نکسورا هرگز رمز عبور گوگل شما را نمی‌بیند. | از حساب گوگل خود استفاده کنید. نکسورا هرگز رمز عبور گوگل شما را نمی‌بیند. |  |
| `signing_in` | Signing in… | در حال ورود… | در حال ورود… |  |
| `login_failed` | Sign-in failed. Check your connection and try again. | ورود ناموفق بود. اتصال خود را بررسی و دوباره تلاش کنید. | ورود ناموفق بود. اتصال خود را بررسی و دوباره تلاش کنید. |  |
| `account_created` | Your account is ready | حساب شما آماده است | حساب شما آماده است |  |
| `welcome_user` | Welcome, {name} | خوش آمدید، {name} | خوش آمدید، {name} |  |
| `account_created_sub` | We created your NEXORA account from your Google profile. Your email stays private. | حساب نکسورا را از روی نمایه گوگل شما ساختیم. ایمیل شما خصوصی می‌ماند. | حساب نکسورا را از روی نمایه گوگل شما ساختیم. ایمیل شما خصوصی می‌ماند. |  |
| `continue` | Continue | ادامه | ادامه |  |
| `username_setup` | Choose your username | نام کاربری خود را انتخاب کنید | نام کاربری خود را انتخاب کنید |  |
| `username_hint` | 3–32 characters: lowercase letters, numbers, underscore | ۳ تا ۳۲ نویسه: حروف کوچک انگلیسی، عدد و زیرخط | ۳ تا ۳۲ نویسه: حروف کوچک انگلیسی، عدد و زیرخط |  |
| `username_taken` | That username is already taken | این نام کاربری قبلاً گرفته شده است | این نام کاربری قبلاً گرفته شده است |  |
| `username_invalid` | Use 3–32 lowercase letters, numbers or underscores | ۳ تا ۳۲ حرف کوچک انگلیسی، عدد یا زیرخط وارد کنید | ۳ تا ۳۲ حرف کوچک انگلیسی، عدد یا زیرخط وارد کنید |  |
| `keep_username` | Keep {u} | نگه داشتن {u} | نگه داشتن {u} |  |
| `save` | Save | ذخیره | ذخیره |  |
| `saved` | Saved | ذخیره شد | ذخیره شد |  |
| `cancel` | Cancel | انصراف | انصراف |  |
| `confirm` | Confirm | تأیید | تأیید |  |
| `retry` | Retry | تلاش دوباره | دوباره کوشش کنید | **differs** |
| `error_generic` | Something went wrong. Please try again. | مشکلی پیش آمد. دوباره تلاش کنید. | مشکلی پیش آمد. لطفاً دوباره کوشش کنید. | **differs** |
| `error_network` | Cannot reach the server | اتصال به سرور ممکن نیست | اتصال به سرور ممکن نیست |  |
| `home` | Home | خانه | خانه |  |
| `contacts` | Contacts | مخاطبین | مخاطبین |  |
| `search` | Search | جستجو | جستجو |  |
| `settings` | Settings | تنظیمات | تنظیمات |  |
| `profile` | Profile | نمایه | نمایه |  |
| `recents` | Recent calls | تماس‌های اخیر | تماس‌های اخیر |  |
| `see_all` | See all | مشاهده همه | مشاهده همه |  |
| `search_hint` | Search by @username | جستجو با @نام‌کاربری | جستجو با @نام‌کاربری |  |
| `search_prompt` | Type at least 2 characters to find people by username. | برای یافتن افراد، حداقل ۲ نویسه از نام کاربری را بنویسید. | برای پیدا کردن کاربران، حداقل ۲ حرف از نام کاربری را بنویسید. | **differs** |
| `no_results` | No users found | کاربری پیدا نشد | کاربری پیدا نشد |  |
| `no_contacts` | No contacts yet. Search for a username and add them. | هنوز مخاطبی ندارید. نام کاربری را جستجو و اضافه کنید. | هنوز مخاطبی ندارید. نام کاربری را جستجو و اضافه کنید. |  |
| `no_calls` | No calls yet | هنوز تماسی نداشته‌اید | تا هنوز تماسی نداشته‌اید | **differs** |
| `call_history` | Call history | تاریخچه تماس‌ها | تاریخچه تماس‌ها |  |
| `display_name` | Display name | نام نمایشی | نام نمایشی |  |
| `status_label` | Status | وضعیت | وضعیت |  |
| `username` | Username | نام کاربری | نام کاربری |  |
| `change_photo` | Change photo | تغییر عکس | تغییر عکس |  |
| `edit_profile` | Edit profile | ویرایش نمایه | ویرایش نمایه |  |
| `voice_call` | Voice call | تماس صوتی | تماس صوتی |  |
| `video_call` | Video call | تماس تصویری | تماس تصویری |  |
| `add_contact` | Add to contacts | افزودن به مخاطبین | افزودن به مخاطبین |  |
| `remove_contact` | Remove from contacts | حذف از مخاطبین | حذف از مخاطبین |  |
| `block_user` | Block | مسدود کردن | مسدود کردن |  |
| `unblock` | Unblock | رفع مسدودی | رفع مسدودی |  |
| `blocked_users` | Blocked users | کاربران مسدود | کاربران مسدود |  |
| `no_blocked` | You have not blocked anyone | کسی را مسدود نکرده‌اید | کسی را مسدود نکرده‌اید |  |
| `user_blocked_note` | You blocked this user | این کاربر را مسدود کرده‌اید | این کاربر را مسدود کرده‌اید |  |
| `online` | Online | آنلاین | آنلاین |  |
| `last_seen` | Last seen {t} | آخرین بازدید {t} | آخرین بازدید {t} |  |
| `user_details` | User details | جزئیات کاربر | جزئیات کاربر |  |
| `calling` | Calling… | در حال تماس… | در حال زنگ زدن… | **differs** |
| `ringing` | Ringing… | در حال زنگ خوردن… | زنگ می‌خورد… | **differs** |
| `connecting` | Connecting… | در حال اتصال… | در حال اتصال… |  |
| `connected` | Connected | متصل شد | متصل شد |  |
| `reconnecting` | Reconnecting… | در حال اتصال مجدد… | در حال اتصال مجدد… |  |
| `poor_connection` | Poor connection | اتصال ضعیف | اتصال ضعیف |  |
| `call_ended` | Call ended | تماس پایان یافت | تماس پایان یافت |  |
| `declined` | Call declined | تماس رد شد | تماس رد شد |  |
| `busy` | User is busy | کاربر مشغول است | کاربر مشغول است |  |
| `no_answer` | No answer | پاسخ نداد | جواب نداد | **differs** |
| `unreachable` | User is offline | کاربر آفلاین است | کاربر آنلاین نیست | **differs** |
| `unavailable` | This user cannot take your call | این کاربر نمی‌تواند تماس شما را بپذیرد | این کاربر نمی‌تواند تماس شما را بپذیرد |  |
| `call_failed` | Call failed | تماس ناموفق بود | تماس ناموفق بود |  |
| `missed_call` | Missed call | تماس بی‌پاسخ | تماس بی‌پاسخ |  |
| `incoming_voice` | Incoming voice call | تماس صوتی ورودی | تماس صوتی ورودی |  |
| `incoming_video` | Incoming video call | تماس تصویری ورودی | تماس تصویری ورودی |  |
| `accept` | Accept | پذیرفتن | قبول کردن | **differs** |
| `decline` | Decline | رد کردن | رد کردن |  |
| `end_call` | End call | پایان تماس | پایان تماس |  |
| `mute` | Mute | بی‌صدا | بی‌صدا |  |
| `unmute` | Unmute | باصدا | باصدا |  |
| `speaker` | Speaker | بلندگو | بلندگو |  |
| `earpiece` | Phone | گوشی | گوشی |  |
| `bluetooth` | Bluetooth | بلوتوث | بلوتوث |  |
| `wired` | Headset | هدست | هدست |  |
| `audio_output` | Audio output | خروجی صدا | خروجی صدا |  |
| `camera` | Camera | دوربین | کمره | **differs** |
| `camera_off` | Camera off | دوربین خاموش | کمره خاموش | **differs** |
| `flip_camera` | Flip camera | چرخاندن دوربین | برگرداندن کمره | **differs** |
| `missed` | Missed | بی‌پاسخ | بی‌پاسخ |  |
| `outgoing` | Outgoing | خروجی | خروجی |  |
| `incoming` | Incoming | ورودی | ورودی |  |
| `rejected` | Declined | ردشده | ردشده |  |
| `busy_c` | Busy | مشغول | مشغول |  |
| `call_back` | Call back | تماس مجدد | تماس مجدد |  |
| `perm_needed` | Microphone and camera permission is needed for calls. | برای تماس، دسترسی به میکروفون و دوربین لازم است. | برای تماس، اجازهٔ استفاده از مایکروفون و کمره لازم است. | **differs** |
| `open_settings` | Open settings | باز کردن تنظیمات | باز کردن تنظیمات |  |
| `privacy` | Privacy | حریم خصوصی | محرمیت | **differs** |
| `searchable` | Appear in search | نمایش در جستجو | نمایش در جستجو |  |
| `searchable_sub` | Others can find you by username | دیگران می‌توانند با نام کاربری شما را پیدا کنند | دیگران می‌توانند با نام کاربری شما را پیدا کنند |  |
| `show_last_seen` | Show last seen and online status | نمایش آخرین بازدید و وضعیت آنلاین | نمایش آخرین بازدید و وضعیت آنلاین |  |
| `who_can_call` | Who can call me | چه کسی می‌تواند با من تماس بگیرد | چه کسی می‌تواند با من تماس بگیرد |  |
| `everyone` | Everyone | همه | همه |  |
| `contacts_only` | Contacts only | فقط مخاطبین | فقط مخاطبین |  |
| `language` | Language | زبان | زبان |  |
| `logout` | Sign out | خروج از حساب | بیرون شدن از حساب | **differs** |
| `delete_account` | Delete account | حذف حساب | پاک کردن حساب | **differs** |
| `delete_confirm` | This permanently deletes your account, contacts and call history. This cannot be undone. | حساب، مخاطبین و تاریخچه تماس شما برای همیشه حذف می‌شود و بازگشت‌پذیر نیست. | حساب، مخاطبین و تاریخچهٔ تماس‌های شما برای همیشه پاک می‌شود و دوباره برگردانده نمی‌شود. | **differs** |
| `diagnostics` | Network diagnostics | عیب‌یابی شبکه | عیب‌یابی شبکه |  |
| `run_test` | Run test | اجرای آزمایش | اجرای آزمایش |  |
| `diag_api` | Server reachable | دسترسی به سرور | دسترسی به سرور |  |
| `diag_signaling` | Signaling connection | اتصال سیگنالینگ | اتصال سیگنالینگ |  |
| `diag_ice_config` | STUN/TURN configuration | پیکربندی STUN/TURN | پیکربندی STUN/TURN |  |
| `diag_stun` | STUN (direct path) | STUN (مسیر مستقیم) | STUN (مسیر مستقیم) |  |
| `diag_turn` | TURN relay | رله TURN | رله TURN |  |
| `diag_running` | Testing… | در حال آزمایش… | در حال آزمایش… |  |
| `diag_pass` | OK | سالم | سالم |  |
| `diag_fail` | Failed | ناموفق | ناموفق |  |
| `diag_hint_turn` | If TURN fails, calls between restrictive networks may not connect. | اگر TURN ناموفق باشد، تماس بین شبکه‌های محدودشده ممکن است برقرار نشود. | اگر TURN ناموفق باشد، تماس بین شبکه‌های محدودشده ممکن است برقرار نشود. |  |
| `live_stats` | Live call statistics | آمار زنده تماس | آمار زنده تماس |  |
| `rtt` | Round trip | تأخیر رفت‌وبرگشت | تأخیر رفت‌وبرگشت |  |
| `loss` | Packet loss | افت بسته | افت بسته |  |
| `bitrate` | Bitrate | نرخ بیت | نرخ بیت |  |
| `about` | About NEXORA | درباره نکسورا | درباره نکسورا |  |
| `version` | Version | نسخه | نسخه |  |
| `about_text` | NEXORA makes one-to-one voice and video calls over the internet. | نکسورا تماس صوتی و تصویری یک‌به‌یک را از طریق اینترنت برقرار می‌کند. | نکسورا تماس صوتی و تصویری یک‌به‌یک را از طریق اینترنت برقرار می‌کند. |  |
| `e2ee_note` | Calls are encrypted in transit (DTLS-SRTP). NEXORA does not provide end-to-end encryption: the server handles call setup. | تماس‌ها هنگام انتقال رمزنگاری می‌شوند (DTLS-SRTP). نکسورا رمزنگاری سرتاسری ارائه نمی‌دهد؛ سرور برقراری تماس را مدیریت می‌کند. | تماس‌ها هنگام انتقال رمزنگاری می‌شوند (DTLS-SRTP). نکسورا رمزنگاری سرتاسری ارائه نمی‌دهد؛ سرور برقراری تماس را مدیریت می‌کند. |  |
| `call_alerts` | Call alerts on the lock screen | هشدار تماس در صفحه قفل | هشدار تماس در صفحه قفل |  |
| `fs_ok` | Full-screen call alerts are allowed | هشدار تماس تمام‌صفحه مجاز است | هشدار تماس تمام‌صفحه مجاز است |  |
| `fs_allow` | Allow full-screen call alerts | اجازه هشدار تماس تمام‌صفحه | اجازه هشدار تماس تمام‌صفحه |  |
| `push_off` | Push notifications are not configured, so calls only ring while the app is open. | اعلان‌های فوری پیکربندی نشده‌اند؛ تماس‌ها فقط هنگام باز بودن برنامه زنگ می‌خورند. | اعلان‌های فوری پیکربندی نشده‌اند؛ تماس‌ها فقط هنگام باز بودن برنامه زنگ می‌خورند. |  |
| `reconnect_banner` | Reconnecting to server… | در حال اتصال مجدد به سرور… | در حال اتصال مجدد به سرور… |  |
| `you` | You | شما | شما |  |
| `ok` | OK | تأیید | تأیید |  |
| `minutes_short` | min | دقیقه | دقیقه |  |
| `conn_relay` | Always use relay (more private, may be slower) | همیشه از رله استفاده شود (خصوصی‌تر، ممکن است کندتر باشد) | همیشه از رله استفاده شود (خصوصی‌تر، ممکن است کندتر باشد) |  |
| `conn_relay_sub` | Routes calls through the NEXORA relay server so your IP address is not shown to the other person. Automatic mode already falls back to relay when a direct connection fails. | تماس‌ها از طریق سرور رله نکسورا عبور می‌کنند تا نشانی IP شما به طرف مقابل نمایش داده نشود. حالت خودکار هم در صورت شکست اتصال مستقیم به رله برمی‌گردد. | تماس‌ها از طریق سرور رله نکسورا عبور می‌کنند تا نشانی IP شما به طرف مقابل نمایش داده نشود. حالت خودکار هم در صورت شکست اتصال مستقیم به رله برمی‌گردد. |  |
| `battery_opt` | Battery optimization | بهینه‌سازی باتری | بهینه‌سازی باتری |  |
| `battery_ok` | NEXORA is exempt, so incoming calls are more reliable | نکسورا مستثنا شده است و هشدار تماس قابل‌اعتمادتر است | نکسورا مستثنا شده است و هشدار تماس قابل‌اعتمادتر است |  |
| `battery_sub` | Phone makers may delay or block call alerts for apps that are optimized. Tap to review. | سازندگان گوشی ممکن است هشدار تماس برنامه‌های بهینه‌شده را به تأخیر بیندازند یا مسدود کنند. برای بررسی بزنید. | سازنده‌های موبایل ممکن است هشدار تماس برنامه‌های بهینه‌شده را به تأخیر بیندازند یا مسدود کنند. برای بررسی فشار دهید. | **differs** |
| `oem_help` | To receive calls reliably: set NEXORA to "Unrestricted" / "Don't optimize" in battery settings, allow auto-start and background activity (Xiaomi, Huawei, Oppo, Vivo, Samsung and others name this differently), and keep notifications enabled. Android or the phone maker can still delay notifications, so delivery cannot be guaranteed. | برای دریافت مطمئن تماس: در تنظیمات باتری، نکسورا را روی «بدون محدودیت» / «بهینه‌سازی نشود» بگذارید، اجرای خودکار و فعالیت پس‌زمینه را مجاز کنید (نام این گزینه‌ها در شیائومی، هوآوی، اوپو، ویوو، سامسونگ و غیره متفاوت است) و اعلان‌ها را فعال نگه دارید. اندروید یا سازندهٔ گوشی همچنان می‌تواند اعلان‌ها را به تأخیر بیندازد، بنابراین تحویل تضمین‌شده نیست. | برای دریافت مطمئن تماس: در تنظیمات باتری، نکسورا را روی «بدون محدودیت» / «بهینه‌سازی نشود» بگذارید، اجرای خودکار و فعالیت پس‌زمینه را مجاز کنید (نام این گزینه‌ها در شیائومی، هوآوی، اوپو، ویوو، سامسونگ و غیره متفاوت است) و اعلان‌ها را فعال نگه دارید. اندروید یا سازندهٔ گوشی همچنان می‌تواند اعلان‌ها را به تأخیر بیندازد، بنابراین تحویل تضمین‌شده نیست. |  |
| `push_test` | Test call alerts | آزمایش هشدار تماس | آزمایش هشدار تماس |  |
| `push_test_sub` | Checks that push notifications actually reach this phone on this network | بررسی می‌کند اعلان‌های فوری در این شبکه واقعاً به این گوشی می‌رسند | بررسی می‌کند اعلان‌های فوری در این شبکه واقعاً به این گوشی می‌رسند |  |
| `push_test_running` | Sending test… | در حال ارسال آزمایش… | در حال فرستادن آزمایش… | **differs** |
| `push_test_ok` | Push notification received | اعلان فوری دریافت شد | اعلان فوری دریافت شد |  |
| `push_test_fail` | No push notification arrived. Calls will only ring while NEXORA is open. | اعلان فوری نرسید. تماس‌ها فقط هنگام باز بودن نکسورا زنگ می‌خورند. | اعلان فوری نرسید. تماس‌ها فقط وقتی نکسورا باز است زنگ می‌خورند. | **differs** |
| `push_test_unconfigured` | Push is not configured on the server | اعلان فوری روی سرور پیکربندی نشده است | اعلان فوری روی سرور پیکربندی نشده است |  |
| `diag_network` | Network | شبکه | شبکه |  |
| `diag_endpoint` | Server | سرور | سرور |  |
| `diag_ipv6` | IPv6 reachability | دسترسی IPv6 | دسترسی IPv6 |  |
| `diag_gather` | WebRTC candidates | نامزدهای WebRTC | نامزدهای WebRTC |  |
| `diag_push` | Push notifications | اعلان‌های فوری | اعلان‌های فوری |  |
| `diag_alloc` | allocation | تخصیص | تخصیص |  |
| `adv_ok` | Good: a relay is reachable over UDP. Calls should connect on this network. | خوب: رله از طریق UDP در دسترس است. تماس‌ها باید در این شبکه برقرار شوند. | خوب: رله از طریق UDP در دسترس است. تماس‌ها باید در این شبکه برقرار شوند. |  |
| `adv_udp_blocked` | UDP looks blocked or filtered, but a relay works over TCP/TLS. Calls should connect, with slightly higher delay. | به نظر می‌رسد UDP مسدود یا فیلتر است، اما رله از طریق TCP/TLS کار می‌کند. تماس‌ها باید برقرار شوند، با کمی تأخیر بیشتر. | به نظر می‌رسد UDP مسدود یا فیلتر است، اما رله از طریق TCP/TLS کار می‌کند. تماس‌ها باید برقرار شوند، با کمی تأخیر بیشتر. |  |
| `adv_no_relay` | No relay server could be reached. Calls will only work if a direct path exists, which is unreliable on restrictive networks. Try another network (Wi-Fi vs mobile data). | به هیچ سرور رله‌ای دسترسی نبود. تماس‌ها فقط در صورت وجود مسیر مستقیم برقرار می‌شوند که در شبکه‌های محدودشده قابل‌اعتماد نیست. شبکهٔ دیگری را امتحان کنید (وای‌فای یا داده همراه). | به هیچ سرور رله وصل شده نتوانستیم. تماس‌ها فقط وقتی برقرار می‌شوند که مسیر مستقیم موجود باشد، که در شبکه‌های محدود قابل اعتماد نیست. شبکهٔ دیگری را امتحان کنید (وای‌فای یا انترنت موبایل). | **differs** |
| `adv_no_server` | No TURN relay is configured on the server. | هیچ رلهٔ TURN روی سرور پیکربندی نشده است. | هیچ رلهٔ TURN روی سرور پیکربندی نشده است. |  |
| `adv_no_signal` | The NEXORA server could not be reached from this network. | از این شبکه به سرور نکسورا دسترسی نبود. | از این شبکه به سرور نکسورا وصل شده نتوانستیم. | **differs** |
| `copy_report` | Copy report | کپی گزارش | کپی گزارش |  |
| `send_report` | Send report to NEXORA | ارسال گزارش به نکسورا | فرستادن گزارش به نکسورا | **differs** |
| `report_copied` | Report copied | گزارش کپی شد | گزارش کپی شد |  |
| `report_sent` | Report sent (no personal data) | گزارش ارسال شد (بدون داده شخصی) | گزارش فرستاده شد (بدون معلومات شخصی) | **differs** |
| `audio_only` | Weak connection: video paused to protect call audio | اتصال ضعیف: برای حفظ کیفیت صدا، تصویر متوقف شد | اتصال ضعیف: برای حفظ کیفیت صدا، تصویر متوقف شد |  |
| `quality_good` | Connection quality good | کیفیت اتصال خوب | کیفیت اتصال خوب |  |
| `quality_fair` | Connection quality fair | کیفیت اتصال متوسط | کیفیت اتصال متوسط |  |
| `quality_poor` | Connection quality poor | کیفیت اتصال ضعیف | کیفیت اتصال ضعیف |  |
| `session_expired` | Your NEXORA session ended (it expires after 30 days without use, or if it was revoked). Please sign in with Google again. | نشست نکسورا پایان یافت (پس از ۳۰ روز عدم استفاده یا در صورت لغو، منقضی می‌شود). لطفاً دوباره با گوگل وارد شوید. | نشست نکسورا پایان یافت (پس از ۳۰ روز عدم استفاده یا در صورت لغو، منقضی می‌شود). لطفاً دوباره با گوگل وارد شوید. |  |
| `login_err_google_timeout` | Google sign-in did not respond. Google's servers may be unreachable from this network. | ورود با گوگل پاسخی نداد. ممکن است سرورهای گوگل از این شبکه در دسترس نباشند. | ورود با گوگل جواب نداد. ممکن است سرورهای گوگل از این شبکه قابل دسترس نباشند. | **differs** |
| `login_err_google_network` | Google sign-in could not connect to Google. Google services may be blocked or unreliable on this network. | ورود با گوگل نتوانست به گوگل وصل شود. ممکن است سرویس‌های گوگل در این شبکه مسدود یا ناپایدار باشند. | ورود با گوگل نتوانست به گوگل وصل شود. ممکن است خدمات گوگل در این شبکه مسدود یا ناپایدار باشد. | **differs** |
| `login_err_config` | Google sign-in is not configured correctly for this build (developer error 10). This is not caused by your network. | ورود با گوگل برای این نسخه درست پیکربندی نشده است (خطای توسعه‌دهنده ۱۰). این مشکل از شبکهٔ شما نیست. | ورود با گوگل برای این نسخه درست پیکربندی نشده است (خطای توسعه‌دهنده ۱۰). این مشکل از شبکهٔ شما نیست. |  |
| `login_err_api` | Google accepted your account, but this phone could not reach the NEXORA server. | گوگل حساب شما را پذیرفت، اما این گوشی نتوانست به سرور نکسورا برسد. | گوگل حساب شما را قبول کرد، اما این موبایل نتوانست به سرور نکسورا وصل شود. | **differs** |
| `login_err_server_google` | The NEXORA server could not reach Google to verify your sign-in right now. Please try again in a moment. | سرور نکسورا اکنون نتوانست برای تأیید ورود شما به گوگل وصل شود. لطفاً کمی بعد دوباره تلاش کنید. | سرور نکسورا همین حالا نتوانست برای تأیید ورود شما به گوگل وصل شود. لطفاً کمی بعد دوباره کوشش کنید. | **differs** |
| `login_err_rejected` | The NEXORA server rejected the Google sign-in. Please try again. | سرور نکسورا ورود گوگل را نپذیرفت. لطفاً دوباره تلاش کنید. | سرور نکسورا ورود گوگل را نپذیرفت. لطفاً دوباره تلاش کنید. |  |
| `login_err_server` | The NEXORA server returned an error. Please try again later. | سرور نکسورا خطا برگرداند. لطفاً بعداً دوباره تلاش کنید. | سرور نکسورا خطا برگرداند. لطفاً بعداً دوباره تلاش کنید. |  |
| `login_err_unknown` | Sign-in failed for an unknown reason. | ورود به دلیلی نامشخص ناموفق بود. | ورود به دلیلی نامشخص ناموفق بود. |  |
| `login_diag_both_up` | Both Google and NEXORA answered a test just now. Try again; if it keeps failing, copy a diagnostics report. | هم گوگل و هم نکسورا همین الان به آزمایش پاسخ دادند. دوباره تلاش کنید؛ اگر باز هم شکست خورد، گزارش عیب‌یابی را کپی کنید. | هم گوگل و هم نکسورا همین الان به آزمایش پاسخ دادند. دوباره تلاش کنید؛ اگر باز هم شکست خورد، گزارش عیب‌یابی را کپی کنید. |  |
| `login_diag_google_down` | Google could not be reached from this network, but NEXORA can. Sign-in needs Google, so try another network. | از این شبکه به گوگل دسترسی نیست، اما به نکسورا هست. ورود به گوگل نیاز دارد؛ شبکهٔ دیگری را امتحان کنید. | از این شبکه به گوگل وصل شده نتوانستیم، اما به نکسورا وصل شدیم. ورود به گوگل ضرورت دارد؛ شبکهٔ دیگری را امتحان کنید. | **differs** |
| `login_diag_api_down` | Google is reachable, but the NEXORA server is not. Try another network or try later. | گوگل در دسترس است اما سرور نکسورا نیست. شبکهٔ دیگری را امتحان کنید یا بعداً تلاش کنید. | گوگل در دسترس است اما سرور نکسورا نیست. شبکهٔ دیگری را امتحان کنید یا بعداً تلاش کنید. |  |
| `login_diag_both_down` | Neither Google nor NEXORA could be reached. Your connection may be offline or heavily restricted. | نه به گوگل و نه به نکسورا دسترسی نبود. ممکن است اتصال شما قطع یا بسیار محدود باشد. | نه به گوگل وصل شده توانستیم و نه به نکسورا. ممکن است انترنت شما قطع یا بسیار محدود باشد. | **differs** |
| `login_offline_note` | If you were already signed in, NEXORA keeps your session and works again when the network returns; you do not need Google again until the session expires. | اگر قبلاً وارد شده بودید، نکسورا نشست شما را نگه می‌دارد و با بازگشت شبکه دوباره کار می‌کند؛ تا پایان اعتبار نشست دوباره به گوگل نیاز ندارید. | اگر قبلاً وارد شده بودید، نکسورا نشست شما را نگه می‌دارد و با بازگشت شبکه دوباره کار می‌کند؛ تا پایان اعتبار نشست دوباره به گوگل نیاز ندارید. |  |
| `diag_google_auth` | Google sign-in endpoint | نقطهٔ ورود گوگل | نقطهٔ ورود گوگل |  |
| `diag_google_certs` | Google key endpoint | نقطهٔ کلیدهای گوگل | نقطهٔ کلیدهای گوگل |  |
| `diag_fcm` | Firebase push connection | اتصال اعلان فوری فایربیس | اتصال اعلان فوری فایربیس |  |
| `diag_fcm_hint` | Connect-only result: a pass does not prove push delivery; use "Test call alerts". | فقط نتیجهٔ اتصال: موفقیت به معنای تحویل اعلان نیست؛ از «آزمایش هشدار تماس» استفاده کنید. | فقط نتیجهٔ اتصال: موفقیت به معنای تحویل اعلان نیست؛ از «آزمایش هشدار تماس» استفاده کنید. |  |
| `diag_ws` | Signaling (WebSocket) | سیگنالینگ (وب‌سوکت) | سیگنالینگ (وب‌سوکت) |  |
| `diag_providers` | Push providers | ارائه‌دهندگان اعلان | ارائه‌دهندگان اعلان |  |
| `diag_signed_out` | Sign in to run the checks that need your account. | برای اجرای بررسی‌هایی که به حساب شما نیاز دارند وارد شوید. | برای اجرای بررسی‌هایی که به حساب شما نیاز دارند وارد شوید. |  |
| `diag_testcall` | Test call setup with another device | آزمایش برقراری تماس با دستگاه دیگر | آزمایش برقراری تماس با دستگاه دیگر |  |
| `diag_testcall_hint` | Real signaling + ICE/TURN + DTLS session with the other phone, using no microphone or camera. Their phone asks them to accept. | نشست واقعی سیگنالینگ + ICE/TURN + DTLS با گوشی طرف مقابل، بدون میکروفون و دوربین. گوشی او از او می‌خواهد بپذیرد. | نشست واقعی سیگنالینگ + ICE/TURN + DTLS با موبایل طرف مقابل، بدون مایکروفون و کمره. موبایل او از او می‌خواهد قبول کند. | **differs** |
| `diag_testcall_user` | Their @username | @نام‌کاربری او | @نام‌کاربری او |  |
| `diag_testcall_start` | Start test | شروع آزمایش | شروع آزمایش |  |
| `push_provider` | Notification provider | ارائه‌دهندهٔ اعلان | ارائه‌دهندهٔ اعلان |  |
| `push_auto` | Automatic (use every available provider) | خودکار (استفاده از همهٔ ارائه‌دهندگان در دسترس) | خودکار (استفاده از همهٔ ارائه‌دهندگان در دسترس) |  |
| `push_fcm` | Google (FCM) | گوگل (FCM) | گوگل (FCM) |  |
| `push_hms` | Huawei Push Kit | هواوی Push Kit | هواوی Push Kit |  |
| `push_up` | UnifiedPush | UnifiedPush | UnifiedPush |  |
| `push_status_ok` | registered | ثبت شد | ثبت شد |  |
| `push_status_none` | not available | در دسترس نیست | موجود نیست | **differs** |
| `push_status_fail` | failed | ناموفق | ناموفق |  |
| `push_status_not_configured` | not configured in this build | در این نسخه پیکربندی نشده | در این نسخه پیکربندی نشده |  |
| `incoming_test` | Connectivity test request | درخواست آزمایش اتصال | درخواست آزمایش اتصال |  |
| `test_title` | Connectivity test | آزمایش اتصال | آزمایش اتصال |  |
| `test_waiting` | Setting up the connection… | در حال برقراری اتصال… | در حال برقراری اتصال… |  |
| `test_running` | Measuring… | در حال اندازه‌گیری… | در حال اندازه‌گیری… |  |
| `test_done` | Test finished | آزمایش پایان یافت | آزمایش پایان یافت |  |
| `test_setup` | Setup time | زمان برقراری | زمان برقراری |  |
| `test_path` | Network path | مسیر شبکه | مسیر شبکه |  |
| `test_direct` | Direct (peer-to-peer) | مستقیم (همتا به همتا) | مستقیم (همتا به همتا) |  |
| `test_relayed` | Relayed through the NEXORA TURN server | از طریق سرور TURN نکسورا | از طریق سرور TURN نکسورا |  |
| `test_rtt` | Round trip (min / avg / max) | رفت‌وبرگشت (کمینه / میانگین / بیشینه) | رفت‌وبرگشت (کمینه / میانگین / بیشینه) |  |
| `test_loss` | Lost test packets | بستهٔ آزمایشی ازدست‌رفته | بستهٔ آزمایشی ازدست‌رفته |  |
| `test_close` | Done | تمام | تمام |  |
| `test_note` | This confirms signaling, ICE/TURN and the encrypted transport between the two phones. It does not test microphone, speaker or camera: make a normal call for that. | این آزمایش سیگنالینگ، ICE/TURN و انتقال رمزنگاری‌شده بین دو گوشی را تأیید می‌کند. میکروفون، بلندگو و دوربین را آزمایش نمی‌کند؛ برای آن‌ها تماس معمولی بگیرید. | این آزمایش سیگنالینگ، ICE/TURN و انتقال رمزنگاری‌شده بین دو موبایل را تأیید می‌کند. مایکروفون، بلندگو و کمره را آزمایش نمی‌کند؛ برای آن‌ها تماس معمولی بگیرید. | **differs** |
| `test_kind` | Connectivity test | آزمایش اتصال | آزمایش اتصال |  |
| `continue_email` | Continue with email | ادامه با ایمیل | ادامه با ایمیل |  |
| `or_divider` | or | یا | یا |  |
| `email` | Email | ایمیل | ایمیل |  |
| `password` | Password | گذرواژه | رمز عبور | **differs** |
| `new_password` | New password | گذرواژه جدید | رمز عبور جدید | **differs** |
| `current_password` | Current password | گذرواژه فعلی | رمز عبور فعلی | **differs** |
| `sign_in` | Sign in | ورود | ورود |  |
| `create_account` | Create account | ساخت حساب | ساخت حساب |  |
| `forgot_password` | Forgot password? | گذرواژه را فراموش کرده‌اید؟ | رمز عبور را فراموش کرده‌اید؟ | **differs** |
| `password_hint` | At least 10 characters. A phrase you do not use anywhere else works best. | حداقل ۱۰ نویسه. بهتر است عبارتی باشد که در هیچ جای دیگر استفاده نمی‌کنید. | حداقل ۱۰ نویسه. بهتر است عبارتی باشد که در هیچ جای دیگر استفاده نمی‌کنید. |  |
| `email_invalid` | Enter a valid email address | یک نشانی ایمیل معتبر وارد کنید | یک نشانی ایمیل معتبر وارد کنید |  |
| `password_weak` | That password is too short, too common, or too similar to your email or name. | این گذرواژه کوتاه، رایج یا بیش از حد شبیه ایمیل یا نام شماست. | این رمز عبور کوتاه، عام یا بسیار شبیه ایمیل یا نام شماست. | **differs** |
| `check_email_title` | Check your email | ایمیل خود را بررسی کنید | ایمیل خود را بررسی کنید |  |
| `check_email_body` | We sent a confirmation link to {email}. Open it, then come back and sign in. This can take a few minutes: check spam too. Email delivery to some providers and networks can be unreliable. | پیوند تأیید را به {email} فرستادیم. آن را باز کنید، سپس برگردید و وارد شوید. ممکن است چند دقیقه طول بکشد؛ پوشه هرزنامه را هم ببینید. ارسال ایمیل به برخی سرویس‌دهنده‌ها و شبکه‌ها ممکن است ناپایدار باشد. | لینک تأیید را به {email} فرستادیم. آن را باز کنید، بعد برگردید و وارد شوید. ممکن است چند دقیقه را بگیرد؛ پوشهٔ هرزنامه را هم ببینید. فرستادن ایمیل به بعضی سرویس‌دهنده‌ها و شبکه‌ها ممکن است ناپایدار باشد. | **differs** |
| `resend` | Resend email | ارسال دوباره ایمیل | ارسال دوباره ایمیل |  |
| `resend_wait` | Resend in {s}s | ارسال دوباره تا {s} ثانیه دیگر | ارسال دوباره تا {s} ثانیه دیگر |  |
| `i_confirmed` | I confirmed: sign in | تأیید کردم؛ ورود | تأیید کردم؛ ورود |  |
| `have_token` | I have a code from the email | کدی از ایمیل دارم | کدی از ایمیل دارم |  |
| `token_label` | Code from the email | کد داخل ایمیل | کد داخل ایمیل |  |
| `token_hint` | Paste the long code that follows token= in the link | کد بلندی را که بعد از token= در پیوند آمده، جای‌گذاری کنید | کد درازی را که بعد از token= در لینک آمده، پیست کنید | **differs** |
| `verify` | Verify | تأیید | تأیید |  |
| `email_verified_ok` | Email confirmed. You can sign in now. | ایمیل تأیید شد. اکنون می‌توانید وارد شوید. | ایمیل تأیید شد. اکنون می‌توانید وارد شوید. |  |
| `token_invalid` | This code is invalid or has expired. | این کد نامعتبر است یا منقضی شده. | این کد نامعتبر است یا منقضی شده. |  |
| `err_credentials` | Wrong email or password. | ایمیل یا گذرواژه اشتباه است. | ایمیل یا رمز عبور اشتباه است. | **differs** |
| `err_unverified` | Confirm your email first (check your inbox and spam). | ابتدا ایمیل خود را تأیید کنید (صندوق ورودی و هرزنامه را ببینید). | ابتدا ایمیل خود را تأیید کنید (صندوق ورودی و هرزنامه را ببینید). |  |
| `err_throttled` | Too many attempts. Wait a few minutes and try again. | تلاش‌های بیش از حد. چند دقیقه صبر کنید و دوباره امتحان کنید. | تلاش‌های بیش از حد. چند دقیقه صبر کنید و دوباره امتحان کنید. |  |
| `err_email_server` | Could not reach the NEXORA server. Your session, if any, is unaffected. | به سرور نکسورا دسترسی نبود. نشست فعلی شما (در صورت وجود) تغییری نکرده است. | به سرور نکسورا دسترسی نبود. نشست فعلی شما (در صورت وجود) تغییری نکرده است. |  |
| `forgot_title` | Reset your password | بازنشانی گذرواژه | بازنشانی رمز عبور | **differs** |
| `forgot_sent` | If that address belongs to a NEXORA email account, a reset link is on its way. If the account uses Google sign-in, the email will say so. | اگر این نشانی متعلق به یک حساب ایمیلی نکسورا باشد، پیوند بازنشانی در راه است. اگر حساب با گوگل وارد می‌شود، ایمیل همین را می‌گوید. | اگر این آدرس به یک حساب ایمیلی نکسورا تعلق داشته باشد، لینک بازنشانی در راه است. اگر حساب با گوگل وارد می‌شود، ایمیل همین را می‌گوید. | **differs** |
| `reset_title` | Choose a new password | انتخاب گذرواژه جدید | انتخاب رمز عبور جدید | **differs** |
| `reset_done` | Password changed. Please sign in again. | گذرواژه تغییر کرد. لطفاً دوباره وارد شوید. | رمز عبور تغییر کرد. لطفاً دوباره وارد شوید. | **differs** |
| `send_link` | Send reset link | ارسال پیوند بازنشانی | ارسال پیوند بازنشانی |  |
| `save_password` | Save password | ذخیره گذرواژه | ذخیره رمز عبور | **differs** |
| `methods_title` | Sign-in methods | روش‌های ورود | روش‌های ورود |  |
| `method_google` | Google | گوگل | گوگل |  |
| `method_email` | Email and password | ایمیل و گذرواژه | ایمیل و گذرواژه |  |
| `method_on` | enabled | فعال | فعال |  |
| `method_off` | not set up | تنظیم نشده | تنظیم نشده |  |
| `link_email` | Add email sign-in | افزودن ورود با ایمیل | افزودن ورود با ایمیل |  |
| `link_email_sub` | Lets you sign in without Google. You must re-confirm with Google and verify the email address. | بدون گوگل هم می‌توانید وارد شوید. باید دوباره با گوگل تأیید کنید و نشانی ایمیل را تأیید کنید. | بدون گوگل هم می‌توانید وارد شوید. باید دوباره با گوگل تأیید کنید و نشانی ایمیل را تأیید کنید. |  |
| `link_google` | Add Google sign-in | افزودن ورود با گوگل | افزودن ورود با گوگل |  |
| `link_google_sub` | Needs your password and a Google sign-in. A Google account that already has its own NEXORA account cannot be merged. | به گذرواژه شما و ورود با گوگل نیاز دارد. حساب گوگلی که قبلاً حساب نکسورای خودش را دارد قابل ادغام نیست. | به گذرواژه شما و ورود با گوگل نیاز دارد. حساب گوگلی که قبلاً حساب نکسورای خودش را دارد قابل ادغام نیست. |  |
| `change_password` | Change password | تغییر گذرواژه | تغییر رمز عبور | **differs** |
| `password_changed` | Password changed. Other devices were signed out. | گذرواژه تغییر کرد. دستگاه‌های دیگر خارج شدند. | رمز عبور تغییر کرد. موبایل‌های دیگر خارج شدند. | **differs** |
| `devices_sessions` | Signed-in devices | دستگاه‌های وارد شده | دستگاه‌های وارد شده |  |
| `this_device` | this device | این دستگاه | این دستگاه |  |
| `sign_out_device` | Sign out | خروج | خروج |  |
| `sign_out_all` | Sign out everywhere | خروج از همه‌جا | خروج از همه‌جا |  |
| `test_email` | Send test email | ارسال ایمیل آزمایشی | ارسال ایمیل آزمایشی |  |
| `test_email_sub` | Checks that email from NEXORA reaches your mailbox. Reading it also requires that you can open your mailbox on your network. | بررسی می‌کند ایمیل نکسورا به صندوق شما می‌رسد. برای خواندن آن باید در شبکه خود به صندوق ایمیلتان دسترسی داشته باشید. | بررسی می‌کند ایمیل نکسورا به صندوق شما می‌رسد. برای خواندن آن باید در شبکه خود به صندوق ایمیلتان دسترسی داشته باشید. |  |
| `test_email_sent` | Test email sent. Check your inbox and spam. | ایمیل آزمایشی ارسال شد. صندوق ورودی و هرزنامه را ببینید. | ایمیل آزمایشی ارسال شد. صندوق ورودی و هرزنامه را ببینید. |  |
| `email_note_net` | Email sign-in needs a mailbox you can open on your network. For example, a Gmail address may be unreachable where Google is blocked. | ورود با ایمیل به صندوقی نیاز دارد که در شبکهٔ شما باز شود. برای نمونه، نشانی جیمیل ممکن است جایی که گوگل مسدود است در دسترس نباشد. | ورود با ایمیل به صندوقی نیاز دارد که در شبکهٔ شما باز شود. مثلاً آدرس جیمیل ممکن است در جایی که گوگل مسدود است قابل دسترس نباشد. | **differs** |
| `link_done` | Verification email sent. Open the link in it to finish. | ایمیل تأیید ارسال شد. برای پایان کار پیوند داخل آن را باز کنید. | ایمیل تأیید فرستاده شد. برای تکمیل، لینک داخل آن را باز کنید. | **differs** |
| `google_in_use` | That Google account already has its own NEXORA account; accounts are never merged automatically. | این حساب گوگل قبلاً حساب نکسورای خودش را دارد؛ حساب‌ها هرگز خودکار ادغام نمی‌شوند. | این حساب گوگل قبلاً حساب نکسورای خودش را دارد؛ حساب‌ها هرگز خودکار ادغام نمی‌شوند. |  |
| `existing_email_hint` | An email account already uses this address. NEXORA never merges accounts automatically: to have one account, sign in with email and add Google under Settings → Sign-in methods. | حسابی با ایمیل همین نشانی وجود دارد. نکسورا هرگز حساب‌ها را خودکار ادغام نمی‌کند: برای داشتن یک حساب، با ایمیل وارد شوید و گوگل را در تنظیمات ← روش‌های ورود اضافه کنید. | حسابی با ایمیل همین نشانی وجود دارد. نکسورا هرگز حساب‌ها را خودکار ادغام نمی‌کند: برای داشتن یک حساب، با ایمیل وارد شوید و گوگل را در تنظیمات ← روش‌های ورود اضافه کنید. |  |
| `display_name_optional` | Display name (optional) | نام نمایشی (اختیاری) | نام نمایشی (اختیاری) |  |
| `cancel_ok` | OK | تأیید | تأیید |  |
| `wrong_password` | Wrong password. | گذرواژه اشتباه است. | رمز عبور اشتباه است. | **differs** |

Total keys: 266; Dari overrides: 55. **Highest-priority rows for native review:** sign-in failure explanations, password/e-mail/recovery messages (V5: `err_*`, `forgot_*`, `reset_*`, `check_email_*`, `link_*`), push/diagnostics advice, and the e-mail templates in `backend/app/mail_templates.py` and the web pages in `backend/app/auth_email.py` (not in this table).
