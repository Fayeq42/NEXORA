import 'package:flutter/cupertino.dart' show CupertinoLocalizations;   // not exported by material.dart
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'strings_v3.dart';
import 'strings_v4.dart';
import 'strings_v5.dart';

const supportedLocales = [Locale('en'), Locale('fa'), Locale('prs')];
const localeNames = {'en': 'English', 'fa': 'فارسی', 'prs': 'دری'};

const _en = <String, String>{
  'tagline': 'Call anyone, anywhere', 'welcome_sub': 'Private internet voice and video calls across borders.',
  'get_started': 'Get started', 'continue_google': 'Continue with Google', 'login_title': 'Sign in',
  'login_hint': 'Use your Google account. NEXORA never sees your Google password.',
  'signing_in': 'Signing in…', 'login_failed': 'Sign-in failed. Check your connection and try again.',
  'account_created': 'Your account is ready', 'welcome_user': 'Welcome, {name}',
  'account_created_sub': 'We created your NEXORA account from your Google profile. Your email stays private.',
  'continue': 'Continue', 'username_setup': 'Choose your username',
  'username_hint': '3–32 characters: lowercase letters, numbers, underscore',
  'username_taken': 'That username is already taken', 'username_invalid': 'Use 3–32 lowercase letters, numbers or underscores',
  'keep_username': 'Keep {u}', 'save': 'Save', 'saved': 'Saved', 'cancel': 'Cancel', 'confirm': 'Confirm', 'retry': 'Retry',
  'error_generic': 'Something went wrong. Please try again.', 'error_network': 'Cannot reach the server',
  'home': 'Home', 'contacts': 'Contacts', 'search': 'Search', 'settings': 'Settings', 'profile': 'Profile',
  'recents': 'Recent calls', 'see_all': 'See all', 'search_hint': 'Search by @username',
  'search_prompt': 'Type at least 2 characters to find people by username.', 'no_results': 'No users found',
  'no_contacts': 'No contacts yet. Search for a username and add them.', 'no_calls': 'No calls yet',
  'call_history': 'Call history', 'display_name': 'Display name', 'status_label': 'Status', 'username': 'Username',
  'change_photo': 'Change photo', 'edit_profile': 'Edit profile', 'voice_call': 'Voice call', 'video_call': 'Video call',
  'add_contact': 'Add to contacts', 'remove_contact': 'Remove from contacts', 'block_user': 'Block', 'unblock': 'Unblock',
  'blocked_users': 'Blocked users', 'no_blocked': 'You have not blocked anyone', 'user_blocked_note': 'You blocked this user',
  'online': 'Online', 'last_seen': 'Last seen {t}', 'user_details': 'User details',
  'calling': 'Calling…', 'ringing': 'Ringing…', 'connecting': 'Connecting…', 'connected': 'Connected',
  'reconnecting': 'Reconnecting…', 'poor_connection': 'Poor connection', 'call_ended': 'Call ended',
  'declined': 'Call declined', 'busy': 'User is busy', 'no_answer': 'No answer', 'unreachable': 'User is offline',
  'unavailable': 'This user cannot take your call', 'call_failed': 'Call failed', 'missed_call': 'Missed call',
  'incoming_voice': 'Incoming voice call', 'incoming_video': 'Incoming video call', 'accept': 'Accept', 'decline': 'Decline',
  'end_call': 'End call', 'mute': 'Mute', 'unmute': 'Unmute', 'speaker': 'Speaker', 'earpiece': 'Phone', 'bluetooth': 'Bluetooth',
  'wired': 'Headset', 'audio_output': 'Audio output', 'camera': 'Camera', 'camera_off': 'Camera off', 'flip_camera': 'Flip camera',
  'missed': 'Missed', 'outgoing': 'Outgoing', 'incoming': 'Incoming', 'rejected': 'Declined', 'busy_c': 'Busy', 'call_back': 'Call back',
  'perm_needed': 'Microphone and camera permission is needed for calls.', 'open_settings': 'Open settings',
  'privacy': 'Privacy', 'searchable': 'Appear in search', 'searchable_sub': 'Others can find you by username',
  'show_last_seen': 'Show last seen and online status', 'who_can_call': 'Who can call me', 'everyone': 'Everyone',
  'contacts_only': 'Contacts only', 'language': 'Language', 'logout': 'Sign out', 'delete_account': 'Delete account',
  'delete_confirm': 'This permanently deletes your account, contacts and call history. This cannot be undone.',
  'diagnostics': 'Network diagnostics', 'run_test': 'Run test', 'diag_api': 'Server reachable', 'diag_signaling': 'Signaling connection',
  'diag_ice_config': 'STUN/TURN configuration', 'diag_stun': 'STUN (direct path)', 'diag_turn': 'TURN relay',
  'diag_running': 'Testing…', 'diag_pass': 'OK', 'diag_fail': 'Failed',
  'diag_hint_turn': 'If TURN fails, calls between restrictive networks may not connect.',
  'live_stats': 'Live call statistics', 'rtt': 'Round trip', 'loss': 'Packet loss', 'bitrate': 'Bitrate',
  'about': 'About NEXORA', 'version': 'Version', 'about_text': 'NEXORA makes one-to-one voice and video calls over the internet.',
  'e2ee_note': 'Calls are encrypted in transit (DTLS-SRTP). NEXORA does not provide end-to-end encryption: the server handles call setup.',
  'call_alerts': 'Call alerts on the lock screen', 'fs_ok': 'Full-screen call alerts are allowed', 'fs_allow': 'Allow full-screen call alerts',
  'push_off': 'Push notifications are not configured, so calls only ring while the app is open.',
  'reconnect_banner': 'Reconnecting to server…', 'you': 'You', 'ok': 'OK', 'minutes_short': 'min',
};

const _fa = <String, String>{
  'tagline': 'با هر کسی، در هر جا تماس بگیرید', 'welcome_sub': 'تماس صوتی و تصویری اینترنتی و خصوصی در سراسر جهان.',
  'get_started': 'شروع', 'continue_google': 'ادامه با گوگل', 'login_title': 'ورود',
  'login_hint': 'از حساب گوگل خود استفاده کنید. نکسورا هرگز رمز عبور گوگل شما را نمی‌بیند.',
  'signing_in': 'در حال ورود…', 'login_failed': 'ورود ناموفق بود. اتصال خود را بررسی و دوباره تلاش کنید.',
  'account_created': 'حساب شما آماده است', 'welcome_user': 'خوش آمدید، {name}',
  'account_created_sub': 'حساب نکسورا را از روی نمایه گوگل شما ساختیم. ایمیل شما خصوصی می‌ماند.',
  'continue': 'ادامه', 'username_setup': 'نام کاربری خود را انتخاب کنید',
  'username_hint': '۳ تا ۳۲ نویسه: حروف کوچک انگلیسی، عدد و زیرخط',
  'username_taken': 'این نام کاربری قبلاً گرفته شده است', 'username_invalid': '۳ تا ۳۲ حرف کوچک انگلیسی، عدد یا زیرخط وارد کنید',
  'keep_username': 'نگه داشتن {u}', 'save': 'ذخیره', 'saved': 'ذخیره شد', 'cancel': 'انصراف', 'confirm': 'تأیید', 'retry': 'تلاش دوباره',
  'error_generic': 'مشکلی پیش آمد. دوباره تلاش کنید.', 'error_network': 'اتصال به سرور ممکن نیست',
  'home': 'خانه', 'contacts': 'مخاطبین', 'search': 'جستجو', 'settings': 'تنظیمات', 'profile': 'نمایه',
  'recents': 'تماس‌های اخیر', 'see_all': 'مشاهده همه', 'search_hint': 'جستجو با @نام‌کاربری',
  'search_prompt': 'برای یافتن افراد، حداقل ۲ نویسه از نام کاربری را بنویسید.', 'no_results': 'کاربری پیدا نشد',
  'no_contacts': 'هنوز مخاطبی ندارید. نام کاربری را جستجو و اضافه کنید.', 'no_calls': 'هنوز تماسی نداشته‌اید',
  'call_history': 'تاریخچه تماس‌ها', 'display_name': 'نام نمایشی', 'status_label': 'وضعیت', 'username': 'نام کاربری',
  'change_photo': 'تغییر عکس', 'edit_profile': 'ویرایش نمایه', 'voice_call': 'تماس صوتی', 'video_call': 'تماس تصویری',
  'add_contact': 'افزودن به مخاطبین', 'remove_contact': 'حذف از مخاطبین', 'block_user': 'مسدود کردن', 'unblock': 'رفع مسدودی',
  'blocked_users': 'کاربران مسدود', 'no_blocked': 'کسی را مسدود نکرده‌اید', 'user_blocked_note': 'این کاربر را مسدود کرده‌اید',
  'online': 'آنلاین', 'last_seen': 'آخرین بازدید {t}', 'user_details': 'جزئیات کاربر',
  'calling': 'در حال تماس…', 'ringing': 'در حال زنگ خوردن…', 'connecting': 'در حال اتصال…', 'connected': 'متصل شد',
  'reconnecting': 'در حال اتصال مجدد…', 'poor_connection': 'اتصال ضعیف', 'call_ended': 'تماس پایان یافت',
  'declined': 'تماس رد شد', 'busy': 'کاربر مشغول است', 'no_answer': 'پاسخ نداد', 'unreachable': 'کاربر آفلاین است',
  'unavailable': 'این کاربر نمی‌تواند تماس شما را بپذیرد', 'call_failed': 'تماس ناموفق بود', 'missed_call': 'تماس بی‌پاسخ',
  'incoming_voice': 'تماس صوتی ورودی', 'incoming_video': 'تماس تصویری ورودی', 'accept': 'پذیرفتن', 'decline': 'رد کردن',
  'end_call': 'پایان تماس', 'mute': 'بی‌صدا', 'unmute': 'باصدا', 'speaker': 'بلندگو', 'earpiece': 'گوشی', 'bluetooth': 'بلوتوث',
  'wired': 'هدست', 'audio_output': 'خروجی صدا', 'camera': 'دوربین', 'camera_off': 'دوربین خاموش', 'flip_camera': 'چرخاندن دوربین',
  'missed': 'بی‌پاسخ', 'outgoing': 'خروجی', 'incoming': 'ورودی', 'rejected': 'ردشده', 'busy_c': 'مشغول', 'call_back': 'تماس مجدد',
  'perm_needed': 'برای تماس، دسترسی به میکروفون و دوربین لازم است.', 'open_settings': 'باز کردن تنظیمات',
  'privacy': 'حریم خصوصی', 'searchable': 'نمایش در جستجو', 'searchable_sub': 'دیگران می‌توانند با نام کاربری شما را پیدا کنند',
  'show_last_seen': 'نمایش آخرین بازدید و وضعیت آنلاین', 'who_can_call': 'چه کسی می‌تواند با من تماس بگیرد', 'everyone': 'همه',
  'contacts_only': 'فقط مخاطبین', 'language': 'زبان', 'logout': 'خروج از حساب', 'delete_account': 'حذف حساب',
  'delete_confirm': 'حساب، مخاطبین و تاریخچه تماس شما برای همیشه حذف می‌شود و بازگشت‌پذیر نیست.',
  'diagnostics': 'عیب‌یابی شبکه', 'run_test': 'اجرای آزمایش', 'diag_api': 'دسترسی به سرور', 'diag_signaling': 'اتصال سیگنالینگ',
  'diag_ice_config': 'پیکربندی STUN/TURN', 'diag_stun': 'STUN (مسیر مستقیم)', 'diag_turn': 'رله TURN',
  'diag_running': 'در حال آزمایش…', 'diag_pass': 'سالم', 'diag_fail': 'ناموفق',
  'diag_hint_turn': 'اگر TURN ناموفق باشد، تماس بین شبکه‌های محدودشده ممکن است برقرار نشود.',
  'live_stats': 'آمار زنده تماس', 'rtt': 'تأخیر رفت‌وبرگشت', 'loss': 'افت بسته', 'bitrate': 'نرخ بیت',
  'about': 'درباره نکسورا', 'version': 'نسخه', 'about_text': 'نکسورا تماس صوتی و تصویری یک‌به‌یک را از طریق اینترنت برقرار می‌کند.',
  'e2ee_note': 'تماس‌ها هنگام انتقال رمزنگاری می‌شوند (DTLS-SRTP). نکسورا رمزنگاری سرتاسری ارائه نمی‌دهد؛ سرور برقراری تماس را مدیریت می‌کند.',
  'call_alerts': 'هشدار تماس در صفحه قفل', 'fs_ok': 'هشدار تماس تمام‌صفحه مجاز است', 'fs_allow': 'اجازه هشدار تماس تمام‌صفحه',
  'push_off': 'اعلان‌های فوری پیکربندی نشده‌اند؛ تماس‌ها فقط هنگام باز بودن برنامه زنگ می‌خورند.',
  'reconnect_banner': 'در حال اتصال مجدد به سرور…', 'you': 'شما', 'ok': 'تأیید', 'minutes_short': 'دقیقه',
};

// Dari (Afghan Persian): shares most vocabulary with Persian; these are Dari wording choices.
// NEEDS REVIEW BY A NATIVE DARI SPEAKER before release.
const _prsOverrides = <String, String>{
  'privacy': 'محرمیت', 'accept': 'قبول کردن', 'no_answer': 'جواب نداد', 'ringing': 'زنگ می‌خورد…', 'calling': 'در حال زنگ زدن…',
  'tagline': 'با هر کسی، در هر جای دنیا صحبت کنید', 'contacts': 'مخاطبین', 'search_prompt': 'برای پیدا کردن کاربران، حداقل ۲ حرف از نام کاربری را بنویسید.',
  'block_user': 'مسدود کردن', 'declined': 'تماس رد شد', 'unreachable': 'کاربر آنلاین نیست', 'logout': 'بیرون شدن از حساب',
  'delete_confirm': 'حساب، مخاطبین و تاریخچهٔ تماس‌های شما برای همیشه پاک می‌شود و دوباره برگردانده نمی‌شود.', 'delete_account': 'پاک کردن حساب',
  'battery_sub': 'سازنده‌های موبایل ممکن است هشدار تماس برنامه‌های بهینه‌شده را به تأخیر بیندازند یا مسدود کنند. برای بررسی فشار دهید.', 'push_test_fail': 'اعلان فوری نرسید. تماس‌ها فقط وقتی نکسورا باز است زنگ می‌خورند.', 'adv_no_relay': 'به هیچ سرور رله وصل شده نتوانستیم. تماس‌ها فقط وقتی برقرار می‌شوند که مسیر مستقیم موجود باشد، که در شبکه‌های محدود قابل اعتماد نیست. شبکهٔ دیگری را امتحان کنید (وای‌فای یا انترنت موبایل).', 'adv_no_signal': 'از این شبکه به سرور نکسورا وصل شده نتوانستیم.', 'report_sent': 'گزارش فرستاده شد (بدون معلومات شخصی)', 'send_report': 'فرستادن گزارش به نکسورا', 'push_test_running': 'در حال فرستادن آزمایش…', 'perm_needed': 'برای تماس، اجازهٔ استفاده از مایکروفون و کمره لازم است.', 'camera': 'کمره', 'camera_off': 'کمره خاموش', 'flip_camera': 'برگرداندن کمره',
  'error_generic': 'مشکلی پیش آمد. لطفاً دوباره کوشش کنید.', 'retry': 'دوباره کوشش کنید', 'no_calls': 'تا هنوز تماسی نداشته‌اید',
};

final Map<String, Map<String, String>> kStrings = {
  'en': {..._en, ...enV3, ...enV4, ...enV5},
  'fa': {..._fa, ...faV3, ...faV4, ...faV5},
  'prs': {..._fa, ...faV3, ...faV4, ...faV5, ..._prsOverrides, ...prsV4, ...prsV5},
};

class AppStrings {
  final Locale locale;
  AppStrings(this.locale);
  static AppStrings of(BuildContext c) => Localizations.of<AppStrings>(c, AppStrings) ?? AppStrings(const Locale('en'));
  static const delegate = _Delegate();

  String t(String key, [Map<String, String>? p]) {
    var s = kStrings[locale.languageCode]?[key] ?? _en[key] ?? key;
    p?.forEach((k, v) => s = s.replaceAll('{$k}', v));
    return s;
  }
}

class _Delegate extends LocalizationsDelegate<AppStrings> {
  const _Delegate();
  @override bool isSupported(Locale l) => kStrings.containsKey(l.languageCode);
  @override Future<AppStrings> load(Locale l) => SynchronousFuture(AppStrings(l));
  @override bool shouldReload(_) => false;
}

extension Tr on BuildContext {
  String tr(String key, [Map<String, String>? p]) => AppStrings.of(this).t(key, p);
}

/// Flutter ships no Material/Widgets/Cupertino localizations for Dari ('prs'), so we reuse Persian
/// ('fa') for them. That also yields the correct right-to-left text direction.
class _PrsFallback<T> extends LocalizationsDelegate<T> {
  final LocalizationsDelegate<T> inner;
  const _PrsFallback(this.inner);
  @override bool isSupported(Locale l) => l.languageCode == 'prs' || inner.isSupported(l);
  @override Future<T> load(Locale l) => inner.load(l.languageCode == 'prs' ? const Locale('fa') : l);
  @override bool shouldReload(covariant LocalizationsDelegate<T> old) => false;
}

final List<LocalizationsDelegate<dynamic>> appDelegates = [
  AppStrings.delegate,
  const _PrsFallback<MaterialLocalizations>(GlobalMaterialLocalizations.delegate),
  const _PrsFallback<WidgetsLocalizations>(GlobalWidgetsLocalizations.delegate),
  const _PrsFallback<CupertinoLocalizations>(GlobalCupertinoLocalizations.delegate),
];
