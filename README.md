# Rigol DG822 Python Control Library

Control the Rigol DG822 dual-channel function/arbitrary waveform generator via USB (USBTMC).

**Authors:** Zihan Zang & Claude Opus

## Prerequisites

### 1. Install uv (Python Package Manager)

This project uses [uv](https://docs.astral.sh/uv/) — a fast Python package and project manager written in Rust. It replaces pip, virtualenv, and pyenv in a single tool, and automatically manages Python versions and dependencies.

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS / Linux:**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

After installation, restart your terminal and verify:

```bash
uv --version
```

> You do **not** need to install Python separately — uv will automatically download and manage the correct Python version for this project.

### 2. Install NI-VISA Driver

A VISA driver is required for USB communication with the instrument.

**Windows:**

1. Download NI-VISA from: <https://www.ni.com/en/support/downloads/drivers/download.ni-visa.html>
2. Run the installer — select at least **NI-VISA Runtime** (the full development suite is not required)
3. Restart your computer after installation
4. Connect the DG822 via USB — it should appear as a **USB Test & Measurement device** in Device Manager

**macOS / Linux:**

- NI-VISA is also available for macOS and Linux from the same download page
- Alternatively, on Linux the pure-Python backend `pyvisa-py` with `pyusb` can work without NI-VISA:
  ```bash
  uv add pyusb
  ```
  You may need to configure udev rules for USB access on Linux.

### 3. Verify the Connection

After installing NI-VISA and connecting the DG822, verify it is detected:

```bash
uv run python -c "import pyvisa; rm = pyvisa.ResourceManager(); print(rm.list_resources())"
```

You should see something like:

```
('USB0::0x1AB1::0x0643::DG8Axxxxxxxxx::INSTR', ...)
```

If the list is empty, check:
- USB cable is connected (use the rear USB port on the DG822)
- NI-VISA is installed and the computer was restarted
- The instrument is powered on

## Installation

Clone the repository, then install dependencies — uv handles everything automatically on first run:

```bash
uv run examples.py status
```

Or install dependencies explicitly:

```bash
uv sync
```

## Quick Start

```python
from dg822 import DG822

dg = DG822()
dg.connect()  # Auto-discovers DG822, or pass a VISA address

# CH1: 1 kHz sine, 2 Vpp
dg.set_waveform(1, "SIN", freq=1e3, amp=2)
dg.output_on(1)

dg.close()
```

Context manager is supported:

```python
with DG822() as dg:
    dg.connect()
    dg.set_waveform(1, "SIN", freq=1e3, amp=2)
    dg.output_on(1)
```

To connect to a specific instrument (when multiple VISA devices are present):

```python
dg.connect("USB0::0x1AB1::0x0643::DG8A242201845::0::INSTR")
```

## Examples

```bash
uv run examples.py status    # Query instrument status
uv run examples.py sine      # Basic sine wave
uv run examples.py dual      # Dual channel output
uv run examples.py burst     # N-cycle burst
uv run examples.py manual    # Manual trigger burst
uv run examples.py gated     # Gated burst
uv run examples.py both      # Dual channel burst
uv run examples.py phase     # Phase coupling
uv run examples.py freq      # Frequency coupling
uv run examples.py quick     # Ultrasonic drive burst
```

## API Reference

### Connection

| Method | Description |
|--------|-------------|
| `connect(address=None)` | Connect to instrument (None = auto-discover) |
| `close()` | Disconnect |
| `list_resources()` | List all VISA resources |
| `reset()` | Reset to factory defaults (`*RST`) |
| `idn()` | Query instrument identification |

### Output Control

| Method | Description |
|--------|-------------|
| `output_on(ch)` | Enable channel output |
| `output_off(ch)` | Disable channel output |
| `set_output(ch, on)` | Set output state |
| `get_output(ch)` | Query output state |
| `all_on()` / `all_off()` | Enable/disable all channels |
| `set_impedance(ch, value)` | Set impedance (1-10000 ohm or `"INF"`) |
| `set_polarity(ch, inverted)` | Set output polarity |

### Waveform Configuration

| Method | Description |
|--------|-------------|
| `set_waveform(ch, type, *, freq, amp, offset, phase)` | Set waveform in one call |
| `get_waveform(ch)` | Query current waveform config |
| `set_freq(ch, freq)` | Set frequency (Hz) |
| `set_amp(ch, amp)` | Set amplitude |
| `set_amp_unit(ch, unit)` | Set amplitude unit (`VPP`/`VRMS`/`DBM`) |
| `set_offset(ch, offset)` | Set DC offset |
| `set_phase(ch, phase)` | Set start phase (0-360) |
| `align_phase()` | Align CH1/CH2 phase |

**Waveform types**: `SIN`, `SQU`, `RAMP`, `PULSE`, `NOIS`, `DC`, `HARM`, `USER`, `SEQ`

#### Waveform-Specific Parameters

```python
dg.set_square_duty(ch, 30)            # Square wave duty cycle (%)
dg.set_ramp_symmetry(ch, 75)          # Ramp symmetry (%)
dg.set_pulse_width(ch, 1e-6)          # Pulse width (seconds)
dg.set_pulse_duty(ch, 20)             # Pulse duty cycle (%)
dg.set_pulse_edge(ch, leading=20e-9, trailing=20e-9)  # Edge time (seconds)
```

### Burst Mode

```python
dg.set_burst(
    ch,
    mode="TRIG",        # "TRIG" (N-cycle) / "INF" (infinite) / "GAT" (gated)
    ncycles=5,           # Cycle count (1-1000000)
    trig_source="INT",   # "INT" (internal) / "EXT" (external) / "MAN" (manual)
    period=0.01,         # Burst period in seconds (internal trigger only)
    delay=0,             # Trigger delay in seconds
    phase=0,             # Burst start phase in degrees
    idle="FPT",          # Idle level: "FPT"/"TOP"/"CENT"/"BOTT" or voltage
    trig_slope="POS",    # External trigger edge: "POS"/"NEG"
    trig_out="POS",      # Trigger output: "POS"/"NEG"/"OFF"
    gate_polarity="NORM", # Gate polarity: "NORM"/"INV" (GAT mode only)
)
dg.burst_on(ch)          # Enable burst
dg.burst_off(ch)         # Disable burst
dg.trigger(ch)           # Software trigger (manual mode)
```

| Mode | Description | Trigger Source |
|------|-------------|----------------|
| `TRIG` | Output N complete cycles per trigger | INT/EXT/MAN |
| `INF` | Output continuously after trigger, stop on next trigger | EXT/MAN |
| `GAT` | Output while gate signal is active | EXT |

| Trigger Source | Description |
|----------------|-------------|
| `INT` | Auto-trigger at interval set by `period` |
| `EXT` | External trigger input (rear panel) |
| `MAN` | Front panel Trig button or `dg.trigger(ch)` |

### Channel Coupling

```python
# Frequency coupling: CH2 = CH1 * 2
dg.set_freq_coupling(on=True, mode="RAT", value=2)

# Amplitude coupling: CH2 = CH1 + 0.5V
dg.set_amp_coupling(on=True, mode="OFFS", value=0.5)

# Phase coupling: CH2 = CH1 + 90 degrees
dg.set_phase_coupling(on=True, mode="OFFS", value=90)

# Trigger coupling: triggering one channel triggers both
dg.set_trigger_coupling(True)
```

### Arbitrary Waveform

```python
import numpy as np

# Generate waveform data (-32768 to +32767)
t = np.linspace(0, 1, 10000, endpoint=False)
data = (np.sin(2 * np.pi * t) * 32767).astype(int).tolist()

dg.upload_arb(ch=1, data=data, sample_rate=1e6, amp=2)
dg.output_on(1)
```

### System & Query

```python
dg.status()                          # Get full status of both channels
dg.check_error()                     # Query error queue
dg.lock_panel(True)                  # Lock front panel
dg.copy_ch1_to_ch2()                 # Copy CH1 settings to CH2
dg.beep()                            # Emit a beep
dg.set_display_brightness(80)        # Set display brightness (0-100)
dg.write(":SOUR1:FREQ 5000")        # Send raw SCPI command
result = dg.query(":SOUR1:FREQ?")   # Send raw SCPI query
```

## DG822 Key Specifications

| Parameter | Range |
|-----------|-------|
| Sine frequency | 1 uHz - 25 MHz |
| Square frequency | 1 uHz - 10 MHz |
| Ramp frequency | 1 uHz - 500 kHz |
| Pulse frequency | 1 uHz - 10 MHz |
| Amplitude (High-Z) | 2 mVpp - 20 Vpp |
| Amplitude (50 ohm) | 1 mVpp - 10 Vpp |
| Offset (High-Z) | +/-(10 - amp/2) V |
| Sample rate | Up to 125 MSa/s |
| Waveform memory | 2 Mpts (optional 8 Mpts) |
| Burst cycles | 1 - 1,000,000 |
| Burst period | 1 us - 500 s |
| Resolution | 16 bit |

## Notes

- **Burst/modulation/sweep are mutually exclusive** — enabling burst automatically disables modulation and sweep
- **Impedance setting only affects display** — changing impedance does not change the actual output voltage, only the displayed value
- **dBm unit requires finite impedance** — dBm is not available in High-Z mode
- **Frequency counter uses CH2** — enabling the counter disables CH2 output
- **Burst period auto-adjusts** — if the period is too short for the configured cycle count, the instrument increases it automatically
