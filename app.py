import json
import os
import platform
import subprocess
import threading
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
import psutil

BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

CRASH_HINTS: dict[str, tuple[str, str]] = {
    "1000": (
        "Application Error",
        "Verify game/launcher files, VC++ Redistributables, and overlays (Discord, GeForce, RivaTuner).",
    ),
    "1001": (
        "Windows Error Reporting / Crash Dump",
        "Check dump/module details: common causes are GPU drivers, anti-cheat hooks, or corrupted shader cache.",
    ),
    "1002": (
        "Application Hang",
        "Check background utilities, power plans, anti-cheat services, or thermals/unstable overclocking.",
    ),
    "4101": (
        "Display Driver TDR Timeout",
        "GPU driver stopped responding: perform a clean driver reinstall and test clock/voltage stability.",
    ),
    "6008": (
        "Unexpected Shutdown",
        "Unclean shutdown/BSOD prior to boot: inspect power delivery, temps, and C:\\Windows\\Minidump.",
    ),
    "7023": (
        "Service Terminated With Error",
        "Service failed (launcher, anti-cheat, audio, or network): verify dependencies and launch permissions.",
    ),
    "7031": (
        "Service Crashed Unexpectedly",
        "Service exited unexpectedly: review recovery policy and .sys driver conflicts.",
    ),
    "7034": (
        "Service Crashed (No Recovery)",
        "Service crashed without restart: update client/launcher and check system file integrity.",
    ),
    "10016": (
        "DistributedCOM Permission",
        "Often harmless noise; avoid registry edits unless paired with actual game crashes.",
    ),
}

KEYWORD_HINTS: list[tuple[str, str]] = [
    ("dxgi", "DirectX/DXGI fault: clear shader cache, verify DirectX runtime, and check GPU stability."),
    ("0xc0000005", "Access violation: suspect memory/XMP instability, overlay hooks, or damaged binaries."),
    ("0xc000007b", "Mixed 32/64-bit DLL mismatch: reinstall both x86 and x64 Visual C++ Redistributables."),
    ("eac", "Easy Anti-Cheat conflict: verify anti-cheat files, drivers, and background hookers."),
    ("battleye", "BattlEye conflict: run launcher as administrator and check OS updates."),
    ("vgc", "Riot Vanguard / anti-cheat: verify service state and secure boot/integrity settings."),
    ("nvlddmkm", "NVIDIA driver (nvlddmkm): clean reinstall via DDU/NVCleanstall, verify power/OC."),
    ("atikmpag", "AMD driver (atikmpag): clean driver reinstall, check Shader Cache and GPU stability."),
]


class DiagPackProApp(ctk.CTk):
    def _collect_security_audit(self) -> dict:
        ps_script = """
$ErrorActionPreference = 'SilentlyContinue'
$bios = Get-CimInstance Win32_BIOS | Select-Object Manufacturer, SMBIOSBIOSVersion
$cs = Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model
$secureBoot = try { [string](Confirm-SecureBootUEFI) } catch { 'Unsupported/Legacy' }
$tpm = Get-CimInstance -Namespace 'root\\cimv2\\Security\\MicrosoftTpm' -ClassName Win32_Tpm |
    Select-Object IsActivated_InitialValue, IsEnabled_InitialValue, SpecVersion

$tpmPresent = [bool]$tpm
$tpmReady = if ($tpm) { [bool]$tpm.IsActivated_InitialValue -and [bool]$tpm.IsEnabled_InitialValue } else { $false }

[PSCustomObject]@{
    bios_manufacturer = $bios.Manufacturer
    bios_version      = $bios.SMBIOSBIOSVersion
    board_model       = "$($cs.Manufacturer) $($cs.Model)".Trim()
    secure_boot       = $secureBoot
    tpm_present       = $tpmPresent
    tpm_ready         = $tpmReady
    tpm_spec_version  = if ($tpm) { $tpm.SpecVersion } else { $null }
} | ConvertTo-Json -Compress
"""
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
        )
        raw = (res.stdout or "").strip()
        if not raw:
            return {"error": (res.stderr or "PowerShell returned no data").strip()}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": raw}
    def __init__(self) -> None:
        super().__init__()
        self.title("diag_pack PRO — Audit & Before/After")
        self.geometry("980x680")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.last_report_path: Path | None = None
        self.last_events_text: str = ""

        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=14, pady=14)

        self.tab_audit = self.tabs.add("Audit")
        self.tab_obs_net = self.tabs.add("OBS & Net")
        self.tab_events = self.tabs.add("Event Viewer")
        self.tab_diff = self.tabs.add("Before / After")

        self._build_audit_tab()
        self._build_obs_net_tab()
        self._build_events_tab()
        self._build_diff_tab()

    def _build_audit_tab(self) -> None:
        top = ctk.CTkFrame(self.tab_audit)
        top.pack(fill="x", padx=10, pady=10)

        ctk.CTkButton(top, text="Run PC Audit", command=self.run_audit).pack(side="left", padx=6)
        ctk.CTkButton(top, text="Export Client MD", command=self.export_client_md).pack(side="left", padx=6)
        ctk.CTkButton(top, text="Open Reports Folder", command=self.open_reports).pack(side="left", padx=6)

        self.audit_box = ctk.CTkTextbox(self.tab_audit, font=("Consolas", 12))
        self.audit_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _build_obs_net_tab(self) -> None:
        top = ctk.CTkFrame(self.tab_obs_net)
        top.pack(fill="x", padx=10, pady=10)

        ctk.CTkButton(top, text="Check Ping (1.1.1.1)", command=self.check_ping).pack(side="left", padx=6)
        ctk.CTkButton(top, text="Parse Latest OBS Log", command=self.parse_obs_log).pack(side="left", padx=6)

        self.obs_net_box = ctk.CTkTextbox(self.tab_obs_net, font=("Consolas", 12))
        self.obs_net_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _build_events_tab(self) -> None:
        top = ctk.CTkFrame(self.tab_events)
        top.pack(fill="x", padx=10, pady=10)

        self.event_source_var = ctk.StringVar(value="Both")
        ctk.CTkOptionMenu(
            top,
            values=["Both", "Application", "System"],
            variable=self.event_source_var,
            width=140,
        ).pack(side="left", padx=6)

        self.event_limit_var = ctk.StringVar(value="25")
        ctk.CTkOptionMenu(
            top,
            values=["15", "25", "50"],
            variable=self.event_limit_var,
            width=90,
        ).pack(side="left", padx=6)

        self.btn_load_events = ctk.CTkButton(
            top,
            text="Load Errors & Critical",
            command=self.load_events_async,
        )
        self.btn_load_events.pack(side="left", padx=6)

        ctk.CTkButton(top, text="Save Events TXT", command=self.save_events_txt).pack(side="left", padx=6)

        self.hints_box = ctk.CTkTextbox(self.tab_events, height=110, font=("Consolas", 11))
        self.hints_box.pack(fill="x", padx=10, pady=(0, 8))
        self.hints_box._textbox.tag_config("green_hint", foreground="#2ecc71")
        self._set_hints_box(
            "Crash hints will appear here automatically after loading events (ID 1000/1001/4101/6008/7023, DXGI, 0xc0000005, etc.)."
        )

        self.events_box = ctk.CTkTextbox(self.tab_events, font=("Consolas", 12))
        self.events_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.events_box._textbox.tag_config("green_tag", foreground="#2ecc71")

    def _set_hints_box(self, text: str) -> None:
        self.hints_box.configure(state="normal")
        self.hints_box.delete("1.0", "end")
        for line in text.splitlines():
            self.hints_box._textbox.insert("end", line + "\n", "green_hint")
        self.hints_box.configure(state="disabled")

    def _build_diff_tab(self) -> None:
        top = ctk.CTkFrame(self.tab_diff)
        top.pack(fill="x", padx=10, pady=10)

        ctk.CTkButton(top, text="Compare 2 Reports", command=self.compare_reports).pack(side="left", padx=6)

        self.diff_box = ctk.CTkTextbox(self.tab_diff, font=("Consolas", 12))
        self.diff_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def run_audit(self) -> None:
        vm = psutil.virtual_memory()
        disks = []
        for part in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(part.mountpoint)
                disks.append(
                    f"{part.device} {usage.free / (1024**3):.1f} / {usage.total / (1024**3):.1f} GB free"
                )
            except PermissionError:
                continue

        data = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "os": f"{platform.system()} {platform.release()} ({platform.version()})",
            "cpu_cores_logical": psutil.cpu_count(logical=True),
            "cpu_percent": psutil.cpu_percent(interval=0.4),
            "ram_total_gb": round(vm.total / (1024**3), 2),
            "ram_used_percent": vm.percent,
            "disks": disks,
        }

        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        out_path = REPORTS_DIR / f"audit_{stamp}.json"
        out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        self.last_report_path = out_path

        self.audit_box.delete("1.0", "end")
        self.audit_box.insert("end", f"Saved: {out_path}\n\n" + json.dumps(data, indent=2, ensure_ascii=False))

    def check_ping(self) -> None:
        res = subprocess.run(
            ["ping", "-n", "6", "1.1.1.1"],
            capture_output=True,
            text=True,
            encoding="cp866",
            errors="replace",
        )
        self.obs_net_box.delete("1.0", "end")
        self.obs_net_box.insert("end", res.stdout or res.stderr)

    def parse_obs_log(self) -> None:
        obs_dir = Path(os.environ.get("APPDATA", "")) / "obs-studio" / "logs"
        logs = sorted(obs_dir.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True) if obs_dir.exists() else []
        self.obs_net_box.delete("1.0", "end")
        if not logs:
            self.obs_net_box.insert("end", "OBS logs not found.")
            return

        latest = logs[0]
        lines = latest.read_text(encoding="utf-8", errors="replace").splitlines()[-400:]
        hits = [
            ln for ln in lines
            if any(k in ln.lower() for k in ("lagged", "skipped", "dropped", "overload", "error", "warning"))
        ]
        header = f"Latest OBS log: {latest}\nMatches (last 25):\n" + "-" * 50 + "\n"
        body = "\n".join(hits[-25:]) if hits else "No obvious drop/overload lines in tail."
        self.obs_net_box.insert("end", header + body)

    def load_events_async(self) -> None:
        source = self.event_source_var.get()
        limit = int(self.event_limit_var.get())
        self.btn_load_events.configure(state="disabled", text="Loading...")
        self.events_box.delete("1.0", "end")
        self.events_box.insert("end", "Reading Windows Event Viewer logs...\n")
        threading.Thread(target=self._fetch_events_worker, args=(source, limit), daemon=True).start()

    def _fetch_events_worker(self, source: str, limit: int) -> None:
        logs = ["Application", "System"] if source == "Both" else [source]
        ps_script = f"""
$ErrorActionPreference = 'SilentlyContinue'
$logs = @({', '.join(f"'{x}'" for x in logs)})
$items = foreach ($log in $logs) {{
    Get-WinEvent -FilterHashtable @{{ LogName = $log; Level = 1,2 }} -MaxEvents {limit} |
        Select-Object TimeCreated, LogName, LevelDisplayName, Id, ProviderName, Message
}}
$items | Sort-Object TimeCreated -Descending | Select-Object -First {limit} | ConvertTo-Json -Depth 2
"""
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        formatted, hints_text = self._format_events_and_hints(res.stdout, res.stderr)
        self.after(0, self._apply_events_result, formatted, hints_text)

    def _build_hints_summary(self, records: list[dict]) -> str:
        found_ids: dict[str, tuple[str, str]] = {}
        found_kw: dict[str, str] = {}

        for rec in records:
            event_id = str(rec.get("Id") or "").strip()
            msg_lower = f"{rec.get('ProviderName') or ''} {rec.get('Message') or ''}".lower()

            if event_id in CRASH_HINTS:
                found_ids[event_id] = CRASH_HINTS[event_id]

            for kw, tip in KEYWORD_HINTS:
                if kw in msg_lower:
                    found_kw[kw] = tip

        if not found_ids and not found_kw:
            return "No known crash pattern matches found — review details below."

        lines = []
        for event_id, (title, tip) in found_ids.items():
            lines.append(f"• ID {event_id} ({title}): {tip}")
        for kw, tip in found_kw.items():
            lines.append(f"• [{kw}]: {tip}")
        return "\n".join(lines)

    def _format_events_and_hints(self, stdout: str, stderr: str) -> tuple[str, str]:
        raw = (stdout or "").strip()
        if not raw:
            err = stderr.strip() or "No Error/Critical events found."
            return err, "No events to analyze."

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            text = raw + ("\n\nSTDERR:\n" + stderr.strip() if stderr.strip() else "")
            return text, "Failed to parse JSON from Event Viewer."

        records = parsed if isinstance(parsed, list) else [parsed]
        hints_text = self._build_hints_summary(records)

        lines = []
        for rec in records:
            event_id = str(rec.get("Id") or "").strip()
            msg = " ".join(str(rec.get("Message") or "").split())
            if len(msg) > 260:
                msg = msg[:257] + "..."
            hint_suffix = f"  [Hint: {CRASH_HINTS[event_id][0]}]" if event_id in CRASH_HINTS else ""
            lines.append(
                f"[{rec.get('TimeCreated')}] [{rec.get('LogName')}] "
                f"{rec.get('LevelDisplayName')} ID={event_id}{hint_suffix} | {rec.get('ProviderName')}\n"
                f"  {msg}"
            )
        formatted = "\n\n".join(lines) if lines else "No Error/Critical events found."
        return formatted, hints_text

    def _apply_events_result(self, text: str, hints_text: str) -> None:
        self.last_events_text = f"HINTS:\n{hints_text}\n\nEVENTS:\n{text}"
        self._set_hints_box(hints_text)

        self.events_box.delete("1.0", "end")
        for line in text.splitlines():
            if "[Hint:" in line:
                prefix, rest = line.split("[Hint:", 1)
                hint_part, suffix = rest.split("]", 1)
                self.events_box._textbox.insert("end", prefix)
                self.events_box._textbox.insert("end", f"[Hint:{hint_part}]", "green_tag")
                self.events_box._textbox.insert("end", suffix + "\n")
            else:
                self.events_box._textbox.insert("end", line + "\n")
        self.btn_load_events.configure(state="normal", text="Load Errors & Critical")

    def save_events_txt(self) -> None:
        content = self.events_box.get("1.0", "end").strip()
        if not content:
            messagebox.showinfo("Info", "Load events first.")
            return
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        out_path = REPORTS_DIR / f"events_{stamp}.txt"
        payload = self.last_events_text or content
        out_path.write_text(payload, encoding="utf-8")
        messagebox.showinfo("Saved", f"Saved: {out_path}")

    def compare_reports(self) -> None:
        before_file = filedialog.askopenfilename(title="Select BEFORE report", initialdir=REPORTS_DIR)
        if not before_file:
            return
        after_file = filedialog.askopenfilename(title="Select AFTER report", initialdir=REPORTS_DIR)
        if not after_file:
            return

        b_text = Path(before_file).read_text(encoding="utf-8", errors="replace")
        a_text = Path(after_file).read_text(encoding="utf-8", errors="replace")

        self.diff_box.delete("1.0", "end")
        try:
            b_json = json.loads(b_text)
            a_json = json.loads(a_text)
            keys = sorted(set(b_json.keys()) | set(a_json.keys()))
            out = []
            for k in keys:
                if b_json.get(k) != a_json.get(k):
                    out.append(f"[{k}]\n  BEFORE: {b_json.get(k)}\n  AFTER : {a_json.get(k)}")
            self.diff_box.insert("end", "\n".join(out) if out else "No differences found.")
        except json.JSONDecodeError:
            self.diff_box.insert("end", f"BEFORE len: {len(b_text)} chars\nAFTER len : {len(a_text)} chars")

    def export_client_md(self) -> None:
        if not self.last_report_path or not self.last_report_path.exists():
            messagebox.showinfo("Info", "Run PC Audit first.")
            return
        data = json.loads(self.last_report_path.read_text(encoding="utf-8"))
        md_path = self.last_report_path.with_suffix(".md")
        lines = [
            "# PC Optimization Audit Summary",
            f"- Date: {data.get('timestamp')}",
            f"- OS: {data.get('os')}",
            f"- CPU load: {data.get('cpu_percent')}% ({data.get('cpu_cores_logical')} threads)",
            f"- RAM: {data.get('ram_used_percent')}% of {data.get('ram_total_gb')} GB",
            "- Disks: " + "; ".join(data.get("disks", [])),
            "",
            "> Note: Create a Windows Restore Point before manual registry/driver changes.",
        ]
        md_path.write_text("\n".join(lines), encoding="utf-8")
        messagebox.showinfo("Exported", f"Saved: {md_path}")

    def open_reports(self) -> None:
        os.startfile(REPORTS_DIR)


if __name__ == "__main__":
    DiagPackProApp().mainloop()