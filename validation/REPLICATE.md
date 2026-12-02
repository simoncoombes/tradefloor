# Replicate a grade

Nobody outside the project has yet re-run one of tradefloor's grades. This
page is for a first outside run. You re-simulate the market on your own
machine from a public checkout, grade the output with the scripts the grade
used, and compare your verdict with the published one.

The grade to replicate is **pt-v21's certification** (`pt-v21/`, 40 of 40
rows, 270 histories of 21 years). pt-v22, the current default, doesn't have
a re-run script yet (`pt-v22/README.md`, "Known gaps").

## 1. Check the grade in a second (no install)

From a clone of the repository, with any Python 3.9 or later and nothing
else installed, run the desk command from `README.md`'s "pt-v21" section:

```bash
cd validation/pt-v21
R=programme/results/ptv21; B=$R/box-c1
python3 programme/longrun/criteria.py --longrun $B/lr270/longrun-report.json \
  --certgrade $R/certgrade-c1.json --edge $B/edge.json \
  --c4 $B/c4a.json --c4 $B/c4b.json --xsec $B/lr270/xsec.json \
  --driven $B/driven2020.json --driven2022 $B/driven2022.json \
  --impact pt-v21=$B/impact-pt-v21.json --c10 $B/c10.json \
  --r7 $B/r7-event.json --r7 $B/r7-eval.json --recession $B/recession.json \
  --v1 $B/lr270/v1.json --arm pt-v20 --arm pt-v21 \
  --definitions reg18 --reg18 $R/reg18-c1.json \
  --out /tmp/criteria.txt --json /tmp/criteria.json \
  --verdict /tmp/verdict.json --verdict-arm pt-v21 \
  --box ptv21c1+ptv21c1s --date 2026-10-05
cmp /tmp/verdict.json $R/verdict-pt-v21-c1.json && echo identical
```

This re-grades the published outputs. It shows the grading is what was
published, but it doesn't re-simulate anything. That's step 2.

## 2. Re-run the grade (the replication)

```bash
bash validation/pt-v21/run-box.sh ~/ptv21-replication
```

`run-box.sh` runs these steps:
1. **Stage the scripts:** it stages the 47 scripts the two boxes ran, each checked against `scripts-as-run.txt`.
2. **Build the engine:** it clones tradefloor at 931ed3d4, the 0.10.0 engine the grade ran on, and builds it. It refuses unless the build's known-answer simulation digest is `3a063f0d...`.
3. **Run the jobs:** it runs both boxes' jobs.
4. **Grade:** it grades their output as the desk did, into `~/ptv21-replication/grade/`.

**You need:** git, a Rust toolchain (cargo), Python 3.11 as `python3.11`,
and a network connection to GitHub and PyPI. Nothing else is read: no
credential, no private file, no account.

**What it costs** (measured 2026-12-01 on an Apple-silicon laptop, from a
fresh clone):

| step | time | disk |
|---|---|---|
| clone the repository | 6 s | 282 MB |
| 1. stage the scripts | under 1 s | small |
| 2. build the engine (one compile job) and check its digest | about 1.5 min | 772 MB |
| 3. the boxes' jobs | the long run alone: 137 s per seed on one core, for 270 seeds, so about 10 core-hours. All of step 3 took about 50 minutes on 96 cores (an AWS c8g.24xlarge) | about 2 GB of histories |
| 4. grade | seconds | small |

So:
- **On an 8- to 16-core machine,** plan for most of a day. The jobs use as many workers as `WORKERS` allows (default 90).
- **On a rented 96-core machine,** plan for about an hour.

## 3. Compare your verdict

```bash
python3 validation/compare_verdict.py \
  validation/pt-v21/programme/results/ptv21/verdict-pt-v21-c1.json \
  ~/ptv21-replication/grade/verdict-pt-v21-c1.json
```

**Why a plain file hash won't match.** A verdict file records the paths
your run read and the date it ran, so your file can't match the published
one byte for byte, however exact your run.

**What `compare_verdict.py` checks:**
- **The decision digest:** the sha256 of what was graded (the model's fingerprint, the engine commit, the seeds and the years), each row's id and pass or fail, the verdict, and the counts. **It must equal the published decision digest:**

  ```
  pt-v21  54d9ba5fd81afa98d8f0da9bce8f7539b4d137cefa1a68378feb61121cebc94c
  ```

- **The values:** every measured value must match to a relative 1e-9. The simulation is bit for bit on every platform the project tests, but a statistic's last digits can differ between platforms' numeric libraries.

It prints MATCH or NO MATCH, with every difference listed.

## 4. Tell us

Report the result either way, a match or a difference, in an issue on the
repository titled "Replication: pt-v21". Include these:
- the decision digest you got;
- `compare_verdict.py`'s full output;
- your machine (OS, CPU, cores), and `known-answer.txt` from `~/ptv21-replication/c1/out/`.

A replication that doesn't match is as useful to us as one that does.

## pt-v20

The same steps work for pt-v20's grade: `validation/pt-v20/run-box.sh`,
about 25 minutes on 96 cores, 90 histories. Its decision digest is:

```
pt-v20  8850af69ec320aea69de267eb9ef40bb3a5e4d1a737a1b91c5fc3f11cccd3550
```
