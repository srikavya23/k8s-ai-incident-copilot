"""
Streamlit chat UI for the Kubernetes incident-response copilot.

Run:
    streamlit run app/streamlit_app.py
"""

import asyncio
import os
import sys

import streamlit as st

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from agent.agent import ask  # noqa: E402

st.set_page_config(page_title="K8s Incident Copilot", page_icon="🛠️")
st.title("🛠️ Kubernetes Incident-Response Copilot")
st.caption(
    "RAG over internal runbooks + live cluster data via MCP. "
    "Ask about a crashing pod, an alert, or a slow service."
)

if "history" not in st.session_state:
    st.session_state.history = []

for role, content in st.session_state.history:
    with st.chat_message(role):
        st.markdown(content)

question = st.chat_input("e.g. why is checkout-service crashlooping?")

if question:
    st.session_state.history.append(("user", question))
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Checking runbooks and live cluster state..."):
            answer = asyncio.run(ask(question))
            st.markdown(answer)

    st.session_state.history.append(("assistant", answer))
