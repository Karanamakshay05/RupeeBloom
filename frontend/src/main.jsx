import React from "react";
import {createRoot} from "react-dom/client";
import {Streamlit} from "streamlit-component-lib";
import Bloom from "./Bloom";
import "./globals.css";

const root = createRoot(document.getElementById("root"));
let initial, ready = false;
const pending = new Map();
let chain = Promise.resolve();
export function send(action, body = {}) {
  if (action === "load") return Promise.resolve(initial);
  const run = () => new Promise((resolve,reject) => {
    const nonce = crypto.randomUUID();
    const timeout = setTimeout(() => {
      pending.delete(nonce);
      reject(Error("No response. Refresh and sign in again to check the saved state."));
    },30000);
    pending.set(nonce, response => {
      clearTimeout(timeout);
      if (response.error) reject(Error(response.error));
      else resolve(response);
    });
    Streamlit.setComponentValue({nonce, action, ...body});
  });
  const result = chain.then(run,run);
  chain = result.catch(()=>{});
  return result;
}
Streamlit.events.addEventListener(Streamlit.RENDER_EVENT, event => {
  const {profile, reply} = event.detail.args;
  if (!ready) {
    initial = profile;
    ready = true;
    root.render(<Bloom/>);
    Streamlit.setFrameHeight(860);
  }
  if (reply && pending.has(reply.nonce)) {
    pending.get(reply.nonce)(reply);
    pending.delete(reply.nonce);
  }
});
Streamlit.setComponentReady();
Streamlit.setFrameHeight(820);
