# Your documents (RAG)

Builds on the web-app example. You will upload a document, see exactly how it was split and embedded, index it a second way with a different embedding model and splitter, ask questions with and without documents, check that other users cannot see your files, and share a corpus. Every UI step has a "Same from the API" curl equivalent.

The keyless setup uses the fake provider's embeddings, which are a hashed bag of words: they find passages that **share words** with your question, which is enough to see the whole mechanism. Real embedding models also match meaning. To try them, follow **Prepare (with keys)** in step 1 instead of **Prepare (keyless)**; every other step is the same for both.

**1. Prepare (keyless)**

Skip to **Prepare (with keys)** below if you use real providers.

Start from the first example (database, `make migrate`, the private copy of the config in `/tmp/aw-config`, the first admin, `make run-api` and `make run-ui`). The pgvector tables come from the same `make migrate`; run it again if you set the system up before documents existed. Then give the private config two fake embedding models and a few splitting strategies, and restart `make run-api`:

```bash
cat > /tmp/aw-config/rag.yaml <<'EOF'
embedding_models:
  fake-small: { provider: fake, model: fake-small, dimensions: 256 }
  fake-large: { provider: fake, model: fake-large, dimensions: 512 }
default_embedding: fake-small
chunking_strategies:
  recursive: { method: recursive, size: 200, overlap: 30 }
  sentence:  { method: sentence,  size: 120, overlap: 30 }
  fixed:     { method: fixed,     size: 100, overlap: 20 }
default_chunking: recursive
retrieval: { top_k: 3, min_score: 0.0 }
vector_store: { type: pgvector }
supported_formats: [pdf, txt, md]
EOF
```

Then, in a terminal, sign in and look at what can be chosen:

```bash
# login EMAIL PASSWORD prints an access token. Defining it prints nothing, and it is
# forgotten when you close the terminal, so paste this block again in a new one.
login() {
  curl -s localhost:8000/auth/login -H 'Content-Type: application/json' \
    -d "{\"email\":\"$1\",\"password\":\"$2\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])'
}
TOKEN=$(login "$ADMIN_EMAIL" "$ADMIN_PASSWORD")
curl -s localhost:8000/rag/options -H "Authorization: Bearer $TOKEN"
```

`/rag/options` lists the embedding models, the splitting strategies and the defaults. Embedding models whose provider is not running show `"available": false` and cannot be used.

Keep two embedding model names in variables, so the later steps work for both setups:

```bash
EMB_SMALL=fake-small
EMB_LARGE=fake-large
```

**1. Prepare (with keys)**

Start from the [whole-system tutorial](whole-system.md), provider-keys case (steps 1, 3 and 4: `.env`, database, `make migrate`, first admin, `make run-api`, `make run-ui`). Do not use the private config of the keyless case; run `unset ANSWERWORKS_CONFIG_DIR` so the real `config/rag.yaml` applies. That file defines the embedding models and splitters:

| Name | Provider | Model | Needs |
| --- | --- | --- | --- |
| `openai-small` (default) | `openai` | `text-embedding-3-small` | `OPENAI_API_KEY` |
| `openai-large` | `openai` | `text-embedding-3-large` | `OPENAI_API_KEY` |
| `local-nomic` | `local` | `nomic-embed-text` | `local` enabled in `config/providers.yaml` and an embedding-capable server (for example Ollama with `ollama pull nomic-embed-text`) |

Anthropic has no embeddings API, so an Anthropic key alone cannot index documents; it can still answer the chat questions of step 6 (pick a Claude model in the sidebar) after another provider has done the embedding. Embedding calls are billed by the provider, but the demo file is tiny.

Then sign in as in the keyless setup (the `login` helper and `TOKEN` below), look at what can be chosen, and set the two model names:

```bash
# login EMAIL PASSWORD prints an access token. Defining it prints nothing, and it is
# forgotten when you close the terminal, so paste this block again in a new one.
login() {
  curl -s localhost:8000/auth/login -H 'Content-Type: application/json' \
    -d "{\"email\":\"$1\",\"password\":\"$2\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])'
}
TOKEN=$(login "$ADMIN_EMAIL" "$ADMIN_PASSWORD")
curl -s localhost:8000/rag/options -H "Authorization: Bearer $TOKEN"
EMB_SMALL=openai-small
EMB_LARGE=openai-large
```

Check that the models you use show `"available": true`. A model whose key is missing is `false` and the API log names the variable to set. With `local-nomic`, set `EMB_LARGE=local-nomic` instead.

Differences from the keyless setup to expect in the steps below:

- The splitters are the ones in `config/rag.yaml` (`recursive` 800, `sentence` 500, `fixed` 1000 characters). The demo file is about 270 characters, so each index holds a single chunk and the chunk counts are equal; the index table still shows the different models and splitters. Use a longer file to see the counts differ.
- Real embeddings match meaning, not just shared words, so a question such as "what do penguins eat" ranks the penguin passage first even if the wording differs, and scores are cosine similarities you can compare between indexes of the same model only.
- In **Chat**, pick the answering model in the sidebar. Its answer is a real reply, not an echo of the prompt.

**2. Upload a document**

Create a file to upload:

```bash
cat > /tmp/penguins.txt <<'EOF'
Penguins live in the Southern Hemisphere, mostly in Antarctica. They eat fish and krill.
Emperor penguins huddle together to stay warm during the Antarctic winter.
Volcanoes are different: they erupt molten lava from magma chambers beneath the crust.
EOF
```

In the app open **Documents**. Under **My uploads** choose the file, leave the default embedding model and text splitting, and press **Upload and index**.

Same from the API:

```bash
curl -s localhost:8000/documents -H "Authorization: Bearer $TOKEN" -F file=@/tmp/penguins.txt
```

The response lists `indexes`: which embedding model (name, model, dimensions), which splitting strategy (method, size, overlap) and how many chunks that produced.

**3. See how it was indexed**

On the Documents page, open the document: **How it was indexed** is a table of embedding model and splitter, and **Show chunks** lists the stored passages with the index recorded on each one.

Same from the API:

```bash
DOC=<the id from step 2>
curl -s localhost:8000/documents/$DOC/chunks -H "Authorization: Bearer $TOKEN"
```

Each chunk carries `embedding_name`, `embedding_model`, `embedding_dimensions`, `chunking_method`, `chunk_size` and `chunk_overlap`. That record is what lets you tell, for any vector in the database, which model made it and which splitter cut its text.

**4. Index the same document a second way**

Still in the document's box, under **Add another index** choose `fake-large` (`openai-large` with keys) and `sentence`, then **Index with these settings**. The table now shows two rows with different chunk counts.

Same from the API:

```bash
curl -s localhost:8000/documents/$DOC/index -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d "{\"embedding\": \"$EMB_LARGE\", \"chunking\": \"sentence\"}"
```

**5. Compare what each index retrieves**

Only chunks of the chosen index are compared, because vectors from different models (and sizes) cannot be compared with each other. Search with each setup and look at the passages and scores:

```bash
search() {
  curl -s localhost:8000/rag/search -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d "$1" \
    | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d["embedding_name"],d["chunking_name"]);[print(" ",h["score"],h["text"][:70]) for h in d["hits"]]'
}
search '{"query": "what do penguins eat"}'
search "{\"query\": \"what do penguins eat\", \"embedding\": \"$EMB_LARGE\", \"chunking\": \"sentence\"}"
search '{"query": "what do penguins eat", "chunking": "fixed"}'      # nothing: no chunks made this way yet
```

The last search finds nothing because the document has not been indexed with `fixed` yet. Index it that way (as in step 4) and repeat.

**6. Chat with your documents**

In **Chat**, switch on **Answer from my documents** in the sidebar (open **Retrieval settings** to pick the embedding model, splitter and shared corpora) and ask "What do penguins eat?". Under the answer, **Sources** shows the passages used, their similarity and the index they came from. With the fake provider the answer echoes the prompt, so you can read the excerpts that were sent to the model. Ask the same with the switch off to see the difference.

Same from the API:

```bash
curl -s localhost:8000/chat -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"message\": \"What do penguins eat?\", \"use_rag\": true, \"embedding\": \"$EMB_SMALL\", \"chunking\": \"recursive\"}"
```

The response has `citations`. Open the conversation again (Conversations, then Open, or `GET /conversations/<id>`): the sources are kept with the answer.

**7. Private means private**

Sign in as another user (see [Adding users](index.md#adding-users-admin)) and open **Documents**: your upload is not there, and a search finds none of it:

```bash
USER1_TOKEN=$(login "$USER1_EMAIL" "$USER1_PASSWORD")
curl -s localhost:8000/documents -H "Authorization: Bearer $USER1_TOKEN"            # []
curl -s localhost:8000/documents/$DOC -H "Authorization: Bearer $USER1_TOKEN"       # 404
search_as_user1() {
  curl -s localhost:8000/rag/search -H "Authorization: Bearer $USER1_TOKEN" -H 'Content-Type: application/json' \
    -d '{"query": "penguins Antarctica"}'
}
search_as_user1                                                               # no hits
```

Not even an admin can open, search or delete another user's private upload.

**8. Share a corpus (admin)**

In **Admin · Corpora** create a corpus called `handbook`, upload `/tmp/penguins.txt` into it, and grant `USER1_EMAIL`. Back as that user, **Documents** then **Shared corpora** shows it (read-only) and chat can use it. Press **Revoke** and ana's next search finds nothing again.

Same from the API:

```bash
CORPUS=$(curl -s localhost:8000/corpora -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name": "handbook", "description": "Demo corpus"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -s localhost:8000/documents -H "Authorization: Bearer $TOKEN" -F file=@/tmp/penguins.txt -F corpus_id=$CORPUS
USER1_ID=$(curl -s localhost:8000/auth/me -H "Authorization: Bearer $USER1_TOKEN" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
search_as_user1                                                               # no hits yet
curl -s -X POST localhost:8000/corpora/$CORPUS/access -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d "{\"user_id\": \"$USER1_ID\"}"
search_as_user1                                                               # hits from handbook
curl -s -X DELETE localhost:8000/corpora/$CORPUS/access/$USER1_ID -H "Authorization: Bearer $TOKEN"
search_as_user1                                                               # no hits again
```

Setting `"is_public": true` (`PATCH /corpora/$CORPUS`) makes a corpus readable by every user instead of by grant.

**9. Ingest a folder (optional)**

Corpora can also be filled from a folder, declared in the private copy of `corpora.yaml`. HTML and Word files are read as well as text and PDF:

```bash
mkdir -p /tmp/aw-handbook && cp /tmp/penguins.txt /tmp/aw-handbook/
cat > /tmp/aw-handbook/volcanoes.html <<'EOF'
<html><head><title>Volcanoes</title></head><body><h1>Volcanoes</h1>
<p>Volcanoes erupt molten lava from magma chambers beneath the crust.</p></body></html>
EOF
cat > /tmp/aw-config/corpora.yaml <<'EOF'
corpora:
  - name: folder-demo
    description: Files from a folder
    source: { type: filesystem, path: /tmp/aw-handbook }
EOF
make ingest ARGS="--corpus folder-demo"                                         # default embedding and splitter
make ingest ARGS="--corpus folder-demo --embedding $EMB_LARGE --chunking fixed" # a second index
```

The corpus appears in **Admin · Corpora** with its documents and both indexes. Run the command again after editing the files to refresh them: unchanged files are not embedded again. A file that cannot be read is kept as `failed` with the reason.

**10. Web addresses and scheduled refresh (optional)**

A corpus can also be filled from a list of web addresses, and refreshed on a schedule. Serve a page from your machine and declare a corpus with `refresh_minutes`:

```bash
mkdir -p /tmp/aw-web && cp /tmp/aw-handbook/volcanoes.html /tmp/aw-web/page.html
(cd /tmp/aw-web && python3 -m http.server 18999 --bind 127.0.0.1 &)
cat > /tmp/aw-config/corpora.yaml <<'EOF'
corpora:
  - name: web-demo
    description: A page fetched over HTTP
    public: true
    source:
      type: url
      urls:
        - http://127.0.0.1:18999/page.html
        - http://127.0.0.1:18999/missing.html
    refresh_minutes: 1
EOF
cd api && uv run python -m scripts.scheduler --once; cd ..       # ingests it, because it was never ingested
```

The page is stored as `127.0.0.1:18999/page.html`, and the address that answers 404 is listed as `failed`. In **Admin · Corpora** the corpus shows its source, "Refreshed automatically every 1 minutes", when it last ran and the problem. Run the scheduler again right away and nothing happens: the corpus is not due for another minute, and when it is, the unchanged page is not embedded again. For a long-running scheduler use `uv run python -m scripts.scheduler` (it checks every minute) or the Compose profile in [Run with Docker Compose](#run-with-docker-compose).

**11. Check the system status**

Liveness and readiness are open; the detailed view needs an admin token:

```bash
curl -s localhost:8000/health                       # {"status":"ok"}
curl -s localhost:8000/health/ready                 # database, migrations, auth, providers (503 when one fails)
curl -s localhost:8000/admin/status -H "Authorization: Bearer $TOKEN" | python3 -m json.tool | head -60
```

In the web app open **Admin · System**: database and schema version, each provider with its call results, the embedding models and whether they are available, the corpora with their last ingestion (the `web-demo` corpus appears as up to date, with its problem noted), and request totals. To see readiness fail, stop the database (`make db-down`) and call `/health/ready` again: `/health` still answers 200, `/health/ready` answers 503. Start it again with `make db-up`. To try the Prometheus endpoint, put `METRICS_TOKEN=demo-token` in `.env`, restart `make run-api` and run `curl -s localhost:8000/metrics -H "Authorization: Bearer demo-token"`. More in [docs/observability.md](../observability.md).

**12. Clean up**

Stop `make run-ui` and `make run-api` and the page server (`kill $(lsof -ti :18999)`), then:

```bash
make db-down              # keeps the data; `make db-destroy` deletes it
rm -rf /tmp/aw-config /tmp/aw-handbook /tmp/aw-web /tmp/penguins.txt
unset ANSWERWORKS_CONFIG_DIR
make clean
```
