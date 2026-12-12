# Student Guesser v2.0

An Akinator-inspired game originally built for college classmates in 2024. Version 2 separates the people database, question bank, guessing engine and interface. Add a person or a question without editing Python logic.

## Quick start

Requires Python 3.10 or newer (3.12 recommended). No pip dependencies, API keys, servers or AI services. Tkinter is normally included with the official Windows Python installer.

```powershell
python main.py --demo
```

Double-click `Start Student Guesser.bat` for normal use, or run `python main.py`. The included fictional demo works immediately. If a `private/` directory exists, the normal app uses that instead. `python main.py --cli` is a terminal fallback; `python main.py --audit` reports the data's coverage and identical profiles.

## Upgrade the original GitHub repository

This repository originally used branch `master` and contained a single `main.py` with nested `if` statements. Preserve it before replacing any files.

1. If you do not have a local checkout, run `git clone https://github.com/abaan0/Student-Guesser.git` and `cd Student-Guesser`.
2. In the repository's PowerShell terminal, run:

   ```powershell
   git switch master
   git pull --ff-only
   git status
   git branch legacy-v1
   ```

   Ensure the working tree is clean before continuing. `legacy-v1` is a **local** backup branch. If it already exists, verify it points to the original program. Do not publish it just to preserve a backup.
3. Extract the v2 ZIP contents directly into this repository, replacing `main.py` and retaining `.git`. Do not create another nested project directory.
4. Import your original classmates locally:

   ```powershell
   python tools/migrate_legacy.py --git-ref legacy-v1
   python main.py --audit
   python -m unittest discover -s tests -v
   python main.py
   ```

   Alternative if you saved the old file separately: `python tools/migrate_legacy.py --source "C:\path\to\old_main.py"`.
5. Open `private/students.csv` and `private/questions.csv` with Excel if you want to improve the data. Save in CSV format. Review `private/review.csv` and `private/migration-report.json`. The importer refuses to overwrite an existing private directory; to retry, back it up and use a different `--out` directory.
6. Remove obsolete tracked PyCharm files and inspect the staged changes before committing:

   ```powershell
   git rm -r --ignore-unmatch .idea
   git add -A
   git status
   git diff --cached --stat
   git check-ignore private/students.csv
   ```

   Confirm **no `private/` files or personal information are staged**. Then:

   ```powershell
   git commit -m "Rebuild Student Guesser v2 with data-driven guessing"
   git push origin master
   ```

   If push is rejected, fetch and reconcile the changes instead of force-pushing.

## Database format

The public `data/` directory contains eight fictional examples. The private directory uses exactly the same format. The app accepts Yes, No and blank/Unknown cells (also TRUE/FALSE or 1/0). Empty cells are not treated as No.

**questions.csv**

```csv
id,question
football,Is your person good at football?
glasses,Does your person wear spectacles?
```

**students.csv**

```csv
name,football,glasses
Example Student A,Yes,No
Example Student B,No,Yes
Example Student C,Yes,
```

To add a student, add a new row in `students.csv`. To add a question, add an ID and question text to `questions.csv`, then add the same ID as a new column in `students.csv`. IDs must be unique lower-case identifiers; names must be unique (case-insensitive). Close and reopen the app after editing. For actual classmates, use neutral, consented information, not sensitive or insulting labels.

## Legacy migration and its limits

The importer parses the old Python source using `ast` without executing it. It follows every yes/no path, extracts every named character, merges synonymous neutral question wordings, and stores each person once. It deliberately excludes sensitive, private or ambiguous inside jokes and other unlisted questions. Only a trait that is consistently asserted on every path leading to that person is imported as Yes or No. Contradictory or partially documented values remain blank. The review file explains ambiguous observations; the audit identifies sparse or identical profiles.

The source contains 54 unique nonempty names and 73 named assignments. The new database is not a factual survey of those classmates; it is a starting point derived from the old program. Manually verify the retained traits, fill in missing information where appropriate, and add distinguishing neutral questions. Incomplete profiles may be impossible to identify uniquely. The old public Git history is not erased by this upgrade; if you want old personal information removed from public access, review repository visibility and Git history separately. Keep the original code and real database local. The `.gitignore` prevents normal accidental staging of `private/` but does not protect files you explicitly force-add or have tracked before.

## Guessing algorithm

- All students start with equal model weights. No manual question order is needed.
- Each Yes/No answer changes weights through a simple likelihood model: 0.92/0.08 for definite responses and 0.72/0.28 for probable responses. Unknown answers or unknown traits use 0.5. Contradictory answers reduce weight without deleting the person.
- The next question maximizes expected binary information gain using the current weights. Questions with no documented opposing traits are skipped.
- The engine suggests a guess when one candidate remains, when no informative questions remain, or when the leading model weight is at least 80%, at least three times the runner-up and at least three answered traits are documented. You may also guess manually or continue asking questions.
- You can reject a guess, undo an answer/rejection, or restart. Scores are relative model weights, not empirically calibrated probabilities. A small or sparse database can still give ambiguous or inaccurate guesses.
- For N people and Q unused questions, one question selection takes approximately O(NQ) time after ranking. No machine learning training is required.

## Folder structure

```text
Student-Guesser/
  main.py                       # Entry point and argument parsing
  Start Student Guesser.bat      # Windows launcher
  student_guesser/
    __init__.py
    data.py                     # CSV loader, validation and audit
    engine.py                   # Dynamic question selection and weighted matching
    ui.py                       # Desktop GUI
    cli.py                      # Terminal game
  data/
    questions.csv               # Fictional sample question bank
    students.csv                # Fictional sample people database
  tools/
    __init__.py
    migrate_legacy.py           # Safe, local legacy importer
  tests/
    test_engine.py              # Engine, CSV and migration regression tests
  .github/workflows/tests.yml   # Automated checks on pushes / pull requests
  .gitignore
  README.md
  private/                      # Generated locally; never committed
```

## Development

```powershell
python -m unittest discover -s tests -v
python main.py --demo --audit
```

The package has no runtime dependencies beyond Python's standard library. The public CI runs only against fictional or synthetic data. The original source is not included in the ZIP: the importer reads it from your local Git checkout. Migration tests use synthetic legacy trees. The GUI has also been smoke-tested with a virtual Linux display; Windows-specific visual rendering still needs a local test.
