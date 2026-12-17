# 06 Compute, resources and deployment

Machine names follow `css-tk-mkdocs` (reference / machines); their addresses are documented there, on the
internal site, and deliberately not here (this repository is public).

## 1. What we have: the TK machines

Sources: the team's machine overview (December 2026), the RAM of each machine as the team gave it (December
2026), the read-only survey of 11 November 2026 (`css-tk-discovery`, host inventory `20261111T180141Z`) and
`css-tk-mkdocs` (reference / machines). All machines are in the TK server room and reachable only from the TK
network or the VPN. From outside the server room only ports 8000-15000 are open. Permissions are given per
machine: user, docker user, or superuser.

| Machine | Role (machine overview) | RAM (team) | What else is known | Surveyed |
|---|---|---|---|---|
| Monster | large LLM for agentic tasks | 192 GB (system RAM, unchanged by the GPU change) | CPU: about 2x6 or 2x8 cores (team's estimate, to be measured). 2x Quadro RTX 8000 with NVLink (after a GPU change). In November: GPUs at 99-100 %, disks at 93-95 % | 11 Nov, before the GPU change |
| Frodo + Sam | DGX Spark pair: one large model (head and worker) | 128 GB unified each (shared by CPU and GPU; the system shows 121 GiB) | mostly used by the model | 11 Nov |
| Bilbo | DGX Spark, one model | 128 GB unified | 1.4 GiB free and swapping in November | 11 Nov |
| Vibe | Bifrost, a medium LLM, light services in Docker (the documentation site runs there too) | **16 GB** | 1x RTX PRO 4000 Blackwell 24 GB; "junk, except for its GPU" | **never** |
| Faramir | agentic components and agents, disposable | about 32 GB (not certain) | no GPU; "junk" | **never** |
| Orc | standard GPU services (Whisper, embeddings, TTS, a small LLM) and **Postgres on RAID** | 64 GB | CPU: 2x Intel Xeon E5-2620 v4 (team), that is 16 cores and 32 threads (8 and 16 per chip, Intel's specification). Quadro RTX 8000, RTX 2000E Ada, T1000 | **never** |
| Elrond | Gena's projects ("petting zoo") | 192 GB | CPU: about 2x20 cores (team's estimate, to be measured) | **never** |

**What is not known.** No survey has measured the **CPU cores** of any machine: the November collector does not
record them. Orc's CPU model comes from the team (its core count from the model's specification); the figures
for Elrond and Monster are the team's estimates. Orc's 16 cores and 64 GB match the 16 vCPU / 64 GB size first
considered for a dedicated VM, but Orc is shared with GPU services and Postgres. The **free disk** of Vibe,
Faramir, Orc and Elrond is not recorded either: the November survey covered the four GPU hosts only (memory,
disks, GPUs, containers, ports). The team's assessment is that Vibe has neither 64 GB of RAM (it has 16) nor
500 GB of free disk. The machines with 64 GB or more are already in use: Monster and the Sparks serve models,
Elrond (probably also the machine with the most cores) holds Gena's projects, Orc runs GPU services and
Postgres. **This plan therefore does not assume a large dedicated VM.**

So the platform is designed to be **small and spread over the machines that exist**, and every placement
below is a proposal until a survey of Vibe, Faramir, Orc and Elrond records cores and free disk and confirms
Faramir's RAM (task P0.10 in [08](08_ROADMAP.md); the survey's collector needs `nproc` and `lscpu` added, as
it does not record CPU cores today).

## 2. What the platform needs, and where it goes

The GPU hosts serve models and are full; the platform must not take anything from them. Everything except
model inference is light: a pipeline run spends almost all of its time waiting for model answers.

| Component | Needs (estimate) | Placement (proposal) | Why |
|---|---|---|---|
| Platform API and UI, gateway, HTTP cache, workers | 2 cores, 4 GB RAM, 20 GB disk + caches; **at most 2 runs and 1 background job at a time** (a setting, not hardware) | **Faramir** | its stated role ("agentic components, disposable"); no GPU needed; about 32 GB of RAM, several times what the platform needs. Because it is disposable, nothing durable lives only there |
| Trace store and job table (Postgres) | metadata only: a few GB a year (estimate) | **a database on Orc's Postgres (RAID)** | durable, and already the institute's Postgres; keeps Faramir stateless. Fallback for the MVP: SQLite on the platform host, backed up nightly |
| Run folders, evidence store, trace bodies (prompts and answers) | 10-100 MB per live run; about 1 GB per evidence field; bodies compressed, with a retention period | **durable storage**: Orc's RAID or the institute's storage, synced from Faramir | Bifrost on Vibe keeps only one day of logs because a longer history overloaded its log database. Here: bodies as compressed files, metadata in Postgres, old bodies archived |
| Sandbox (Gena's agents) | Elrond's 192 GB of RAM (and probably about 40 cores): room for many agents, local embeddings and a bulk abstract corpus in memory | **Elrond** | already Gena's machine. Isolation is then physical: the agents cannot starve the platform's runs, whatever they do |
| Embedding novelty (arXiv index 13.5 GB + model 2.1 GB; 4 threads, 8 GB RAM while running) | on demand, rarely (once per batch of ideas) | where its data already is, or Orc (64 GB RAM) if its disk allows; **not on the platform host** | the largest single footprint of the pipeline |
| Embeddings for search | small | the existing embeddings service (Bifrost's `embeddinggemma`; it may have moved from Monster to Orc) | no new service |
| Citation scorer, idea grader | one GPU, about 12-16 GB at 24k tokens (estimate for 4-bit 9B + LoRA + long context) | a GPU with headroom: Orc's RTX 8000 if it is free, otherwise Monster at night | Monster's GPUs were saturated in November |
| LLMs | - | Bifrost (Sparks, Monster, Orc, Vibe) and GenAI4Science | shared with the whole institute: the scarce resource (section 3) |
| Full texts (as text, no PDFs kept) | 2-5 GB per field | durable storage, with the evidence store; never in git | publisher terms |

**Minimum for the platform host**: 4 cores, 8 GB free RAM, 50 GB free disk. Comfortable: 8 cores, 16 GB,
100 GB. Faramir's RAM (about 32 GB) covers both; its cores and free disk are what the survey has to check.

| If the survey shows | Then |
|---|---|
| Faramir meets the minimum | as proposed above |
| Faramir has too few cores or too little disk | the platform on Orc (64 GB RAM, 16 cores), next to its database, with one run at a time. Vibe is not a fallback: 16 GB of RAM, already running Bifrost, a medium LLM and the documentation site |
| neither fits | ask TK IT for a small VM **inside the TK network** (4 cores, 16 GB, 100 GB); outside the network it could not reach Bifrost and the GPU hosts |

**Ports.** UI, API and gateway inside 8000-15000, because laptops on the VPN need them; the HTTP cache and
Postgres outside the range (only our machines need them).

## 3. Model capacity: the real bottleneck

The platform host is cheap; model time is not. All pipeline and sandbox traffic goes through the gateway, which
enforces budgets **across all runs and people**.

Initial budgets (to be tuned with the gateway's measurements):

| Upstream / model | Total concurrent | Pipeline | Background | Sandbox | Basis |
|---|---|---|---|---|---|
| GenAI4Science GLM 5.3 | 4 | 3 | 1 | 1 (borrowed when free) | Levente's measurements: 12-24 parallel long requests all timed out; 3 is the agreed etiquette |
| Bifrost `tk-mistral` | 16 | 12 | 4 | 8 (borrowed) | `models.yaml`: `max_concurrency: 16`, answers in under 1 s |
| Bifrost `tk-qwen` | 4 | 3 | 1 | 1 | `models.yaml` |
| Bifrost `tk-gemma` | 4 | 3 | 1 | 1 | `models.yaml` |
| Bifrost `tk-deepseek` | 2 | 2 | 0 | 0 | 8 sequences for the whole deployment, reasoning on |
| Scorer service | 1 | 1 | 0 | 0 | one GPU, long inputs |

"Borrowed" = a lower-priority queue may use idle slots, and gives them back at the next request of a
higher one (the gateway queues by priority).

**Routing rule for bulk extraction** (screening, coding, checks): the fast TK model first, GLM 5.3 for the
hard cases ([03](03_LITERATURE_PERFORMANCE.md), M1).

### 3.1 What one v1 run costs (estimate)

| Stage | Calls | Model | Wall time at the budgets above |
|---|---|---|---|
| S1 concept literature from the evidence store | 1-3 | GLM 5.3 | 1-5 min |
| S2 ideas: 10 x 2 generators | ~20-40 | tk-qwen, GLM | 5-10 min |
| S3 idea literature: 20 ideas | 20-60 | GLM / tk-mistral | 5-20 min |
| S4 reviews: rubric 20 x 2 x 5, evidence 20 x 1, pairwise 190 pairs x 2 orders x 3 judges (Yujin's full design) | 200 + 20 + 1,140 | tk-mistral, tk-gemma, GLM | 20-60 min (pairwise dominates; a random subset of pairs cuts it) |
| S5-S7 treatments: 3 ideas x 3 + placebo, ethics + pairwise | ~60-100 | tk-qwen, tk-gemma | 5-15 min |
| S8 registered reports: 3 | 3-9 | GLM | 3-10 min |
| S9-S11 room check 50 + 600 personas x 8 arms (within) | ~5,000 | tk-mistral | 10-20 min |
| S12 analysis | 0 | - | seconds |
| S13-S14 paper and scoring | 5-20 + 1 per draft | GLM, scorer | 10-20 min |
| **Total** | **~6,500** | | **~1-3 h**, of which most is waiting for shared models |

The same run with today's literature workflow in the middle tier adds 2.5-4 hours before S2.

## 4. Storage layout

```
platform host (Faramir): /srv/zeus/          stateless; can be rebuilt from git and the release manifests
  releases/<release>/          code checkouts + venv + R library per release (read-only)
  runs/<study>/<run_id>/       working copy of run folders, synced to durable storage as they finish
  cache/http/                  scholarly API cache (can be rebuilt)
  cache/llm/                   gateway response bodies, compressed; moved to durable storage after N days
  secrets/                     gateway.env, scholarly.env (root only, never in git)

durable storage (Orc's RAID or institute storage):
  runs/<study>/<run_id>/       run folders (source of truth of results)
  evidence/<field>/<version>/  published versions (read-only); draft-<name>-<date>/ for sandboxes
  corpora/                     fulltext/, abstracts/ (read-only for everyone else)
  traces/                      archived request and response bodies
  backups/                     database dumps

Orc's Postgres:                database zeus_lab (trace store, job table, releases)
Elrond:                        Gena's sandbox: own folders, read-only copies or mounts of the stores
```

**Backups**: nightly `pg_dump` of `zeus_lab`; the durable storage is on RAID, with a nightly copy of `runs/` and
`evidence/` to the institute's storage if it exists; caches can be rebuilt and are not backed up.

## 5. Deployment

```
docker compose (project zeus-lab-stable)          docker compose (project zeus-lab-dev)
  caddy        TLS, auth, routing                   same services, other ports,
  api          FastAPI                              deployed from the integration branch
  worker x N   pipeline / background queues         on every merge (mock runs only by default)
  gateway      model gateway
  httpcache    scholarly cache

  (Postgres: a database on Orc. Sandbox: on Elrond, with its own compose file and a gateway token.)
```

- **Release** = a manifest of commits: platform repo, `css-tk-zeus`, module repositories, `models.yaml`,
  prompt versions. Built by CI into images and a prepared environment, tagged, deployed by pulling the tag.
  A run records its release.
- **Two instances**: `stable` (latest tested release, for real runs) and `dev` (integration branch head,
  mock runs, UI work). A push to any branch changes neither until a release is cut.
- **Rollback**: deploy the previous tag; runs keep their own release, so old runs stay reproducible.

## 6. Security

| Item | Rule |
|---|---|
| Exposure | TK network and VPN only; Caddy in front; login required |
| Provider keys | only in `/srv/zeus/secrets/`, read by the gateway and the HTTP cache. Nobody's laptop, no sandbox, no repository holds them |
| Tokens | per person, per sandbox, per run; revocable; budgets attached |
| Repositories | public `css-tk-zeus`: no internal addresses, no keys (CI scan, GitHub push protection); the platform repo private |
| Data | full texts and publisher-API texts never leave the TK machines and are never committed (publisher terms); the citation scorer's corpus stays on its machine (its README says so) |
| Agents | sandbox containers without host mounts other than their own folder and the read-only stores; outbound network only to the gateway and the HTTP cache (a firewall rule), so agents cannot call APIs unbudgeted or untraced |

## 7. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Shared GPUs saturated (capacity page: Monster's GPUs at 99-100 %, Bilbo under memory pressure) | slow or failing runs; the scorer competes with LLM serving | budgets at the gateway; fallback upstreams; run the scorer at night or on a GPU with headroom |
| GenAI4Science availability (Gena: builds restarted 6-9 times on 15 Dec) | stalled literature work | fallback to Bifrost models through the gateway; resumable modules |
| Served model names change (capacity page, R11) | "model not found" | `models.yaml` names resolved by the gateway in one place; the Live models page as a check |
| Cores and free disk not surveyed | the platform does not fit on Faramir, or competes with Orc's GPU services and Postgres | survey first (P0.10); small footprint by design; concurrency caps; a small VM from TK IT as fallback |
| A disposable host (Faramir) | a rebuild loses state | nothing durable on it: runs synced to durable storage, database on Orc, everything else rebuilt from git and the release manifests |
| Orc is new and unsurveyed (RAID, Postgres) | no durable storage or database yet | SQLite and a nightly copy to the institute's storage for the MVP |
| Disk fills with caches and full texts | services fail | quotas per folder, alerts at 80 %, cache eviction |
