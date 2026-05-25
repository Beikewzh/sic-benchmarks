# How to publish these benchmarks for anonymous review

This staging directory is ready to be (a) pushed to a fresh GitHub repo
under an anonymous account, and (b) submitted to
https://anonymous.4open.science/anonymize to produce the double-blind URL
that goes into the paper.

> ⚠️ **Do these steps from a shell where your GitHub credentials are the
> anonymous account's**, not from a shell logged into your real account
> (e.g. `kea-rih`). If your `gh` CLI is logged into the real account,
> either `gh auth logout` first or use HTTPS with the anonymous account's
> Personal Access Token directly. Never `git push` to the real account.

---

## Step 1 — sanity-check the staging dir

From the repo root (`sic-benchmarks-anon/`):

```bash
# Verify files + sizes
find . -type f -not -path './.git/*' | sort
du -sh PitfallBench DialogueBench

# Verify SHA-256 integrity
(cd PitfallBench/data       && shasum -a 256 -c SHA256SUMS.txt)
(cd DialogueBench/gold      && shasum -a 256 -c SHA256SUMS.txt)
(cd DialogueBench/silver    && shasum -a 256 -c SHA256SUMS.txt)

# Verify the largest file is under GitHub's 100 MiB hard limit
ls -la DialogueBench/silver/sic_simcorpus_silver_8391.jsonl.gz
#  -> should be ≈ 34 MiB, well under 100 MiB
```

Expected hashes:

```
phase1_bench_500.jsonl              796e761053ca8dff6245786be5182a2fd34cc70c3c50d20b055c9db9a4b357b3
phase2_bench_500.jsonl              097f17e434fd43f10bb1644947157cb4f5f8fd73dafdb35a3517231bb21375a1
dialoguebench_gold_152.jsonl        b47f8a1b3d6c94056b1dfbb846f366f5bf044a241f87bb2d3782fb6b480f43c7
sic_simcorpus_silver_8391.jsonl.gz  67ff124e82701d4bca3173dcb4aa21ccd1b27648e2e5aa70e5faab07589ef9b0
```

---

## Step 2 — initialize git locally

```bash
cd /Users/beike/Desktop/Workspace/sic-benchmarks-anon

git init -b main
git add .
git commit -m "Release PitfallBench + DialogueBench (anonymized for review)"
```

---

## Step 3 — create an anonymous GitHub account

1. Open a private/incognito browser window.
2. Sign out of GitHub if signed in.
3. Sign up with:
   - A throwaway email (anything *not* tied to your name, lab, or
     institution). ProtonMail / SimpleLogin aliases work fine.
   - A neutral username (e.g. `sic-bench-anon`, `pediatric-sic-2026`).
     Do NOT use initials, project names you've used before, or anything
     that pattern-matches to your real handles.
4. Enable 2FA (recommended).
5. Generate a Personal Access Token (PAT) with `repo` scope:
   Settings → Developer settings → Personal access tokens → Tokens (classic).
   Save the token somewhere private; you'll paste it as the password when
   git asks.
6. Create a new **public** repo on this account, e.g.
   `https://github.com/<anon-handle>/sic-benchmarks`. Do not initialize
   with README or LICENSE — we already have those locally.

---

## Step 4 — push to the anonymous repo

From the staging dir:

```bash
git remote add origin https://github.com/<anon-handle>/sic-benchmarks.git
git push -u origin main
# username: <anon-handle>
# password: <the PAT from Step 3>
```

If the push fails on the silver corpus, double-check it is the gzipped
`.jsonl.gz` (≈ 34 MiB), not the raw `.jsonl` (108 MiB — over GitHub's
100 MiB hard limit).

---

## Step 5 — submit to anonymous.4open.science

1. Open https://anonymous.4open.science/anonymize in any browser.
2. Paste the GitHub repo URL: `https://github.com/<anon-handle>/sic-benchmarks`
3. **Anonymization options** (recommended):
   - Repository name: `SIC-Benchmarks` (or whatever you want shown in the
     anonymized URL — this string is what becomes the path slug:
     `https://anonymous.4open.science/r/<slug>/`).
   - File extensions to **include**: leave default (all). The anonymizer
     handles `.jsonl`, `.gz`, `.md`, `.py`, `.txt` natively.
   - "Anonymize" terms list: add anything you want auto-redacted in the
     mirror. Suggested entries:
     ```
     <anon-handle>
     <your real GitHub handle e.g. kea-rih>
     <your real name>
     <your institution e.g. McGill>
     ```
     (The anonymizer will replace each match with `XXXX` in any
     viewed/downloaded file.)
4. Submit. The page issues a permanent anonymous URL of the form
   `https://anonymous.4open.science/r/SIC-Benchmarks-XXXX/`.
5. Copy that URL — it is what you paste into the paper footnote.

---

## Step 6 — paste the URL into the paper

In the SIC-paper repo, the abstract footnote currently reads:

```latex
\url{https://anonymous.4open.science/r/SIC-Agents}
```

Replace with the new anonymous URL (and ideally point at the two benchmark
subfolders for clarity):

```latex
\footnote{Anonymized benchmarks (\textsc{PitfallBench} + \textsc{DialogueBench}):
\url{https://anonymous.4open.science/r/SIC-Benchmarks-XXXX/}.}
```

A pre-written edit is included as `paper_abstract_edit.diff` in this
directory — copy/paste the new URL into the placeholder and apply.

---

## Common pitfalls to avoid

- **Don't push to the real GitHub account.** Check `git remote -v` before
  every `git push`. If it shows `kea-rih`, stop and remove that remote.
- **Don't commit your `.env` or any API keys.** None should be in this
  directory, but double-check with: `git diff --cached | grep -iE
  'api[_-]?key|token|secret|sk-'`.
- **Don't commit the unzipped silver corpus.** Only the `.jsonl.gz`
  version is safe under GitHub's file size limit.
- **Don't add yourself as Contributor / Co-Author** when committing. The
  default `git config user.name` and `user.email` on your machine point
  to your real identity. Either set a local override:
  ```bash
  git config user.name  "anon"
  git config user.email "anon@example.com"
  ```
  …or commit with `--author="anon <anon@example.com>"` on each commit.

## What's in this repo

```
sic-benchmarks-anon/
├── README.md
├── DATASHEET.md
├── LICENSE                                  # CC BY-NC-SA 4.0
├── PUSH_STEPS.md                            # this file
├── PitfallBench/
│   ├── data/
│   │   ├── phase1_bench_500.jsonl          # 500 items
│   │   ├── phase2_bench_500.jsonl          # 500 items
│   │   └── SHA256SUMS.txt
│   └── eval/
│       ├── run_pitfallbench.py
│       ├── judge_prompt.py
│       └── README.md
└── DialogueBench/
    ├── gold/
    │   ├── dialoguebench_gold_152.jsonl    # 152 dialogues
    │   └── SHA256SUMS.txt
    ├── silver/
    │   ├── sic_simcorpus_silver_8391.jsonl.gz  # 34 MiB compressed
    │   └── SHA256SUMS.txt
    └── eval/
        ├── run_dialoguebench.py
        ├── judge_prompt.py
        └── README.md
```
