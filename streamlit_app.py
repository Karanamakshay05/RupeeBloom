"""Streamlit entry point. The bundled React component never receives database secrets."""
from concurrent.futures import Future, ThreadPoolExecutor
from http.client import HTTPSConnection
import json
import logging
import re
from threading import BoundedSemaphore
from pathlib import Path
import time
import uuid

import streamlit as st
import streamlit.components.v1 as components

import store

# A warm Streamlit worker can retain the pre-verification module during a code update.
if not callable(getattr(store.Store, "verify_signup", None)):
    import importlib
    importlib.reload(store)

st.set_page_config(page_title="RupeeBloom", page_icon="🌱", layout="wide")
ROOT = Path(__file__).resolve().parent
dashboard = components.declare_component("rupeebloom",path=str(ROOT/"frontend"/"build"))
state = st.session_state


@st.cache_resource
def _open_store(version, _url, _key, _admin):
    # Version the cached instance independently of changes to this factory.
    return store.Store(_url, _key, _admin)


def repository():
    config = (st.secrets["DATABASE_URL"], st.secrets["VAULT_KEY"], st.secrets["ADMIN_CODE"])
    # Keep the actual credentials out of the cache key, but notice rotated settings.
    from hashlib import sha256
    version = sha256(json.dumps(config).encode()).hexdigest()
    return _open_store(("signup-v1", version), *config)


def leave():
    state.clear()
    st.rerun()


def start(uid):
    state.clear()
    state.uid = uid
    state.component = uuid.uuid4().hex
    state.last = time.time()
    st.rerun()


@st.cache_resource
def outbox():
    # Keep provider latency out of the UI. Bound concurrent requests and queued work.
    return ThreadPoolExecutor(max_workers=2), BoundedSemaphore(12)


def send_mail(api_key, sender, address, subject, message, purpose, reference):
    content = {
        "sender": {"name": "RupeeBloom", "email": sender.strip()},
        "to": [{"email": address}], "subject": subject, "textContent": message,
    }
    connection = HTTPSConnection("api.brevo.com", timeout=10)
    try:
        connection.request("POST", "/v3/smtp/email", json.dumps(content),
                           {"api-key": api_key.strip(), "Content-Type": "application/json",
                            "Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 201:
            logging.warning("RupeeBloom %s %s Brevo HTTP %s", purpose, reference, response.status)
            raise RuntimeError("Provider rejected message")
        logging.info("RupeeBloom %s %s Brevo accepted", purpose, reference)
    finally:
        connection.close()


def signup(details=None):
    key = st.secrets.get("BREVO_API_KEY", "").strip()
    sender = st.secrets.get("RESET_FROM_EMAIL", "").strip()
    if not key or not sender:
        st.error("Registration needs email verification. Ask the owner to configure email delivery.")
        return
    reference = uuid.uuid4().hex[:12]

    def deliver(address, code):
        send_mail(key, sender, address, "Verify your RupeeBloom email",
                  f"Your RupeeBloom registration code is {code}. It expires in 10 minutes. "
                  "Enter it in the original registration tab. Never share this code. "
                  "If you did not request an account, ignore this email.",
                  "signup", reference)
    try:
        with st.spinner("Sending verification email…"):
            db = repository()
            if details is None:
                db.send_signup(state.pending_signup, deliver)
                state.resent_signup = True
            else:
                state.pending_signup = db.begin_signup(*details, deliver)
    except ValueError as error:
        st.error(str(error))
    except Exception as exc:
        logging.warning("RupeeBloom signup %s failed (%s)", reference, type(exc).__name__)
        st.error("Could not send your code. Wait a minute and try again.")
        st.caption(f"Request reference · {reference}")
    else:
        st.rerun()


def verify_email():
    st.subheader("Verify your email")
    if state.pop("resent_signup", False):
        st.success("New code sent. Use the latest email.")
    st.text("Code sent to " + state.pending_signup["email"])
    st.caption("Keep this tab open. Check your inbox and spam folder. Only the latest code works, "
               "for 10 minutes and up to five attempts.")
    with st.form("verify_signup", clear_on_submit=True):
        token = st.text_input("8-digit verification code", autocomplete="one-time-code",
                              max_chars=8, type="password")
        submit = st.form_submit_button("Verify and create account", type="primary", width="stretch")
    if submit:
        try:
            session = repository().verify_signup(state.pending_signup, token)
        except ValueError as error:
            st.error(str(error))
        except Exception as exc:
            logging.warning("RupeeBloom signup verification failed (%s)", type(exc).__name__)
            st.error("Could not complete registration. Try again or sign in if already registered.")
        else:
            start(session)
    if st.button("Resend code", width="stretch"):
        signup()
    st.caption("Wait 60 seconds between codes. Limit of three requests per hour.")
    if st.button("Change email or return to sign in", width="stretch"):
        leave()


def request_email(db, email, api_key, sender, reference):
    """Wait for storage, keeping the mail provider's timing off the public screen."""
    pool, slots = outbox()
    if not slots.acquire(blocking=False):
        raise RuntimeError("Recovery service busy")

    stored = Future()
    started = time.monotonic()

    def deliver(address, code):
        # Store.request_reset calls this only AFTER the recovery row commits.
        stored.set_result(None)
        send_mail(api_key, sender, address, "Your RupeeBloom password reset code",
                  f"Your RupeeBloom password reset code is {code}. It expires in 10 minutes. "
                  "Use it only in the app. Do not share it. If you did not request this, "
                  "ignore the message. Your password has not changed.", "reset", reference)

    def process():
        try:
            db.request_reset(email, deliver)
            if not stored.done():
                # Also use the neutral acknowledgement for unknown and throttled accounts.
                logging.info("RupeeBloom reset %s no email scheduled", reference)
                stored.set_result(None)
        except Exception as exc:
            if not stored.done():
                stored.set_exception(exc)
            else:
                logging.warning("RupeeBloom reset %s delivery error (%s)",
                                reference, type(exc).__name__)
        finally:
            slots.release()

    try:
        pool.submit(process)
    except Exception:
        slots.release()
        raise
    stored.result(timeout=20)
    time.sleep(max(0, 1.0 - (time.monotonic() - started)))


def recover():
    st.subheader("Reset your password")
    sender = st.secrets.get("RESET_FROM_EMAIL")
    key = st.secrets.get("BREVO_API_KEY")
    use_request_form = sender and key and not st.checkbox("I already have an email or backup code")
    if use_request_form:
        st.caption("Request a code at your registered email. Only the latest email code works.")
        # Submit the email and button as one event, including after browser autofill.
        with st.form("request_reset_v2"):
            email = st.text_input("Account email", max_chars=254, key="reset_email",
                                  autocomplete="email")
            send = st.form_submit_button("Send email code", width="stretch")
        if send:
            address = email.strip().lower()
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address):
                st.error("Enter your complete registered email address.")
            else:
                reference = uuid.uuid4().hex[:12]
                try:
                    with st.spinner("Processing request…"):
                        request_email(repository(), address, key, sender, reference)
                except Exception as exc:
                    logging.warning("RupeeBloom reset %s storage/queue error (%s)",
                                    reference, type(exc).__name__)
                    st.error("We couldn't confirm your request. Try again later or use a backup code.")
                else:
                    st.info("If eligible, check your inbox and spam. Codes expire in 10 minutes. "
                            "Wait at least a minute between requests. Limit of three per hour.")
                st.caption(f"Request reference · {reference}")
    elif not (sender and key):
        st.info("Email delivery is not configured yet. Use a backup code saved from Account security.")
    with st.form("password_reset",clear_on_submit=True):
        if not use_request_form:
            email = st.text_input("Account email", max_chars=254, key="existing_code_email",
                                  autocomplete="email")
        code = st.text_input("Email or backup code" if sender and key else "Backup code",
                             type="password",max_chars=64,autocomplete="one-time-code")
        password = st.text_input("New password",type="password",max_chars=128,autocomplete="new-password",
                                 placeholder="At least 12 characters")
        confirm = st.text_input("Confirm new password",type="password",max_chars=128,autocomplete="new-password")
        submitted = st.form_submit_button("Reset password",type="primary",width="stretch")
    if submitted:
        try:
            repository().reset_password(email,code,password,confirm)
        except ValueError as error:
            st.error(str(error))
        except Exception:
            st.error("Unable to reset your password. Try again later.")
        else:
            state.clear()
            state.password_changed = True
            st.rerun()
    if st.button("Back to sign in",width="stretch"):
        leave()


def security():
    with st.expander("Account security · Create a backup code"):
        st.caption("Save this one-time code in a password manager. It lasts one year. "
                   "A new code replaces the old one.")
        with st.form("make_backup",clear_on_submit=True):
            password = st.text_input("Current password",type="password",max_chars=128)
            make = st.form_submit_button("Generate backup code")
        if make:
            try:
                code = repository().backup_code(state.uid,password)
            except ValueError as error:
                st.error(str(error))
            except Exception:
                st.error("Unable to generate a code right now.")
            else:
                st.warning("Copy this code now. It won't be shown again after you leave this screen.")
                st.code(code, language=None)
                st.button("I saved it · Hide code")


def welcome():
    st.markdown("""<style>
    .block-container{max-width:560px;padding-top:6vh}
    div[data-testid="stForm"]{background:white;border-radius:20px;padding:24px}
    </style>""", unsafe_allow_html=True)
    st.image(str(ROOT/"frontend/build/favicon.svg"),width=50)
    st.title("RupeeBloom")
    st.write("Track your money, build a routine and watch your goals grow.")
    try:
        configured = all(st.secrets.get(key) for key in ["DATABASE_URL","VAULT_KEY","ADMIN_CODE"])
    except FileNotFoundError:
        configured = False
    if configured:
        if state.get("pending_signup"):
            verify_email()
            return
        if state.get("recover"):
            recover()
            return
        if state.pop("password_changed",False):
            st.success("Password updated. Sign in again and create a fresh backup code.")
        option = st.radio("Account",["Sign in","Register"],horizontal=True,label_visibility="collapsed")
        register = option=="Register"
        if register:
            st.caption("Verify your email with an 8-digit code to create your account.")
        with st.form("registration" if register else "auth",clear_on_submit=True):
            if register:
                name = st.text_input("Name",max_chars=64)
            email = st.text_input("Email",max_chars=254)
            password = st.text_input("Password",type="password",max_chars=128,
                                     placeholder="At least 12 characters" if register else "")
            if register:
                with st.expander("Administrator setup (optional)"):
                    code = st.text_input("Private administrator code",type="password",max_chars=120)
            submitted = st.form_submit_button("Send verification code" if register else "Sign in",
                                              type="primary",width="stretch")
        if submitted and register:
            signup((name, email, password, code))
        elif submitted:
            try:
                uid = repository().login(email,password)
            except ValueError as error:
                st.error(str(error))
            except Exception:
                st.error("Unable to open your account. Check the database connection and app settings.")
            else:
                start(uid)
        if not register and st.button("Forgot password?",type="tertiary"):
            state.recover = True
            st.rerun()
    else:
        st.info("Demo mode. The owner must configure private storage before registration is enabled.")
    if st.button("Explore demo with sample data",width="stretch"):
        start("demo")
    st.caption("Manual entries in INR · Demo changes reset on reload. Use fictional data for evaluation.")


if "uid" not in state:
    welcome()
    st.stop()
if time.time()-state.last > 3600:
    leave()
state.last = time.time()
st.markdown("""<style>
.block-container{padding:0!important;max-width:none!important}
header[data-testid="stHeader"]{display:none}
</style>""",unsafe_allow_html=True)
if state.uid=="demo":
    profile={"anonymous":True}
else:
    try:
        profile=repository().handle(state.uid,"load")
    except Exception:
        st.error("Account unavailable. Check the connection or contact the administrator.")
        if st.button("Return to sign in"):
            leave()
        st.stop()

    security()

event=dashboard(profile=profile,reply=state.get("reply"),key=state.component,default=None)
if isinstance(event,dict) and event.get("nonce") and event["nonce"]!=state.get("processed"):
    state.processed=event["nonce"]
    if event.get("action")=="logout":
        leave()
    try:
        if state.uid=="demo":
            raise ValueError("Sign in first.")
        reply=repository().handle(state.uid,event["action"],event)
    except ValueError as error:
        reply={"error":str(error)}
    except Exception:
        reply={"error":"Unable to process this request. Check your data and connection."}
    state.reply={**reply,"nonce":event["nonce"]}
    st.rerun()
