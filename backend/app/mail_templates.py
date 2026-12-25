"""Plain-text e-mail templates in English, Persian and Dari. stdlib only. Persian/Dari wording needs native review."""
T = {
 "verify": {
  "en": ("Confirm your NEXORA e-mail address", "Hello{name},\n\nConfirm this e-mail address for your NEXORA account:\n{link}\n\nThe link works once and expires in {hours} hours. If you did not create this account, ignore this message.\n"),
  "fa": ("تأیید نشانی ایمیل نکسورا", "سلام{name}،\n\nبرای تأیید این نشانی ایمیل در حساب نکسورا، پیوند زیر را باز کنید:\n{link}\n\nاین پیوند یک‌بار مصرف است و تا {hours} ساعت اعتبار دارد. اگر شما این حساب را نساخته‌اید، این پیام را نادیده بگیرید.\n"),
  "prs": ("تأیید آدرس ایمیل نکسورا", "سلام{name}،\n\nبرای تأیید این آدرس ایمیل در حساب نکسورا، لینک زیر را باز کنید:\n{link}\n\nاین لینک یک‌بار کار می‌کند و تا {hours} ساعت اعتبار دارد. اگر شما این حساب را نساخته‌اید، این پیام را نادیده بگیرید.\n")},
 "reset": {
  "en": ("Reset your NEXORA password", "Hello{name},\n\nSomeone asked to reset the password of your NEXORA account. To choose a new password open:\n{link}\n\nThe link works once and expires in {minutes} minutes. If this was not you, ignore this message: your password has not changed.\n"),
  "fa": ("بازنشانی گذرواژه نکسورا", "سلام{name}،\n\nدرخواست بازنشانی گذرواژه حساب نکسورای شما ثبت شد. برای انتخاب گذرواژه جدید این پیوند را باز کنید:\n{link}\n\nپیوند یک‌بار مصرف است و تا {minutes} دقیقه اعتبار دارد. اگر این درخواست از شما نبوده، پیام را نادیده بگیرید؛ گذرواژه شما تغییری نکرده است.\n"),
  "prs": ("بازنشانی رمز عبور نکسورا", "سلام{name}،\n\nدرخواست بازنشانی رمز عبور حساب نکسورای شما ثبت شد. برای انتخاب رمز عبور جدید این لینک را باز کنید:\n{link}\n\nلینک یک‌بار کار می‌کند و تا {minutes} دقیقه اعتبار دارد. اگر این درخواست از شما نبوده، پیام را نادیده بگیرید؛ رمز عبور شما تغییر نکرده است.\n")},
 "changed": {
  "en": ("Your NEXORA password was changed", "Hello{name},\n\nThe password of your NEXORA account was just changed and you were signed out on all devices. If this was not you, reset your password immediately and contact support.\n"),
  "fa": ("گذرواژه نکسورا تغییر کرد", "سلام{name}،\n\nگذرواژه حساب نکسورای شما همین الان تغییر کرد و از همه دستگاه‌ها خارج شدید. اگر این کار از شما نبوده، فوراً گذرواژه را بازنشانی کنید و با پشتیبانی تماس بگیرید.\n"),
  "prs": ("رمز عبور نکسورا تغییر کرد", "سلام{name}،\n\nرمز عبور حساب نکسورای شما همین حالا تغییر کرد و از همه دستگاه‌ها بیرون شدید. اگر این کار از شما نبوده، فوراً رمز عبور را بازنشانی کنید و با پشتیبانی تماس بگیرید.\n")},
 "exists": {
  "en": ("About your NEXORA registration", "Hello,\n\nSomeone tried to create a NEXORA account with this e-mail address, but one already exists. If it was you, sign in{google}, or use \"Forgot password\" in the app. If not, no action is needed.\n"),
  "fa": ("درباره ثبت‌نام شما در نکسورا", "سلام،\n\nکسی تلاش کرد با این ایمیل در نکسورا حساب بسازد، اما حسابی از قبل وجود دارد. اگر خودتان بودید، وارد شوید{google} یا در برنامه «فراموشی گذرواژه» را بزنید. در غیر این صورت کاری لازم نیست.\n"),
  "prs": ("درباره ثبت‌نام شما در نکسورا", "سلام،\n\nکسی کوشید با این ایمیل در نکسورا حساب بسازد، اما حسابی از قبل موجود است. اگر خودتان بودید، وارد شوید{google} یا در برنامه «فراموشی رمز عبور» را بزنید. در غیر این صورت کاری لازم نیست.\n")},
 "test": {
  "en": ("NEXORA e-mail delivery test", "This is a test message from NEXORA. If you can read it, e-mail delivery to this address works from our server.\n"),
  "fa": ("آزمایش ارسال ایمیل نکسورا", "این یک پیام آزمایشی از نکسورا است. اگر آن را می‌خوانید، ارسال ایمیل از سرور ما به این نشانی کار می‌کند.\n"),
  "prs": ("آزمایش ارسال ایمیل نکسورا", "این یک پیام آزمایشی از نکسورا است. اگر آن را می‌خوانید، ارسال ایمیل از سرور ما به این آدرس کار می‌کند.\n")},
}
GOOGLE = {"en": " with Google", "fa": " با گوگل", "prs": " با گوگل"}

def render(purpose: str, lang: str = "en", *, link: str = "", name: str = "", hours: int = 24, minutes: int = 30, google: bool = False) -> tuple[str, str]:
    lang = lang if lang in ("en", "fa", "prs") else "en"
    subject, body = T[purpose][lang]
    clean = lambda s: " ".join(str(s).split())[:80]   # no line breaks or long text can be injected via the display name
    body = body.format(name=(" " + clean(name)) if name else "", link=link, hours=hours, minutes=minutes, google=GOOGLE[lang] if google else "")
    return subject, body
