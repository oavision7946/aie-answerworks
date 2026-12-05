"""Chat: a conversation that is stored and remembered (POST /chat)."""

import uuid
from functools import partial

import httpx
import streamlit as st

from app.clients.api_client import AskResponse, NotReplayable, chat, chat_streaming
from app.components.chat import render_hero, render_metadata
from app.components.models import render_model_picker
from app.components.rag import render_rag_controls, render_sources
from app.state import auth
from app.state import chat as chat_state

auth.require_sign_in()
state = chat_state.get()

with st.sidebar:
    if st.button("＋  New chat", width="stretch"):
        chat_state.reset()
        st.rerun()
# Continue with the model that gave the last reply, if any.
last_reply = next((m["response"] for m in reversed(state["messages"]) if m.get("response")), None)
preferred = (last_reply["provider"] or None, last_reply["model"]) if last_reply else (None, None)
selected_model = render_model_picker(preferred)
rag_choice = render_rag_controls()
with st.sidebar:
    stream_responses = st.checkbox("Stream responses", value=False)
    st.markdown('<div class="side-label">About this chat</div>', unsafe_allow_html=True)
    st.caption(
        "Messages are saved and the model sees the earlier ones. "
        "Find old chats under Conversations."
    )

if not state["messages"]:
    render_hero("Chat", "Your messages are saved, and the model remembers earlier ones.")
elif state["title"]:
    st.caption(f"Conversation: {state['title']}")

for message in state["messages"]:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("response"):
            stored = AskResponse.model_validate(message["response"])
            render_metadata(stored)
            render_sources(stored.citations)

retry_shown = False
retry_slot = None
prompt = st.chat_input("Message...")
request_key = uuid.uuid4().hex  # one per message; a retry reuses the failed message's key
if prompt:
    state.pop("retry", None)  # a new message replaces the one that failed
elif state.get("retry"):
    retry_shown = True
    retry_slot = st.empty()
    if retry_slot.button("Retry the last message", key="retry-last"):
        pending = state.pop("retry")
        prompt, request_key = pending["prompt"], pending["key"]

if prompt:
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        answer_placeholder = st.empty()
        try:
            if stream_responses:
                result = auth.call_authenticated(
                    partial(chat_streaming, request_key=request_key),
                    prompt,
                    selected_model,
                    chat_state.current_id(),
                    answer_placeholder.markdown,
                    rag_choice,
                )
            else:
                with st.spinner("Thinking..."):
                    result = auth.call_authenticated(
                        partial(chat, request_key=request_key),
                        prompt,
                        selected_model,
                        chat_state.current_id(),
                        rag_choice,
                    )
        except (httpx.HTTPError, RuntimeError) as exc:
            # The API stores a message only after it is answered. If the connection dropped
            # after that, the client already looked the saved answer up by its request key, so
            # reaching this point means nothing was saved (Retry reuses the key, so it is safe).
            answer_placeholder.empty()
            st.error(f"{exc} Your message was not saved; send it again.")
            if isinstance(exc, NotReplayable):
                state.pop("retry", None)
            else:
                state["retry"] = {"prompt": prompt, "key": request_key}
                if not retry_shown:  # a rerun shows the button above the input from now on
                    st.button("Retry the last message", key="retry-last")
                st.caption("Retry resends it; if it was saved after all, you get that answer.")
        else:
            if retry_slot is not None:  # the retry worked
                retry_slot.empty()
            answer_placeholder.markdown(result.answer)  # also replaces a cut-off partial stream
            render_metadata(result)
            render_sources(result.citations)
            state["conversation_id"] = result.conversation_id
            state["messages"].append({"role": "user", "content": prompt, "response": None})
            state["messages"].append(
                {"role": "assistant", "content": result.answer, "response": result.model_dump()}
            )
