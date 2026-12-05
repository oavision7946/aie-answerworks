# Saved conversations (API)

Builds on the other tutorials: the same running system, now with conversations that are stored and remembered. It uses curl against the API, because the UI does not use saved conversations yet. It works with the fake provider or with real keys. With the fake provider the answers just echo, so the point is what gets stored and who can see it; with real keys you can also watch the model use earlier messages.

**1. Start from a running system**

Follow steps 1 to 4 of the [whole-system tutorial](whole-system.md), in either case (database, `make migrate`, first admin, `make run-api`). If you ran that demo before this feature existed, run `make migrate` again to add the conversation tables and restart `make run-api`.

**2. Sign in and send a first message**

```bash
# login EMAIL PASSWORD prints an access token. Defining it prints nothing, and it is
# forgotten when you close the terminal, so paste this block again in a new one.
login() {
  curl -s localhost:8000/auth/login -H 'Content-Type: application/json' \
    -d "{\"email\":\"$1\",\"password\":\"$2\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])'
}
TOKEN=$(login "$ADMIN_EMAIL" "$ADMIN_PASSWORD")
curl -s localhost:8000/chat -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"message": "My favourite colour is green. Please remember it."}'
```

The reply has the answer, usage (`tokens_used`, `latency_ms`, `cost_usd`) and a `conversation_id`. Copy it: `CID=<the id>`. The conversation title was taken from your first message.

**3. Continue the conversation**

```bash
curl -s localhost:8000/chat -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"conversation_id\": \"$CID\", \"message\": \"Which colour did I say?\"}"
```

With a real model the answer mentions green, because the earlier messages are sent along with the new one (the most recent `chat.history_messages` of them, 20 by default, in `config/app.yaml`). The fake provider only echoes, so use the next step to see what was stored.

**4. Read the history**

```bash
curl -s localhost:8000/conversations/$CID -H "Authorization: Bearer $TOKEN" | python3 -m json.tool
```

Each assistant message records its own provider, model, tokens, latency and cost. The user's own messages carry none.

**5. Stream a reply and switch models**

```bash
curl -N -s localhost:8000/chat -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"conversation_id\": \"$CID\", \"message\": \"Say hello\", \"stream\": true}"
```

You get `delta` events, a `complete` event with the whole answer once the last token is in, and a final `done` event with the stored message id (the exchange is saved in parallel with `complete`; an `error` event with `"replay": true` means nothing was stored and you can send it again). Send a `request_key` with each message: `GET /chat/requests/{key}` returns the saved answer or 404, and resending a saved key returns the stored answer instead of running the model again. Add `"provider"` and `"model"` (ids from `GET /models`) to answer with a different model; the conversation then remembers it for the next message. A message is stored only after the model answered, so a failed call leaves nothing behind and you can simply send it again.

**6. List, rename, delete**

```bash
curl -s localhost:8000/conversations -H "Authorization: Bearer $TOKEN"        # newest activity first
curl -s -X PATCH localhost:8000/conversations/$CID -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"title": "Colours"}'
```

Delete is shown at the end of the next step.

**7. See that conversations are private**

Create a second user and sign in as them (steps 7 and 8 of the [whole-system tutorial](whole-system.md), including the forced password change), then:

```bash
USER1_TOKEN=$(login "$USER1_EMAIL" "$USER1_PASSWORD")
curl -s localhost:8000/conversations -H "Authorization: Bearer $USER1_TOKEN"                 # []
curl -s localhost:8000/conversations/$CID -H "Authorization: Bearer $USER1_TOKEN"            # 404, as if it did not exist
curl -s localhost:8000/chat -H "Authorization: Bearer $USER1_TOKEN" -H 'Content-Type: application/json' \
  -d "{\"conversation_id\": \"$CID\", \"message\": \"hi\"}"                     # 404
curl -s -X DELETE localhost:8000/conversations/$CID -H "Authorization: Bearer $TOKEN" -w '%{http_code}\n'   # 204 (yours)
```

Not even an admin can read another user's conversations through these endpoints.

**8. Clean up**

Same as the other tutorials. Deleting a conversation also deletes its messages; stopping the services, `make db-down` (or `make db-destroy` to delete the data) and `make clean` is all that is left.
