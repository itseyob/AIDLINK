"""Password hashing and account helpers for AidLink desktop."""
import hashlib
import hmac
import os

ITERATIONS = 310000
ROLES = {"requester", "donor"}


def hash_password(password):
    if not isinstance(password, str) or len(password) < 10 or len(password) > 128:
        raise ValueError("Password must be between 10 and 128 characters.")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return "pbkdf2_sha256" + "$" + str(ITERATIONS) + "$" + salt.hex() + "$" + digest.hex()


def verify_password(password, encoded):
    try:
        scheme, rounds, salt_hex, digest_hex = encoded.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds)
        ).hex()
        return hmac.compare_digest(candidate, digest_hex)
    except (ValueError, TypeError, AttributeError):
        return False


def register(full_name, email, password, role, language="English"):
    import database as db
    full_name, email = str(full_name).strip(), str(email).strip().lower()
    if not full_name or len(full_name) > 100:
        raise ValueError("Enter a name of 1 to 100 characters.")
    if "@" not in email or len(email) > 254:
        raise ValueError("Enter a valid email address.")
    if role not in ROLES:
        raise ValueError("Choose Requester or Donor.")
    if db.get_user_by_email(email):
        raise ValueError("An account with this email already exists.")
    return db.create_user(full_name, email, hash_password(password), role, language)


def login(email, password, selected_role=None):
    import database as db
    user = db.get_user_by_email(email)
    if not user or not user.get("is_active") or not verify_password(password, user["password_hash"]):
        return None
    if selected_role and user["role"] != selected_role:
        return None
    user.pop("password_hash", None)
    return user


def create_first_admin(full_name, email, password):
    import database as db
    if db.count_admin_users():
        raise ValueError("An administrator account has already been configured.")
    if db.get_user_by_email(email):
        raise ValueError("An account with this email already exists.")
    return db.create_user(full_name, email, hash_password(password), "admin", "English")
