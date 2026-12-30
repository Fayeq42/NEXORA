"""Password policy + Argon2id hashing (argon2-cffi, imported lazily). Policy follows NIST SP 800-63B ideas:
length over composition rules, a block-list of common passwords, no truncation, Unicode normalisation."""
import os, unicodedata

MIN_LEN, MAX_LEN = 10, 128
COMMON = frozenset("""password password1 password12 password123 passw0rd 1234567890 12345678910 123456789012 qwertyuiop qwerty123456 qwertyuiop123
iloveyou123 letmein123 welcome123 admin12345 administrator abc1234567 1q2w3e4r5t 1qaz2wsx3edc 0123456789 9876543210 11111111111 aaaaaaaaaa
zxcvbnm123 asdfghjkl1 asdfghjkl123 monkey1234 dragon1234 football123 baseball123 superman123 trustno1234 nexora1234 nexora12345 nexorapassword
mypassword1 mypassword123 changeme123 iloveyou1234 princess123 sunshine123 whatever123 freedom123 starwars123 passpass12 test123456 testtest12
""".split())

def normalize(pw: str) -> str: return unicodedata.normalize("NFKC", pw)

def check_policy(password: str, email: str = "", display_name: str = "") -> list[str]:
    """-> list of machine-readable reasons (empty = acceptable). Reasons never echo the password."""
    pw, bad = normalize(password), []
    if len(pw) < MIN_LEN: bad.append("too_short")
    if len(pw) > MAX_LEN: bad.append("too_long")
    low = pw.lower()
    if low in COMMON or low.rstrip("0123456789!") in COMMON: bad.append("common")
    if len(set(pw)) < 4: bad.append("repetitive")
    local = (email or "").split("@")[0].lower()
    if len(local) >= 4 and local in low: bad.append("contains_email")
    if display_name and len(display_name.strip()) >= 4 and display_name.strip().lower() in low: bad.append("contains_name")
    return bad

def _params() -> dict:
    g = os.environ.get
    return dict(time_cost=int(g("ARGON2_TIME_COST", "3")), memory_cost=int(g("ARGON2_MEMORY_KIB", "65536")), parallelism=int(g("ARGON2_PARALLELISM", "2")))

_hasher = None
def _h():
    global _hasher
    if _hasher is None:
        from argon2 import PasswordHasher, Type
        _hasher = PasswordHasher(type=Type.ID, **_params())
    return _hasher

def hash_password(password: str) -> str: return _h().hash(normalize(password))

def verify_password(stored_hash: str, password: str) -> bool:
    from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
    try: return _h().verify(stored_hash, normalize(password))
    except (VerifyMismatchError, VerificationError, InvalidHashError): return False

def needs_rehash(stored_hash: str) -> bool:
    try: return _h().check_needs_rehash(stored_hash)
    except Exception: return False

_dummy = None
def dummy_hash() -> str:
    """Verified against when an account does not exist, so response time does not reveal which e-mails are registered."""
    global _dummy
    if _dummy is None: _dummy = _h().hash("nexora-dummy-password-for-timing")
    return _dummy
