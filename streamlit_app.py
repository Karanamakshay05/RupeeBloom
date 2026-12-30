"""Streamlit entry point. The bundled React component never receives database secrets."""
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
