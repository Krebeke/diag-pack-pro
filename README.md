---

### 2. `README.md` для `Krebeke/diag-pack-pro` (GUI)

```markdown
# diag_pack_pro

Own Windows diagnostic GUI built by **Krebeke**: system audit, OBS/network checks, Event Viewer with crash hints, and **Before / After** report comparison.

## What it does
- **Audit**: saves a local JSON report (CPU, RAM, drives, OS) and exports a concise Markdown summary for clients.
- **OBS & Net**: checks ping to `1.1.1.1` and scans the latest OBS Studio logs for dropped frames or overloads.
- **Event Viewer**: reads `Error` and `Critical` events (`Application` / `System`) in the background, highlights green hints for common codes (`1000`, `1001`, `4101`, `6008`, `7023`, `DXGI`, `0xc0000005`), and exports `.txt`.
- **Before / After**: compares two JSON reports to clearly show what changed before and after work.

## What it does NOT do
- Does not download third-party utilities or bypass anti-cheat systems.
- Does not apply blind automatic changes—always create a Windows Restore Point before manual edits.
- Does not push `reports/` or `.venv/` to the repository (both are excluded via `.gitignore`).

## How to verify it yourself
1. Open `app.py` and review the logic (uses `psutil`, `customtkinter`, and local PowerShell calls).
2. Optionally, run the code through an AI code review or antivirus scan.

## How to run
```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
Public read-only PowerShell version for basic audits: https://github.com/Krebeke/diag-pack

Author: Krebeke. Original in-house development; not sold separately as a standalone boxed product. Resale and claiming this tool as your own product are prohibited.
