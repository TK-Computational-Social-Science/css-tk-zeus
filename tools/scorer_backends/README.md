# The two served scorers: how they are loaded, started and checked

`tools/scorer_service.py` is the service (standard library only). The files here are what it
loads on the machine that has the models: one backend per scorer. They are the files that run
today, kept here so that the service can be read, restarted and rebuilt by someone else.

| file | what it is |
|---|---|
| `idea_backend.py` | the idea grader: a LoRA on Qwen 3.5 9B (4-bit) that reads an idea (intuition, mechanism, design) and answers bad / ok / great. Served as `idea-grader`. |
| `paper_backend.py` | the paper scorer: a LoRA on Qwen 3.5 9B (4-bit) that reads a whole article (up to 24,576 tokens) and answers with a distribution over 0, 1, ... 29, 30 or more citations in 12 months. Served as `paper-scorer`. |
| `paper_base_rates.json` | the share of each citation count among the paper scorer's 10,425 training papers: its prior for a paper whose journal is unknown. Written by `base_rates.py` from the training file. |
| `serve_scorers.sh` | starts the service in tmux, waits until the models are loaded, prints what was loaded and the cards' memory |
| `check_equal.py` | sends held-out ideas to the service and compares its probabilities with the trainer's for the same checkpoint |
| `check_paper.py` | sends test articles to the service and compares its text logits with the evaluation's for the same checkpoint |

## What a backend needs (none of it is in this repository)

- A graphics card: the idea grader takes about 13 GB, the paper scorer about 10 GB. Both fit on
  one 48 GB card.
- Python with `torch`, `transformers`, `peft` and `bitsandbytes`, and the base model
  `Qwen/Qwen3.5-9B-Base` in the Hugging Face cache (`HF_HOME`).
- The training code the scorers were trained with (`simple-jev/RFDT` and `simple-jev/hf-server`,
  for `validate_record` and `PromptCompiler`): a text is put to the model through the same code
  as in training, which is why the served numbers equal the trainer's.
- The adapter checkpoints and one line of the training data (the question is read from it):
  `IDEA_CKPT`, `IDEA_RECORDS`, `PAPER_CKPT` say where; the defaults are the paths on our GPU server.

## Start

On the serving machine these files and `tools/scorer_service.py` sit in one folder
(`~/mid_ideas/serve` on our GPU server, Monster).

```bash
# SESSION PORT HOST CARDS BACKEND [BACKEND ...]: both scorers on the second card
IDEA_DEVICE=0 PAPER_DEVICE=0 ./serve_scorers.sh zeus_scorers 8077 0.0.0.0 1 idea_backend.py paper_backend.py
tmux kill-session -t zeus_scorers        # stop
```

- The key is made on first start in `~/.config/zeus_scorer/key` and is never printed; every
  request needs it. Callers put it in `.env` as `ZEUS_SCORER_KEY`, with the address as
  `ZEUS_SCORER_URL=http://<host>:8077/v1`.
- The service runs in tmux only: after a reboot of the machine it must be started again by hand.
- Each scorer takes one text at a time; the two work side by side. An idea takes about a second,
  a whole article 10 to 20 seconds.

## Check after every start

```bash
ZEUS_SCORER_KEY=$(cat ~/.config/zeus_scorer/key) python check_equal.py 12        # ideas
ZEUS_SCORER_KEY=$(cat ~/.config/zeus_scorer/key) python check_paper.py 4 8077    # articles
```

Both must print a largest difference of 0.0000: the service then gives exactly the numbers the
trainer and the evaluation wrote for the same texts. On 15 December 2026 both did (12 held-out
ideas, 4 test articles).

## Which models are served (15 December 2026)

| scorer | checkpoint | measured on held-out data |
|---|---|---|
| `idea-grader` | `v1_fresh/ckpt_best.pt` | 677 papers: expected grade against real citations 0.54 (Spearman), right grade of three for 53% |
| `paper-scorer` | `rfdt_c12_e2b/ckpt_best.pt` | 3,551 articles, journal unknown: 0.61 (Spearman), 0.45 within a journal, AUC cited at all 0.80, mean absolute error 2.0 citations |

To serve another checkpoint, set `IDEA_CKPT` or `PAPER_CKPT`, start again and run the checks
against that checkpoint's own held-out file. The name of the checkpoint is returned with every
score (`scorer`), so a run records which model graded it.
