# resources/ (raw inputs; agents may add files under the rules below)

Course/project material and raw inputs. Generated or derived output goes to the gitignored `data/` folder instead.

## Who may write here
Every member's agent may add files, with these limits (full text in COMMON.md section 4):

1. Write only in a subfolder you own or a **new** one you create, named after the source id.
2. Never modify or delete files someone else added.
3. Log every dataset in `resources/SOURCES.md` section D (id, who, date, license, notes); check the license first.
4. Heavy files are gitignored and shared via the team Drive; commit only light files.

Default owners: `videos/`, `benchmark/`, `README.md`, `SOURCES.md` are P1; `disease_images/` is P4.

## What is committed
- Light files (PDFs, CSV, JSON, small images, notes) are committed.
- Heavy files (videos, archives, weights, `resources/videos/`, `resources/disease_images/`) are gitignored. Share them through the team Drive and record where each one came from in `SOURCES.md`.

Status: candidate datasets are researched in `SOURCES.md` (license, size, how to download). P1 downloads videos (P1-02, `scripts/fetch_resources.py`), P4 downloads disease images (P4-02). P1 keeps the "resource -> member" table in COMMON.md current.
