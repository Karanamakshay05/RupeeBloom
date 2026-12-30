"""Streamlit entry point. The bundled React component never receives database secrets."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPSConnection
import json
import logging
from threading import BoundedSemaphore
from pathlib import Path
import time
import uuid

import streamlit as st
import streamlit.components.v1 as components

from store import Store

st.set_page_config(page_title="RupeeBloom", page_icon="🌱", layout="wide")
ROOT = Path(__file__).resolve().parent
dashboard = components.declare_component("rupeebloom",path=str(ROOT/"frontend"/"build"))
state = st.session_state


@st.cache_resource
def repository():
    return Store(st.secrets["DATABASE_URL"], st.secrets["VAULT_KEY"], st.secrets["ADMIN_CODE"])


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


def request_email(db, email, api_key, sender):
    pool, slots = outbox()
    if not slots.acquire(blocking=False):
        return

    def deliver(address, code):
        content = {
            "sender": {"name": "RupeeBloom", "email": sender},
            "to": [{"email": address}],
            "subject": "Your RupeeBloom password reset code",
            "textContent": (
                f"Your RupeeBloom password reset code is {code}. It expires in 10 minutes. "
                "Use it only in the app. Do not share it. If you did not request this, "
                "ignore the message. Your password has not changed."
            ),
        }
        connection = HTTPSConnection("api.brevo.com",timeout=10)
        try:
            connection.request("POST","/v3/smtp/email",json.dumps(content),
                               {"api-key":api_key, "Content-Type":"application/json"})
            result = connection.getresponse()
            if result.status != 201:
                raise RuntimeError("Reset email delivery failed")
        finally:
            connection.close()

    def process():
        try:
            db.request_reset(email,deliver)
        except Exception:
            logging.warning("RupeeBloom reset delivery failed. Check sender and database settings.")
        finally:
            slots.release()

    pool.submit(process)


def recover():
    st.subheader("Reset your password")
    sender = st.secrets.get("RESET_FROM_EMAIL")
    key = st.secrets.get("BREVO_API_KEY")
    if sender and key:
        st.caption("Request an email code, or use a backup code you already saved.")
    else:
        st.info("Email delivery is not configured yet. Use a backup code saved from Account security.")
    email = st.text_input("Account email",max_chars=254,key="reset_email")
    if sender and key:
        if st.button("Send email code",width="stretch"):
            try:
                request_email(repository(),email,key,sender)
                st.success("If the account is eligible, check your inbox and spam folder. "
                           "Use the latest code within 10 minutes. Wait a minute before resending.")
            except Exception:
                st.error("Email recovery is temporarily unavailable. Try again later.")
    with st.form("password_reset",clear_on_submit=True):
        code = st.text_input("Email or backup code" if sender and key else "Backup code",
                             type="password",max_chars=64)
        password = st.text_input("New password",type="password",max_chars=128,
                                 placeholder="At least 12 characters")
        confirm = st.text_input("Confirm new password",type="password",max_chars=128)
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
        if state.get("recover"):
            recover()
            return
        if state.pop("password_changed",False):
            st.success("Password updated. Sign in again and create a fresh backup code.")
        option = st.radio("Account",["Sign in","Register"],horizontal=True,label_visibility="collapsed")
        register = option=="Register"
        with st.form("auth",clear_on_submit=True):
            if register:
                name = st.text_input("Name",max_chars=64)
            email = st.text_input("Email",max_chars=254)
            password = st.text_input("Password",type="password",max_chars=128,
                                     placeholder="At least 12 characters" if register else "")
            if register:
                with st.expander("Administrator setup (optional)"):
                    code = st.text_input("Private administrator code",type="password",max_chars=120)
            submitted = st.form_submit_button("Create account" if register else "Sign in",
                                              type="primary",width="stretch")
        if submitted:
            try:
                db = repository()
                uid = db.register(name,email,password,code) if register else db.login(email,password)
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
