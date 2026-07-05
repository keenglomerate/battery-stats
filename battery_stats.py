#!/usr/bin/env python3
import sys
import os
import platform
import subprocess
import json
import re

# Enable ANSI colors on Windows CMD/PowerShell if applicable
if platform.system() == "Windows":
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        # Enable ENABLE_VIRTUAL_TERMINAL_PROCESSING (0x0004)
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        # Fallback by invoking os.system which implicitly enables ANSI on Windows 10+
        os.system("")

# Styling ANSI codes
BOLD = "\033[1m"
GREEN = "\033[92m"
BLUE = "\033[94m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
RED = "\033[91m"
MAGENTA = "\033[95m"
GRAY = "\033[90m"
RESET = "\033[0m"

def make_progress_bar(percentage, width=30, filled_color=BLUE):
    if percentage is None:
        return "[" + "░" * width + "] N/A"
    
    pct = max(0.0, min(100.0, percentage))
    filled_len = int(round(width * pct / 100.0))
    empty_len = width - filled_len
    
    bar = filled_color + "█" * filled_len + RESET + "░" * empty_len
    return f"[{bar}] {BOLD}{percentage:.1f}%{RESET}"

def format_time(minutes):
    if minutes is None or minutes < 0:
        return "Calculating..."
    mins = int(minutes)
    if mins < 60:
        return f"{mins}m"
    hours = mins // 60
    remaining_mins = mins % 60
    if remaining_mins == 0:
        return f"{hours}h"
    return f"{hours}h {remaining_mins}m"

def get_health_category(soh):
    if soh is None:
        return "Unknown", GRAY
    if soh >= 90.0:
        return "Excellent", GREEN
    elif soh >= 80.0:
        return "Good", GREEN
    elif soh >= 70.0:
        return "Fair", YELLOW
    elif soh >= 50.0:
        return "Poor (Consider replacing)", YELLOW
    else:
        return "Degraded (Replace soon)", RED

def get_linux_batteries():
    base_path = "/sys/class/power_supply"
    if not os.path.exists(base_path):
        return []
    
    batteries = []
    for item in os.listdir(base_path):
        if item.startswith("BAT"):
            path = os.path.join(base_path, item)
            battery_info = {"name": item}
            
            def read_val(filename):
                filepath = os.path.join(path, filename)
                if os.path.exists(filepath):
                    try:
                        with open(filepath, "r") as f:
                            return f.read().strip()
                    except Exception:
                        pass
                return None

            status = read_val("status")
            capacity = read_val("capacity")
            
            energy_now = read_val("energy_now")
            energy_full = read_val("energy_full")
            energy_full_design = read_val("energy_full_design")
            
            charge_now = read_val("charge_now")
            charge_full = read_val("charge_full")
            charge_full_design = read_val("charge_full_design")
            
            power_now = read_val("power_now")
            current_now = read_val("current_now")
            voltage_now = read_val("voltage_now")
            cycle_count = read_val("cycle_count")
            model_name = read_val("model_name")
            manufacturer = read_val("manufacturer")

            # Resolve full names
            model = f"{manufacturer} {model_name}".strip() if manufacturer and model_name else (model_name or item)
            battery_info["model"] = model

            # SOH calculation
            soh = None
            full_cap_wh = None
            design_cap_wh = None
            if energy_full and energy_full_design:
                try:
                    f_val = float(energy_full)
                    d_val = float(energy_full_design)
                    soh = (f_val / d_val) * 100
                    full_cap_wh = f_val / 1000000.0
                    design_cap_wh = d_val / 1000000.0
                except ZeroDivisionError:
                    pass
            elif charge_full and charge_full_design:
                try:
                    f_val = float(charge_full)
                    d_val = float(charge_full_design)
                    soh = (f_val / d_val) * 100
                    # If we have voltage, we can estimate Wh. Otherwise we show Ah.
                    volts = float(voltage_now) / 1000000.0 if voltage_now else 12.0 # default estimate
                    full_cap_wh = (f_val / 1000000.0) * volts
                    design_cap_wh = (d_val / 1000000.0) * volts
                except ZeroDivisionError:
                    pass
            
            # SOC
            soc = None
            if capacity is not None:
                soc = float(capacity)
            elif energy_now and energy_full:
                soc = (float(energy_now) / float(energy_full)) * 100
            elif charge_now and charge_full:
                soc = (float(charge_now) / float(charge_full)) * 100
                
            # Time to full/empty
            time_remaining_min = None
            p_now_w = 0.0
            
            if power_now is not None:
                p_now_w = float(power_now) / 1000000.0
            elif current_now is not None and voltage_now is not None:
                p_now_w = (float(current_now) / 1000000.0) * (float(voltage_now) / 1000000.0)
                
            if status == "Charging":
                if energy_now and energy_full and p_now_w > 0:
                    diff_wh = (float(energy_full) - float(energy_now)) / 1000000.0
                    time_remaining_min = (diff_wh / p_now_w) * 60
                elif charge_now and charge_full and current_now:
                    curr_a = float(current_now) / 1000000.0
                    if curr_a > 0:
                        diff_ah = (float(charge_full) - float(charge_now)) / 1000000.0
                        time_remaining_min = (diff_ah / curr_a) * 60
            elif status == "Discharging":
                if energy_now and p_now_w > 0:
                    now_wh = float(energy_now) / 1000000.0
                    time_remaining_min = (now_wh / p_now_w) * 60
                elif charge_now and current_now:
                    curr_a = float(current_now) / 1000000.0
                    if curr_a > 0:
                        now_ah = float(charge_now) / 1000000.0
                        time_remaining_min = (now_ah / curr_a) * 60

            battery_info.update({
                "status": status if status else "Unknown",
                "soc": soc,
                "soh": soh,
                "full_cap_wh": full_cap_wh,
                "design_cap_wh": design_cap_wh,
                "cycle_count": int(cycle_count) if cycle_count else None,
                "time_remaining_min": time_remaining_min,
                "voltage": float(voltage_now)/1000000.0 if voltage_now else None,
                "power": p_now_w if p_now_w > 0 else None
            })
            batteries.append(battery_info)
            
    return batteries

def get_macos_batteries():
    try:
        res = subprocess.run(["ioreg", "-rn", "AppleSmartBattery"], capture_output=True, text=True, check=True)
        output = res.stdout
    except Exception:
        return []
        
    if not output:
        return []

    battery_info = {"name": "InternalBattery-0", "model": "Apple Smart Battery"}
    
    def extract_val(pattern_key, is_int=True, is_bool=False):
        match = re.search(f'"{pattern_key}"\\s*=\\s*([^\\n,]+)', output)
        if match:
            val = match.group(1).strip()
            val = val.strip('"')
            if is_bool:
                return val.lower() in ("yes", "true", "1")
            if is_int:
                try:
                    return int(val)
                except ValueError:
                    return None
            return val
        return None

    max_cap = extract_val("MaxCapacity")
    design_cap = extract_val("DesignCapacity")
    current_cap = extract_val("CurrentCapacity")
    cycle_count = extract_val("CycleCount")
    soc = extract_val("StateOfCharge")
    is_charging = extract_val("IsCharging", is_bool=True)
    fully_charged = extract_val("FullyCharged", is_bool=True)
    time_remaining = extract_val("TimeRemaining")
    voltage = extract_val("Voltage")
    amperage = extract_val("InstantAmperage") # mA

    soh = None
    if max_cap and design_cap:
        soh = (max_cap / design_cap) * 100
        
    status = "Unknown"
    if fully_charged:
        status = "Full"
    elif is_charging:
        status = "Charging"
    else:
        status = "Discharging"
        
    time_remaining_min = None
    if time_remaining is not None and time_remaining != 65535:
        time_remaining_min = time_remaining
        
    # Convert capacity to approximate Wh (mAh * voltage / 1000)
    voltage_v = float(voltage)/1000.0 if voltage else 12.0
    full_cap_wh = (max_cap * voltage_v / 1000.0) if max_cap else None
    design_cap_wh = (design_cap * voltage_v / 1000.0) if design_cap else None
    
    # Power calculation (Voltage * Current)
    power_w = None
    if voltage and amperage:
        power_w = abs(float(voltage) * float(amperage)) / 1000000.0 # uW to W

    battery_info.update({
        "status": status,
        "soc": float(soc) if soc is not None else None,
        "soh": soh,
        "full_cap_wh": full_cap_wh,
        "design_cap_wh": design_cap_wh,
        "cycle_count": cycle_count,
        "time_remaining_min": time_remaining_min,
        "voltage": voltage_v if voltage else None,
        "power": power_w
    })
    
    if battery_info["soc"] is None and current_cap and max_cap:
        battery_info["soc"] = (current_cap / max_cap) * 100
        
    return [battery_info]

def get_windows_batteries():
    # Use powershell CimInstance or WmiObject to fetch details
    cmd = [
        "powershell", 
        "-Command", 
        "Get-CimInstance -ClassName Win32_Battery | Select-Object DesignCapacity, FullChargeCapacity, EstimatedChargeRemaining, BatteryStatus, EstimatedRunTime, DeviceID, Name | ConvertTo-Json"
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = res.stdout.strip()
        if not data:
            return []
        parsed = json.loads(data)
        if isinstance(parsed, dict):
            batteries_raw = [parsed]
        else:
            batteries_raw = parsed
    except Exception:
        try:
            cmd_fallback = [
                "powershell",
                "-Command",
                "Get-WmiObject Win32_Battery | Select-Object DesignCapacity, FullChargeCapacity, EstimatedChargeRemaining, BatteryStatus, EstimatedRunTime, DeviceID, Name | ConvertTo-Json"
            ]
            res = subprocess.run(cmd_fallback, capture_output=True, text=True, check=True)
            data = res.stdout.strip()
            if not data:
                return []
            parsed = json.loads(data)
            if isinstance(parsed, dict):
                batteries_raw = [parsed]
            else:
                batteries_raw = parsed
        except Exception:
            return []
            
    batteries = []
    for bat in batteries_raw:
        status_code = bat.get("BatteryStatus")
        status = "Unknown"
        if status_code == 1:
            status = "Discharging"
        elif status_code == 2:
            status = "Unknown"
        elif status_code in (3, 11):
            status = "Full" if status_code == 3 else "Partially Charged"
        elif status_code in (6, 7, 8, 9):
            status = "Charging"
            
        soc = bat.get("EstimatedChargeRemaining")
        design_cap = bat.get("DesignCapacity")
        full_cap = bat.get("FullChargeCapacity")
        
        soh = None
        if full_cap and design_cap:
            soh = (full_cap / design_cap) * 100
            
        run_time = bat.get("EstimatedRunTime")
        time_remaining_min = None
        if run_time is not None and run_time != 71582788:
            time_remaining_min = run_time
            
        # WMI Capacity is usually in mWh, convert to Wh
        full_cap_wh = float(full_cap) / 1000.0 if full_cap else None
        design_cap_wh = float(design_cap) / 1000.0 if design_cap else None
            
        batteries.append({
            "name": bat.get("DeviceID", "Battery"),
            "model": bat.get("Name", "Windows Battery"),
            "status": status,
            "soc": float(soc) if soc is not None else None,
            "soh": soh,
            "full_cap_wh": full_cap_wh,
            "design_cap_wh": design_cap_wh,
            "cycle_count": None,
            "time_remaining_min": time_remaining_min,
            "voltage": None,
            "power": None
        })
    return batteries

def get_batteries():
    sys_type = platform.system()
    if sys_type == "Linux":
        return get_linux_batteries()
    elif sys_type == "Darwin":
        return get_macos_batteries()
    elif sys_type == "Windows":
        return get_windows_batteries()
    else:
        return []

def main():
    parser = argparse.ArgumentParser(description="Beautiful battery diagnostic dashboard for terminals.")
    parser.add_argument("--json", action="store_true", help="Output raw JSON data for scripting/status bars.")
    args = parser.parse_args()

    batteries = get_batteries()

    if args.json:
        print(json.dumps(batteries, indent=2))
        return

    if not batteries:
        print(f"{RED}{BOLD}Error:{RESET} No batteries detected on this device.")
        sys.exit(1)

    print()
    print(f"  {BOLD}┌────────────────────────────────────────────────────────┐{RESET}")
    print(f"  {BOLD}│             🔋 BATTERY DIAGNOSTIC DASHBOARD            │{RESET}")
    print(f"  {BOLD}└────────────────────────────────────────────────────────┘{RESET}")
    print()

    for idx, bat in enumerate(batteries):
        name = bat["name"]
        model = bat["model"]
        status = bat["status"]
        soc = bat["soc"]
        soh = bat["soh"]
        cycle_count = bat["cycle_count"]
        time_rem = bat["time_remaining_min"]
        voltage = bat["voltage"]
        power = bat["power"]
        
        # Color Status tag
        status_color = GRAY
        status_icon = "❓"
        if status == "Charging":
            status_color = GREEN
            status_icon = "🔌"
        elif status == "Discharging":
            status_color = YELLOW
            status_icon = "🔋"
        elif status == "Full":
            status_color = BLUE
            status_icon = "✅"

        status_tag = f"{status_color}{BOLD}[{status.upper()}]{RESET} {status_icon}"
        
        print(f"  {BOLD}Device {idx + 1}:{RESET} {CYAN}{name}{RESET} ({GRAY}{model}{RESET})")
        print(f"  {BOLD}Status:{RESET} {status_tag}")
        
        # SOH Capacity Info text
        capacity_str = ""
        if bat["full_cap_wh"] and bat["design_cap_wh"]:
            capacity_str = f" ({bat['full_cap_wh']:.2f} Wh / {bat['design_cap_wh']:.2f} Wh)"
            
        print()
        print(f"  {BOLD}[STATE OF CHARGE (SOC)]{RESET}")
        print(f"  {make_progress_bar(soc, filled_color=GREEN)}")
        
        print()
        print(f"  {BOLD}[STATE OF HEALTH (SOH)]{RESET}{GRAY}{capacity_str}{RESET}")
        
        health_cat, health_color = get_health_category(soh)
        print(f"  {make_progress_bar(soh, filled_color=health_color)}")
        print(f"  Health Category: {health_color}{BOLD}{health_cat}{RESET}")
        
        print()
        print(f"  {BOLD}TECHNICAL DETAILS:{RESET}")
        
        details = []
        if voltage is not None:
            details.append(f"Voltage:            {voltage:.2f} V")
        if power is not None:
            details.append(f"Power Draw:         {power:.2f} W")
        if cycle_count is not None:
            details.append(f"Charge Cycles:      {cycle_count} cycles")
            
        if time_rem is not None:
            time_str = format_time(time_rem)
            if status == "Charging":
                details.append(f"Time Until Full:    {GREEN}{BOLD}{time_str}{RESET}")
            else:
                details.append(f"Time Until Empty:   {YELLOW}{BOLD}{time_str}{RESET}")
        else:
            if status == "Charging":
                details.append(f"Time Until Full:    Calculating...")
            elif status == "Discharging":
                details.append(f"Time Until Empty:   Calculating...")
                
        if not details:
            print("    No additional detailed information available.")
        else:
            for item in details[:-1]:
                print(f"  ├─ {item}")
            print(f"  └─ {details[-1]}")
            
        print()
        if soh is not None:
            print(f"  {BOLD}HEALTH ASSESSMENT:{RESET}")
            if soh >= 90:
                print(f"  ● {GREEN}Excellent condition.{RESET} Your battery retains almost all of its original")
                print(f"    design capacity. Keep up your current charging habits!")
            elif soh >= 80:
                print(f"  ● {GREEN}Good condition.{RESET} Typical wear for an active device. No actions")
                print(f"    are required at this time.")
            elif soh >= 70:
                print(f"  ● {YELLOW}Fair condition.{RESET} The battery is starting to show signs of degradation.")
                print(f"    Avoid keeping it plugged in at 100% constantly to prolong its life.")
            elif soh >= 50:
                print(f"  ● {YELLOW}Poor condition.{RESET} Battery health is significantly degraded. You will")
                print(f"    notice shorter runtimes. Consider replacing the battery soon.")
            else:
                print(f"  ● {RED}Degraded.{RESET} SOH is critically low. Runtimes will be extremely short,")
                print(f"    and voltage stability could be compromised. Replacement is highly advised.")
        print()

if __name__ == "__main__":
    # Handle argparse import separately just to keep main neat
    import argparse
    main()
