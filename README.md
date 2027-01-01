\# diag\_pack\_pro



Own internal Windows diagnostic GUI built by \*\*Krebeke\*\* (`customtkinter`, `psutil`, PowerShell wrappers).



> \*\*Ownership \& Sales Notice:\*\* This is an original in-house development and \*\*is not sold separately as a standalone boxed product\*\*. It is maintained for personal/service diagnostic workflows (audit summaries, OBS/network checks, Event Viewer crash hints, and Before/After report comparisons).



\## Features

\- \*\*Audit\*\*: collects CPU, RAM, disk space, and OS metadata into local JSON reports, plus Markdown client summary export.

\- \*\*OBS \& Net\*\*: checks latency to `1.1.1.1` and scans the latest OBS Studio log for drops/overloads.

\- \*\*Event Viewer\*\*: reads recent `Error` and `Critical` entries from `Application` and/or `System` in a background thread, highlights green English crash hints (`ID 1000/1001/4101/6008/7023`, `DXGI`, `0xc0000005`, etc.), and exports `.txt`.

\- \*\*Before / After\*\*: compares two audit JSON snapshots to highlight differences.



\## Scope \& Safety

\- Read-only diagnostic workflow; does not modify registry keys or bypass anti-cheat systems.

\- Create a Windows Restore Point before making manual driver, service, or system changes.

\- Local outputs in `reports/` and `.venv/` are excluded from Git via `.gitignore`.



\## Local Setup

```cmd

python -m venv .venv

.venv\\Scripts\\activate

pip install -r requirements.txt

python app.py

