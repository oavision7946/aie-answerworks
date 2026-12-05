# Run the whole system, with or without provider API keys

This walks through login, the forced password change and the admin API. Run it one of two ways:

- **Keyless case:** a built-in fake provider echoes your question, so it costs nothing and needs no provider keys.
- **Provider-keys case:** answers come from real models. Requests are billed by the provider, so keep questions short. The Anthropic, OpenAI and local adapters are tested against mocked HTTP only; this example is how you check them against the real services.

Steps 2 and 5 apply to one case only and say which. Nothing here edits tracked files.

**1. Prepare**

```bash
cp .env.example .env
```

Edit `.env`:

- `JWT_SECRET`: a random string of at least 16 characters (`openssl rand -hex 32`).
- If port 5432 is taken, `DATABASE_URL=postgresql+psycopg://answerworks:answerworks@localhost:55432/answerworks`, and add `DB_PORT=55432` to the `make db-up` command.
- Provider-keys case only: the key for each provider you want, `ANTHROPIC_API_KEY` and/or `OPENAI_API_KEY`. A provider without a key is skipped with a warning in the API log, so you only need one. With only an OpenAI key the default falls back to OpenAI automatically.
  - `ANTHROPIC_WORKSPACE_ID`: only if Anthropic answers with `This API key is not scoped to a workspace ... must include the anthropic-workspace-id header`. Put the ID of the workspace to use here (or create a key scoped to a workspace instead). Leave it empty otherwise.

```bash
make install
make db-up                    # add DB_PORT=55432 if needed
make migrate
```

Provider-keys case only: to use a local model server (Ollama, vLLM, llama.cpp) as well, set `enabled: true` for `local` in `config/providers.yaml`, adjust its `base_url` and model ids, and make sure the server is running. To change which models are offered or their prices, edit the lists in the same file. If you ran the keyless case before in this terminal, run `unset ANSWERWORKS_CONFIG_DIR` so the real config applies.

**2. Keyless case only: switch to the fake provider in a private copy of the config**

```bash
cp -r config /tmp/aw-config
sed -i 's/^default_provider: anthropic/default_provider: fake/' /tmp/aw-config/providers.yaml
sed -i '/^  fake:/,/enabled:/ s/enabled: false/enabled: true/' /tmp/aw-config/providers.yaml
export ANSWERWORKS_CONFIG_DIR=/tmp/aw-config
```

**3. Create the first admin**

```bash
BOOTSTRAP_ADMIN_EMAIL="$ADMIN_EMAIL" \
BOOTSTRAP_ADMIN_PASSWORD="$ADMIN_PASSWORD" \
make create-admin         # or run `make create-admin` alone to be prompted
```

Passwords must be 12 to 128 characters. The bootstrap admin does not have to change their password. Running `make create-admin` again fails and changes nothing, because an admin already exists.

**4. Start API and UI services**

```bash
make run-api              # terminal 1 (keyless case: keep ANSWERWORKS_CONFIG_DIR exported)
make run-ui               # terminal 2
```

**5. Provider-keys case only: check which providers loaded**

`/models` needs a token, so sign in first to get an `access_token`. Either use the interactive docs or a terminal.

In the browser, open http://localhost:8000/docs:

1. Expand `POST /auth/login`, click **Try it out**, enter `{"email": "<ADMIN_EMAIL>", "password": "<ADMIN_PASSWORD>"}` and click **Execute**.
2. Copy the value of `access_token` from the response body (the long string, without the quotes).
3. Click **Authorize** at the top right, paste it into the value box, click **Authorize**, then **Close**.
4. Expand `GET /models`, click **Try it out**, then **Execute**.

In a terminal:

```bash
TOKEN=$(curl -s localhost:8000/auth/login -H 'Content-Type: application/json' \
  -d "{\"email\":\"$ADMIN_EMAIL\",\"password\":\"$ADMIN_PASSWORD\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s localhost:8000/models -H "Authorization: Bearer $TOKEN"
```

The access token is valid for 15 minutes (`auth.access_token_ttl_minutes` in `config/app.yaml`); after that, log in again for a new one. Only models of providers that loaded are listed. If one is missing, look in the `make run-api` output for a warning naming the environment variable that is not set.

**6. Sign in and chat as the admin**

Open http://localhost:8501 and sign in as `ADMIN_EMAIL`. Pick a model in the sidebar ("Echo (fake)" in the keyless case) and ask something.

- Keyless case: the answer is `Echo: <your question>` with token usage, and cost shows "n/a" because the fake model has no price.
- Provider-keys case, compare:
  - the answer from different providers and models (use the same question);
  - streaming: toggle **Stream responses** to see the answer arrive in pieces;
  - tokens and estimated cost under each answer. Cost shows "n/a" for models with no `pricing` entry in `config/providers.yaml`.

**7. Create a regular user (admin API)**

Open http://localhost:8000/docs, call `POST /auth/login` with the admin credentials, copy the `access_token`, click **Authorize** and paste it. Then call `POST /admin/users` with:

```json
{"email": "<USER1_EMAIL>", "temporary_password": "<USER1_TEMP_PASSWORD>"}
```

The same from a terminal:

```bash
TOKEN=$(curl -s localhost:8000/auth/login -H 'Content-Type: application/json' \
  -d "{\"email\":\"$ADMIN_EMAIL\",\"password\":\"$ADMIN_PASSWORD\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s localhost:8000/admin/users -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$USER1_EMAIL\",\"temporary_password\":\"$USER1_TEMP_PASSWORD\"}"
```

**8. See the forced password change**

In the UI, sign out and sign in as `USER1_EMAIL` with `USER1_TEMP_PASSWORD`. The app asks for a new password before showing the chat. Until it is changed, the API answers 403 to `/models` and `/ask` for that account. After changing it, the chat opens.

**9. Try the rules**

- Call `GET /admin/users` with the user's token: 403 (admins only). Without a token: 401.
- As the admin, `PATCH /admin/users/{id}` with `{"is_active": false}` deactivates that user. Signing in or refreshing then fails with 403, and their existing token stops working.
- `POST /admin/users/{id}/reset-password` sets a new temporary password and forces another change.
- You cannot deactivate or demote your own account. `POST /auth/register` does not exist (404).
- Provider-keys case: the regular user's token works with every configured provider.

**10. Clean up**

Stop both services with Ctrl+C, then:

```bash
make db-down              # keeps the data; `make db-destroy` deletes it
make clean                # removes Python and tool caches (`__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.coverage`)
```

- Provider-keys case: remove your keys from `.env` if this is a shared machine.
- Keyless case: remove the private config and unset the variable:

  ```bash
  rm -rf /tmp/aw-config
  unset ANSWERWORKS_CONFIG_DIR
  ```
