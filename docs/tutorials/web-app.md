# The web app: chat, conversations and admin

The same system seen through the browser. Every UI step has an "Same from the API" line, so you can see what the page does behind the scenes. Start from a running system: steps 1 to 4 of the [whole-system tutorial](whole-system.md), in either case: database, `make migrate`, first admin, `make run-api`, then `make run-ui` and open http://localhost:8501. If you set up the system before the UI had these pages, nothing needs migrating.

**1. Sign in and find your way around**

Sign in as the admin. The sidebar lists the pages: **Chat**, **Conversations**, **Ask** and **Admin · Users**, and under them your email, **Sign out** and the API address. Admins see "(admin)" next to their email. A regular user does not get the Admin page at all.

Same from the API: `GET /auth/me` returns your `role`, which is how the UI decides what to list:

```bash
# login EMAIL PASSWORD prints an access token. Defining it prints nothing, and it is
# forgotten when you close the terminal, so paste this block again in a new one.
login() {
  curl -s localhost:8000/auth/login -H 'Content-Type: application/json' \
    -d "{\"email\":\"$1\",\"password\":\"$2\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])'
}
TOKEN=$(login "$ADMIN_EMAIL" "$ADMIN_PASSWORD")
curl -s localhost:8000/auth/me -H "Authorization: Bearer $TOKEN"
```

**2. Chat**

On **Chat**, send "My favourite colour is green. Please remember it.", then "Which colour did I say?". Under each answer you see the model, tokens and estimated cost. Pick another model in the sidebar to change who answers the next message; tick **Stream responses** to watch the answer arrive in pieces. With the fake provider the answers just echo; with real keys the second answer mentions green because the first message is sent along with it. **＋ New chat** starts a fresh conversation.

Same from the API: the [saved conversations tutorial](conversations-api.md), steps 2 to 5 (`POST /chat`, with `"stream": true` for streaming).

**3. Conversations**

Open **Conversations**. Your chat is listed with its model and last activity. Click **Open** to go back to Chat with the whole history loaded and keep talking; **Rename** changes the title; **Delete** asks for confirmation and removes the conversation with its messages.

Same from the API:

```bash
curl -s localhost:8000/conversations -H "Authorization: Bearer $TOKEN"                    # the list
curl -s localhost:8000/conversations/<id> -H "Authorization: Bearer $TOKEN"               # Open
curl -s -X PATCH localhost:8000/conversations/<id> -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"title": "Colours"}'                            # Rename
curl -s -X DELETE localhost:8000/conversations/<id> -H "Authorization: Bearer $TOKEN"     # Delete
```

**4. Ask (question-answer)**

Open **Ask** and ask a question. Each question is answered on its own: no history is sent, nothing is saved, and it never shows up under Conversations. Use it for one-off questions or to compare models on the same prompt. (The **Tests** box in its sidebar forces a bad first answer to show the API's retry.)

Same from the API:

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question": "What is RAG?"}'
```

**5. Admin · Users**

Open **Admin · Users**. The table lists every account with its role, whether it is active, and whether a password change is pending. Under **Add a user**, enter an email, a temporary password (12 to 128 characters) and a role, then **Create user**. Under **Manage a user**, pick someone to change their role, deactivate them, or set a new temporary password. Try deactivating yourself: the API refuses, and the page shows its message.

Same from the API: see [Adding users (admin)](index.md#adding-users-admin) and step 9 of the [whole-system tutorial](whole-system.md).

**6. See it as a regular user**

Sign out and sign in as the user you created. The app first asks for a new password. Then there is no Admin page, **Conversations** is empty (conversations are private), and the admin API refuses the same token:

```bash
USER1_TOKEN=$(login "$USER1_EMAIL" "$USER1_PASSWORD")
curl -s localhost:8000/admin/users -H "Authorization: Bearer $USER1_TOKEN"     # 403
```

**7. Clean up**

Stop `make run-ui` and `make run-api`, then `make db-down` (or `make db-destroy` to delete the data), then `make clean` to remove caches.
