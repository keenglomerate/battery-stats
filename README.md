# Battery Diagnostic Dashboard 🔋

A lightweight, zero-dependency, cross-platform terminal utility written in Python to check battery stats including **State of Charge (SOC)**, **State of Health (SOH)**, voltage, charge cycles, and time remaining until full/empty.

Supports **Linux**, **macOS**, and **Windows** out of the box.

---

## Features
- 🚀 **Zero Dependencies:** Uses only Python standard library. No packages to install.
- 🎨 **Visual Dashboard:** Beautiful terminal interface with colored progress bars and Unicode box-drawing characters.
- ⚙️ **Cross-Platform:**
  - **Linux:** Reads directly from `/sys/class/power_supply/`.
  - **macOS:** Queries Apple hardware registry using `ioreg`.
  - **Windows:** Queries WMI/CIM battery information using PowerShell.
- 💻 **Developer Friendly:** Supports `--json` output format for integration with bar panels (like Waybar, i3bar, polybar, etc.).
- 🩺 **Health Assessment:** Calculates health categories (Excellent, Good, Fair, Poor, Degraded) and offers actionable battery conservation tips.

---

## Preview
```ansi
  ┌────────────────────────────────────────────────────────┐
  │             🔋 BATTERY DIAGNOSTIC DASHBOARD            │
  └────────────────────────────────────────────────────────┘

  Device 1: BAT0 (Celxpert LNV-5B10W13897)
  Status: [DISCHARGING] 🔋

  [STATE OF CHARGE (SOC)]
  [███████████░░░░░░░░░░░░░░░░░░░] 37.0%

  [STATE OF HEALTH (SOH)] (38.69 Wh / 45.73 Wh)
  [█████████████████████████░░░░░] 84.6%
  Health Category: Good

  TECHNICAL DETAILS:
  ├─ Voltage:            10.66 V
  ├─ Power Draw:         11.11 W
  ├─ Charge Cycles:      304 cycles
  └─ Time Until Empty:   1h 18m

  HEALTH ASSESSMENT:
  ● Good condition. Typical wear for an active device. No actions
    are required at this time.
```

---

## Installation & Usage

Simply clone the repository and run the script:

```bash
git clone <your-repo-url>
cd battery-stats
chmod +x battery_stats.py
./battery_stats.py
```

### JSON Output (for scripts/status bars)
To output raw JSON data:
```bash
python3 battery_stats.py --json
```

---

## License
MIT License. Feel free to use and modify!
