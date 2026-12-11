# OpenRebus

OpenRebus is a natively Italian dataset of 300 manually curated rebuses in the tradition of Italian *enigmistica*, designed to evaluate and train vision-language models on multimodal reasoning. Unlike previous resources on Italian rebuses, which rely on verbalised, text-only versions of the puzzles, OpenRebus provides the rebuses in their original visual form.

## The task

An Italian rebus shows an illustrated scene in which some depicted subjects, called *keys*, are tagged with one or more letters, called *graphemes*. The solver is also given a numeric *diagram* with the length of each word of the solution. Solving a rebus takes two steps:

1. **First reading** (*prima lettura*): name each key with the correct Italian word and combine it with its graphemes, e.g. `R amo - FR ondoso`.
2. **Second reading** (*seconda lettura*): resegment the resulting string of letters according to the diagram, obtaining the solution phrase, e.g. `Ramo frondoso` (4 8).

Following the Italian tradition, keys must match the solution exactly in spelling: homophonic substitutions are not allowed.

## Code and data

This repository accompanies *OpenRebus: Testing Visual-Linguistic Generalisation through Italian Rebus Solving*.
The [OpenRebus dataset on Hugging Face](https://huggingface.co/datasets/emensa/openrebus)
is distributed separately. This repository provides the [annotation platform](#rebus-annotation-platform),
reading parsers and evaluators for off-the-shelf models, fine-tuned models and human solvers.
You supply the responses. Model calls, training and human answer collection are outside this repository.

The paper uses three difficulty-balanced splits, with 100 rebuses per difficulty level overall.

| Split | Rebuses | Per level | Use |
|---|---:|---:|---|
| `train` | 210 | 70 | Fine-tuning |
| `eval` | 45 | 15 | Checkpoint selection and benchmarking |
| `test` | 45 | 15 | Final fine-tuned evaluation and benchmarking |

The off-the-shelf and human benchmark combines `eval` and `test` (90 distinct rebuses).
Nine human solvers each attempted 30 rebuses. Each rebus received three independent answers (270 assignments).

## Contents

```
annotation-platform/      standalone PHP application for composing rebus images
evaluators/
  utils/                  shared code: metrics, dataset and response loading, reporting
    resources/            optional trimming file and additional dictionary (see Evaluation)
  off_the_shelf_models/   evaluator for off-the-shelf models
  finetuned_models/       evaluator for fine-tuned models (adds training-overlap breakdowns)
  human_bench/            evaluator for human answers (adds manual review and timing)
  __main__.py             runs any combination of the three evaluators
tests/                    unit tests
```

## Setup

Python 3.10 or later is required.

```bash
pip install -r requirements.txt
```

The only dependency is `pyspellchecker`, pinned because its Italian vocabulary is part of the
invalid word rate definition.

Use a UTF-8 CSV with a header and one row per rebus. Save it as `data/rebuses_data.csv`
(ignored by Git) or pass `--reference-csv`. If you load the dataset as Hugging Face splits,
export the metadata rows from all three splits into one CSV, without the image column.
The evaluators join responses by `id`. They never load images or require the first diagram.

| Column | Content |
|---|---|
| `id` | rebus identifier |
| `image` | rebus image, ignored by the evaluators |
| `prima_lettura_n` | first reading diagram, e.g. `1 3 2 6`, ignored by the evaluators |
| `prima_lettura` | first reading (keys lowercase, graphemes uppercase) |
| `seconda_lettura` | second reading (the solution) |
| `seconda_lettura_n` | diagram, the word lengths of the solution (e.g. `4 8`, `8 1'3`) |
| `difficulty` | level 1–3 |
| `Parole Specifiche` | contains uncommon words (boolean) |
| `Leggere`, `Azioni`, `Caratteristiche` | *optional*: requires text recognition, has keys describing actions, has keys describing characteristics (booleans) |

Use the exact flag names above and `True` or `False` values. The last three flags enable
additional breakdowns. Keep gold readings and flags out of model inputs. The task input is the
image and `seconda_lettura_n`.

## Workflow

1. **Generate answers** for the rebuses with your own models, prompts or annotators.
2. **Extract the readings** from each answer: the first reading and the second reading as plain
   text (see [Extracting the readings](#extracting-the-readings)).
3. **Write them in the standard format**, one row per answer, as CSV or JSON.
4. **Run the evaluators**, e.g. on everything at once:

   ```bash
   python -m evaluators --off-the-shelf inputs/off_the_shelf --finetuned inputs/finetuned --human inputs/human.csv
   ```

   Results are written to `results/` (ignored by git), one folder per evaluator.

## Response format

Each file is a CSV, or a JSON list of objects (optionally wrapped as `{"responses": [...]}`),
with one row/object per answer. An evaluator accepts any number of files and directories;
directories are searched recursively for `.csv` and `.json` files.

| Field | Required | Description |
|---|---|---|
| `rebus_id` | yes | `id` of the rebus in the dataset |
| `solver` | yes | who answered: the model name, or the annotator ID for human answers |
| `setting` | yes | label of the configuration, e.g. `zero-shot`, `icl-3-examples`, `sft/checkpoint-200` |
| `first_reading` | yes | extracted first reading; empty if none was given |
| `second_reading` | yes | extracted second reading; empty if none was given |
| `response_index` | no | repetition number when the same solver answers the same rebus more than once in a setting (default `0`) |
| `prompt_tokens`, `completion_tokens`, `total_tokens` | no | token usage of the answer |
| `cost` | no | cost of the answer (e.g. in USD) |
| `time_seconds` | no | time taken to answer (for human answers, the solving time) |
| `response` | no | raw answer, kept in the outputs for inspection |
| `reasoning` | no | reasoning trace / chain of thought, kept in the outputs for inspection |
| `first_manual_decision`, `second_manual_decision` | no, human only | manual review decision: `accepted`, `denied` or empty (see [Human answers](#human-answers)) |

Example CSV:

```csv
rebus_id,solver,setting,first_reading,second_reading,completion_tokens,cost
rebus-0001,my-model,zero-shot,R amo - FR ondoso,Ramo frondoso,1520,0.012
rebus-0005,my-model,zero-shot,,non determinata,4096,0.031
```

The first row in JSON:

```json
{"responses": [
  {"rebus_id": "rebus-0001", "solver": "my-model", "setting": "zero-shot",
   "first_reading": "R amo - FR ondoso", "second_reading": "Ramo frondoso",
   "completion_tokens": 1520, "cost": 0.012}
]}
```

Notes:

- Each `(setting, solver)` pair is a **run**, evaluated and summarized on its own. Answers with
  different `response_index` values within a run are pooled in its aggregates; to report repeated
  runs separately, give them different settings instead.
- A response is identified by `(setting, solver, rebus_id, response_index)`; duplicates are rejected.
- Gold solutions always come from the dataset. Additional columns are allowed and copied to the
  outputs, except those named like an output column.
- An **empty second reading** is a *failure* for models (no answer could be extracted) and an
  *abstention* for humans (the field was left blank). A second reading that explicitly declares
  the rebus unsolved, e.g. `non determinata` or `soluzione non trovata`, is an *abstention* for
  both. Keep such statements in `second_reading` rather than emptying it.
- Token, cost and time fields are summed and averaged in the summaries when present. Reasoning
  traces are only carried through.

### Extracting the readings

The evaluators score the readings exactly as given, so the extraction is part of your pipeline.
For the labelled format in the paper’s prompt appendix, use one of the supplied parsers.

```python
from evaluators.utils import answers, open_answers

# Final text from the off-the-shelf benchmark
text = "Prima Lettura: R amo - FR ondoso\nSeconda Lettura: Ramo frondoso"
first, second, parsed = answers.extract_answers(answers.clean_generation(text))

# Raw local generation, including any reasoning delimiters
raw = "<think>...</think>" + text
first, second, parsed = open_answers.extract_answers(raw, reasoning_model=True)
```

Set `reasoning_model=True` only for local models expected to close a reasoning section.
The local parser handles line-bounded answers, turn markers and the forced conclusion used
in the local zero-shot and ICL runs. Both parsers return two strings and a recognition flag.
Write the strings into `first_reading` and `second_reading`, even when empty. The CLI
does not extract text from the optional `response` field. The extraction rules are as follows.

- Only the final answer was considered (after the reasoning, if any);
- when several complete pairs were given, the last one was taken;
- the readings were stripped of markup (`{ } * " “ ”`) and their whitespace was collapsed;
- when no labelled pair was present, an explicit abstention statement was kept as second reading,
  and anything else counted as no answer (empty readings).

Human readings were taken as submitted.

## Running the evaluators

Each evaluator can be run on its own:

```bash
python -m evaluators.off_the_shelf_models inputs/off_the_shelf
python -m evaluators.finetuned_models inputs/finetuned --train-csv data/rebuses_train_data.csv
python -m evaluators.human_bench inputs/human.csv
```

or together, with `python -m evaluators` and any of `--off-the-shelf`, `--finetuned` and
`--human` (see the [workflow](#workflow)). Use `--help` for all options. The main ones are:

| Option | Evaluators | Description |
|---|---|---|
| `--reference-csv` | all | dataset CSV (default `data/rebuses_data.csv`) |
| `--output-dir` | all | output directory (default `results/<evaluator>`) |
| `--ids-csv` | models | one or more split CSVs with an `id` column; see below |
| `--train-csv` | fine-tuned | training split, for the training-overlap breakdowns |
| `--responses-per-rebus`, `--rebuses-per-solver`, `--rebuses-per-solver-and-difficulty` | human | optional checks that the study design is balanced |
| `--manual-strip`, `--additional-dictionary` | all | alternative [resource files](#resource-files) |

### Choosing the evaluated rebuses

The evaluators score the answers they are given and do not assume any split: choosing which
rebuses to evaluate on, and keeping training rebuses out of the evaluation of fine-tuned models,
is up to you. To evaluate every run on exactly the same rebuses, pass the split files with
`--ids-csv` (several files are merged): answers to other rebuses are then excluded, and a rebus
with no answer in a run counts as a failure, so that all runs share the same denominator. The
`coverage` entry of each `summary.json` lists missing and excluded rebuses.

In the paper, models and humans were benchmarked on the `eval` and `test` splits together
(90 rebuses), and fine-tuning checkpoints were selected on `eval` and evaluated on `test`.
For example, with locally named split files, use

```bash
python -m evaluators.off_the_shelf_models inputs/off_the_shelf --ids-csv data/eval.csv data/test.csv
python -m evaluators.finetuned_models inputs/finetuned --ids-csv data/test.csv --train-csv data/train.csv
```

The training CSV must include `prima_lettura`.

### Human answers

For human answers, `solver` is the annotator and `time_seconds` the solving time. Every
assigned rebus should have a row: an unanswered assignment is a row with empty readings, and
counts as an abstention, so that each rebus and annotator keeps its intended denominator.

Answers with several values or with comment-like punctuation are flagged in `manual_review.csv`
(`needs_manual_review`). After checking them, record the decision in the input columns
`first_manual_decision` and `second_manual_decision` and run the evaluator again:

- `accepted`: the reading is correct despite its form, and is scored as the gold reading;
- `denied`: the reading is wrong; it keeps its partial metrics but counts as incorrect for accuracy;
- empty: the reading is scored as written.

For the study design in the paper, pass `--responses-per-rebus 3 --rebuses-per-solver 30 --rebuses-per-solver-and-difficulty 10`.

The submitted text is always kept in the outputs, together with the automatic accuracy before
the decision. Failures and abstentions always describe the submitted text.

## Outputs

The model evaluators write, for each run, a folder `<output-dir>/<setting>/<solver>/` with:

| File | Content |
|---|---|
| `predictions.csv` | one row per answer: the readings, the gold solution, every metric, the extracted and missing keys and graphemes, the invalid words |
| `summary.csv` | aggregates for all rebuses, by difficulty, by presence of uncommon words, and by both |
| `additional_summary.csv` | aggregates by the optional dataset annotations (and, for fine-tuned models, by `seen_in_training`) |
| `summary.json` | all of the above, plus `coverage` and, for fine-tuned models with `--train-csv`, `key_recall` |

and, at the top level, `overview.csv` (one row per run, all rebuses) and `evaluation_index.json`
(all summaries). The human evaluator writes one folder per setting with `annotations.csv`
(one row per answer), `annotators.csv` and `rebuses.csv` (aggregates per annotator and per rebus,
with timing), `manual_review.csv`, `summary.csv`, `additional_summary.csv` and `summary.json`.

In the summaries, rates and scores are in the 0–1 range, except the invalid word rate (0–100).
Each metric has a `_std` column (sample standard deviation) and a `_n` column with its actual
denominator, as some metrics are undefined for some answers.

For fine-tuned models, a rebus is `seen_in_training` when at least one of its gold keys appears
in the training split. `key_recall` counts the gold keys found and their total separately for keys
seen in training and for new keys, for every summary group.

## Evaluation

The main metrics are defined in the paper (*Dataset and Metrics* section) and implemented in
[`evaluators/utils/metrics.py`](evaluators/utils/metrics.py). Every evaluator uses the same code,
so models and humans are scored identically.

Each extracted reading goes through these steps:

1. **Abstention check.** A reading is an abstention only if the whole reading is an explicit
   statement that no solution was found (e.g. `non determinata`, `soluzione non trovata (7 5)`).
   A solution followed by such a comment is not an abstention.
2. **Manual trimming.** Each string listed in `resources/manual_strip.txt` is removed (exact,
   case-sensitive match), unless nothing would be left.
3. **Normalization.** Curly apostrophes become `'`; every other symbol becomes a space; whitespace
   is collapsed. Letters (with case and accents), digits and apostrophes are kept.

On the normalized readings, each answer receives:

- **second reading accuracy**: the predicted second reading has the same sequence of words as the
  gold one, ignoring case and accents. Apostrophes are word boundaries, so `l'ira` matches
  `l' ira`, while the right letters with different word boundaries are wrong;
- **first reading accuracy**: the same, except that the space between two adjacent graphemes is
  optional, as their grouping is not determined by the image: `UN api` matches `U N api`. Keys
  must be written as separate whole words, so `e pa` for `epa` or `RAMO` for `R amo` is wrong.
  Which letters are graphemes comes from the gold reading, so the case of the answer is ignored;
- **second reading normalized edit distance**: character-level Levenshtein distance over the length
  of the longer string, after lowercasing (spaces are kept);
- **key and grapheme precision, recall and F1**: keys and graphemes are extracted from the
  predicted first reading using the gold inventory to segment it, so that a misspaced or miscased
  answer still gets credit for its elements, while a gold element inside a longer wrong word is
  never credited. These scores are independent of first reading accuracy: a first reading with
  the gold letters but a different segmentation has F1 = 1 and accuracy 0;
- **resegmentation accuracy**: whether the two predicted readings contain the same letters and
  digits in the same order (ignoring case, accents, spaces and apostrophes). Answers with neither
  reading are excluded;
- **diagram adherence**: whether the predicted second reading has the word lengths of the diagram,
  including apostrophe segments (`8 1'3` for `dominate l'ira`);
- **invalid word rate**: percentage of words of the predicted second reading that are not valid
  Italian words according to `pyspellchecker`, extended with `resources/additional_dictionary.txt`.
  The paper reports it over all the words produced, so that each word has the same weight
  (`invalid_word_rate_micro` in the summaries); the average of the per-answer rates is also
  given (`invalid_word_rate`).

A missing second reading scores zero for solution accuracy and diagram adherence. Any
first reading supplied is still scored. Invalid word rate counts only words actually produced.
Normalized edit distance is an additional diagnostic.

### Resource files

The bundled `additional_dictionary.txt` extends the Italian spellchecker with 575 words.
The supplied `manual_strip.txt` contains instructions only. The study used a response-specific
list of comments to remove before scoring. That list is omitted, so secondary metrics such as
diagram adherence, F1 and invalid word rate can differ from the paper even on the same readings.
When evaluating new responses, review comments and flagged words in `predictions.csv`.
Use `--manual-strip` and `--additional-dictionary` with your own files and record the versions used.

### Tests

```bash
python -m unittest discover tests
```

## Rebus annotation platform

The [standalone PHP app](annotation-platform/) lets you place graphemes on images you
supply. It has an Italian interface and uses local JSON and PNG files. It requires PHP 8.1+
with sessions and the ZIP extension, and a browser with internet access for Fabric.js,
Papa Parse, icons and fonts. No Python environment or database is required.

From the repository root, set a shared password in the server environment and start PHP.

```bash
read -rs -p "Shared password: " OPENREBUS_PASSWORD
export OPENREBUS_PASSWORD
php -S 127.0.0.1:8000 -t annotation-platform/public
```

In PowerShell, use

```powershell
$env:OPENREBUS_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Shared password' -AsSecureString)).Password
php -S 127.0.0.1:8000 -t annotation-platform/public
```

1. Open [localhost](http://127.0.0.1:8000/). Enter a pseudonym and the shared password.
   The app starts with an empty dataset.
2. Choose **Modifica Dataset** and upload a UTF-8 tab-separated `.tsv` file with this header
   and one row per puzzle. IDs must be unique and use letters A–Z, digits, underscores or hyphens.

   ```tsv
   id	prima_lettura	seconda_lettura	difficulty
   demo-01	R amo - FR ondoso	Ramo frondoso	3
   ```

   The app computes both diagrams unless supplied. It preserves the four optional feature
   columns above (`True`/`False`). **Estendi Dataset** adds new IDs. **Rimpiazza Dataset**
   backs up the current JSON and images, then starts over with the uploaded rows.
3. Click the pencil, drop or paste an image, enter each grapheme and use **Aggiungi Testo**
   to place it. Drag the letters into position and choose **Invia Annotazione**.
4. Inspect the result with the eye icon. **Scarica Dataset** exports `rebuses.json` and
   `images/` in a ZIP. The JSON includes annotator names and editing status. Remove these
   before sharing. To score a new dataset, export the `rebuses` array as CSV and supply the
   required `Parole Specifiche` flag if you did not import it.

For a shared deployment, use a PHP web server with HTTPS. Set its document root to
`annotation-platform/public/`, pass `OPENREBUS_PASSWORD` to PHP and give the PHP worker
write access to a persistent `annotation-platform/data/` directory outside the web root.
Create that directory first if the parent is read-only. Keep PHP error display off.
Use the built-in server only for local work. Everyone with the shared password can edit,
replace and export the dataset.

## License

The code is released under the [MIT License](LICENSE). The [dataset](https://huggingface.co/datasets/emensa/openrebus)
is separately licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Citation

Enrico Mensa, Samuele D'Avenia, Lorenzo Zane, Gabriele Sarti, Valerio Basile and Malvina Nissim.
*OpenRebus: Testing Visual-Linguistic Generalisation through Italian Rebus Solving*. Submitted manuscript.
