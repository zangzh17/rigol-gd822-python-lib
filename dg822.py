"""Rigol DG822 Dual-Channel Function/Arbitrary Waveform Generator Python Control Library

Authors: Zihan Zang & Claude Opus

Control the Rigol DG822 via USB (USBTMC / PyVISA).
Supports: waveform configuration, burst mode, output control, channel coupling, etc.

Usage example::

    from dg822 import DG822

    dg = DG822()
    dg.connect()  # Auto-discover, or pass a VISA address

    # Channel 1: 1 kHz sine, 2 Vpp
    dg.set_waveform(1, "SIN", freq=1e3, amp=2, offset=0)
    dg.output_on(1)

    # Channel 2: Burst mode, 5 pulses
    dg.set_waveform(2, "PULSE", freq=10e3, amp=3)
    dg.set_burst(2, mode="TRIG", ncycles=5, trig_source="INT", period=0.01)
    dg.burst_on(2)
    dg.output_on(2)

    dg.close()
"""

from __future__ import annotations

import time
from typing import Literal

import pyvisa

# -- Type aliases --
Channel = Literal[1, 2]
WaveformType = Literal[
    "SIN", "SQU", "RAMP", "PULSE", "NOIS", "DC", "HARM", "USER", "SEQ",
]
BurstMode = Literal["TRIG", "INF", "GAT"]
TrigSource = Literal["INT", "EXT", "MAN"]
TrigSlope = Literal["POS", "NEG"]
IdleLevel = Literal["FPT", "TOP", "CENT", "BOTT"]
ImpedanceValue = float | Literal["INF"]

# Rigol USB Vendor/Product ID (for auto-discovery)
RIGOL_VID = 0x1AB1
DG822_PID = 0x0643


class DG822:
    """Rigol DG822 dual-channel function/arbitrary waveform generator controller."""

    def __init__(self, timeout_ms: int = 5000):
        self._rm: pyvisa.ResourceManager | None = None
        self._inst: pyvisa.resources.Resource | None = None
        self._timeout_ms = timeout_ms

    # -- Connection / Disconnection ------------------------------------

    def connect(self, address: str | None = None) -> str:
        """Connect to the instrument.

        Args:
            address: VISA resource string, e.g. ``"USB0::6833::1603::DG8A...::0::INSTR"``.
                     If None, auto-discovers the first Rigol DG822.

        Returns:
            Instrument IDN string.
        """
        self._rm = pyvisa.ResourceManager()
        if address is None:
            address = self._auto_find()
        self._inst = self._rm.open_resource(address)
        self._inst.timeout = self._timeout_ms
        idn = self.query("*IDN?")
        return idn

    def close(self):
        """Close the connection."""
        if self._inst:
            self._inst.close()
            self._inst = None
        if self._rm:
            self._rm.close()
            self._rm = None

    def _auto_find(self) -> str:
        """Auto-discover a USB-connected DG822."""
        resources = self._rm.list_resources()
        for r in resources:
            # USB VISA address format: USB0::VID::PID::SERIAL::0::INSTR
            parts = str(r).split("::")
            if len(parts) >= 3:
                try:
                    vid = int(parts[1], 0)
                    pid = int(parts[2], 0)
                    if vid == RIGOL_VID and pid == DG822_PID:
                        return str(r)
                except ValueError:
                    continue
        raise RuntimeError(
            f"DG822 not found. Available resources: {resources}\n"
            "Check USB connection or specify the address parameter manually."
        )

    def list_resources(self) -> tuple:
        """List all VISA resources."""
        if self._rm is None:
            self._rm = pyvisa.ResourceManager()
        return self._rm.list_resources()

    # -- Low-level communication ---------------------------------------

    def write(self, cmd: str):
        """Send a SCPI command."""
        self._inst.write(cmd)

    def query(self, cmd: str) -> str:
        """Send a query and return the result."""
        return self._inst.query(cmd).strip()

    def write_raw(self, data: bytes):
        """Send raw byte data (for arbitrary waveform upload)."""
        self._inst.write_raw(data)

    def reset(self):
        """Reset the instrument to factory defaults."""
        self.write("*RST")
        self.write("*CLS")

    def check_error(self) -> str:
        """Query the error queue. Returns '0,"No error"' if no error."""
        return self.query(":SYST:ERR?")

    # -- Output control ------------------------------------------------

    def output_on(self, ch: Channel):
        """Enable channel output."""
        self.write(f":OUTP{ch} ON")

    def output_off(self, ch: Channel):
        """Disable channel output."""
        self.write(f":OUTP{ch} OFF")

    def set_output(self, ch: Channel, on: bool):
        """Set channel output state."""
        self.write(f":OUTP{ch} {'ON' if on else 'OFF'}")

    def get_output(self, ch: Channel) -> bool:
        """Query channel output state."""
        return self.query(f":OUTP{ch}?") == "ON"

    def set_impedance(self, ch: Channel, value: ImpedanceValue = "INF"):
        """Set output impedance.

        Args:
            value: Impedance value (1-10000 ohm) or ``"INF"`` (high-Z).
        """
        if isinstance(value, str) and value.upper() == "INF":
            self.write(f":OUTP{ch}:IMP INF")
        else:
            self.write(f":OUTP{ch}:IMP {value}")

    def set_polarity(self, ch: Channel, inverted: bool = False):
        """Set output polarity."""
        pol = "INV" if inverted else "NORM"
        self.write(f":OUTP{ch}:POL {pol}")

    # -- Waveform setup ------------------------------------------------

    def set_waveform(
        self,
        ch: Channel,
        waveform: WaveformType,
        *,
        freq: float | None = None,
        amp: float | None = None,
        offset: float | None = None,
        phase: float | None = None,
    ):
        """Set waveform type and basic parameters in one call.

        Uses the :APPLy command for quick configuration.
        Unspecified parameters keep the instrument's current values.

        Args:
            ch: Channel (1 or 2).
            waveform: Waveform type (SIN/SQU/RAMP/PULSE/NOIS/DC/HARM/USER/SEQ).
            freq: Frequency (Hz). Not applicable for NOIS and DC.
            amp: Amplitude (Vpp). Not applicable for DC.
            offset: DC offset (V).
            phase: Start phase (degrees). Not applicable for NOIS and DC.
        """
        wf = waveform.upper()

        if wf == "SEQ":
            self.write(f":SOUR{ch}:APPL:SEQ")
            return

        if wf in ("NOIS", "DC"):
            if wf == "DC":
                val = offset if offset is not None else 0
                self.write(f":SOUR{ch}:APPL:DC {val}")
            else:
                params = []
                params.append(str(amp) if amp is not None else "DEF")
                params.append(f",{offset}" if offset is not None else ",DEF")
                self.write(f":SOUR{ch}:APPL:NOIS {params[0]}{params[1]}")
            return

        # Build :APPLy command (freq,amp,offset,phase)
        cmd_map = {
            "SIN": "SIN", "SQU": "SQU", "RAMP": "RAMP",
            "PULSE": "PULS", "HARM": "HARM", "USER": "USER",
        }
        parts = []
        parts.append(str(freq) if freq is not None else "DEF")
        parts.append(str(amp) if amp is not None else "DEF")
        parts.append(str(offset) if offset is not None else "DEF")
        parts.append(str(phase) if phase is not None else "DEF")
        param_str = ",".join(parts)
        self.write(f":SOUR{ch}:APPL:{cmd_map[wf]} {param_str}")

    def get_waveform(self, ch: Channel) -> str:
        """Query current waveform configuration. Returns 'type,freq,amp,offset,phase'."""
        return self.query(f":SOUR{ch}:APPL?")

    # -- Individual waveform parameters --

    def set_freq(self, ch: Channel, freq: float):
        """Set frequency (Hz)."""
        self.write(f":SOUR{ch}:FREQ {freq}")

    def get_freq(self, ch: Channel) -> float:
        return float(self.query(f":SOUR{ch}:FREQ?"))

    def set_amp(self, ch: Channel, amp: float):
        """Set amplitude (in current unit)."""
        self.write(f":SOUR{ch}:VOLT {amp}")

    def get_amp(self, ch: Channel) -> float:
        return float(self.query(f":SOUR{ch}:VOLT?"))

    def set_amp_unit(self, ch: Channel, unit: Literal["VPP", "VRMS", "DBM"] = "VPP"):
        """Set amplitude unit."""
        self.write(f":SOUR{ch}:VOLT:UNIT {unit}")

    def set_offset(self, ch: Channel, offset: float):
        """Set DC offset (V)."""
        self.write(f":SOUR{ch}:VOLT:OFFS {offset}")

    def get_offset(self, ch: Channel) -> float:
        return float(self.query(f":SOUR{ch}:VOLT:OFFS?"))

    def set_phase(self, ch: Channel, phase: float):
        """Set start phase (degrees, 0-360)."""
        self.write(f":SOUR{ch}:PHAS {phase}")

    def get_phase(self, ch: Channel) -> float:
        return float(self.query(f":SOUR{ch}:PHAS?"))

    def align_phase(self):
        """Align the phase of both channels."""
        self.write(":SOUR1:PHAS:INIT")

    # -- Square wave parameters --

    def set_square_duty(self, ch: Channel, duty: float):
        """Set square wave duty cycle (%, 0.01-99.99)."""
        self.write(f":SOUR{ch}:FUNC:SQU:DCYC {duty}")

    def get_square_duty(self, ch: Channel) -> float:
        return float(self.query(f":SOUR{ch}:FUNC:SQU:DCYC?"))

    # -- Ramp parameters --

    def set_ramp_symmetry(self, ch: Channel, symmetry: float):
        """Set ramp symmetry (%, 0-100)."""
        self.write(f":SOUR{ch}:FUNC:RAMP:SYMM {symmetry}")

    # -- Pulse parameters --

    def set_pulse_width(self, ch: Channel, width: float):
        """Set pulse width (seconds)."""
        self.write(f":SOUR{ch}:PULS:WIDT {width}")

    def set_pulse_duty(self, ch: Channel, duty: float):
        """Set pulse duty cycle (%)."""
        self.write(f":SOUR{ch}:PULS:DCYC {duty}")

    def set_pulse_edge(
        self,
        ch: Channel,
        leading: float | None = None,
        trailing: float | None = None,
    ):
        """Set pulse leading/trailing edge time (seconds)."""
        if leading is not None:
            self.write(f":SOUR{ch}:PULS:TRAN {leading}")
        if trailing is not None:
            self.write(f":SOUR{ch}:PULS:TRAN:TRA {trailing}")

    # -- Burst mode ----------------------------------------------------

    def set_burst(
        self,
        ch: Channel,
        *,
        mode: BurstMode = "TRIG",
        ncycles: int | None = None,
        trig_source: TrigSource = "INT",
        period: float | None = None,
        delay: float | None = None,
        phase: float | None = None,
        idle: IdleLevel | float | None = None,
        trig_slope: TrigSlope | None = None,
        trig_out: TrigSlope | Literal["OFF"] | None = None,
        gate_polarity: Literal["NORM", "INV"] | None = None,
    ):
        """Configure burst mode parameters.

        Args:
            ch: Channel.
            mode: Burst mode - ``"TRIG"`` (N-cycle), ``"INF"`` (infinite), ``"GAT"`` (gated).
            ncycles: Number of cycles (1-1000000), only for TRIG mode.
            trig_source: Trigger source - ``"INT"`` / ``"EXT"`` / ``"MAN"``.
            period: Burst period (seconds), only for internal trigger.
            delay: Trigger delay (seconds, 0-100).
            phase: Burst start phase (degrees, 0-360).
            idle: Idle level - ``"FPT"`` / ``"TOP"`` / ``"CENT"`` / ``"BOTT"`` or voltage value.
            trig_slope: External trigger edge - ``"POS"`` / ``"NEG"``.
            trig_out: Trigger output - ``"POS"`` / ``"NEG"`` / ``"OFF"``.
            gate_polarity: Gate polarity - ``"NORM"`` / ``"INV"``, only for GAT mode.
        """
        self.write(f":SOUR{ch}:BURS:MODE {mode}")
        self.write(f":SOUR{ch}:BURS:TRIG:SOUR {trig_source}")

        if ncycles is not None and mode == "TRIG":
            self.write(f":SOUR{ch}:BURS:NCYC {ncycles}")

        if period is not None:
            self.write(f":SOUR{ch}:BURS:INT:PER {period}")

        if delay is not None:
            self.write(f":SOUR{ch}:BURS:TDEL {delay}")

        if phase is not None:
            self.write(f":SOUR{ch}:BURS:PHAS {phase}")

        if idle is not None:
            self.write(f":SOUR{ch}:BURS:IDLE {idle}")

        if trig_slope is not None:
            self.write(f":SOUR{ch}:BURS:TRIG:SLOP {trig_slope}")

        if trig_out is not None:
            self.write(f":SOUR{ch}:BURS:TRIG:TRIGO {trig_out}")

        if gate_polarity is not None and mode == "GAT":
            self.write(f":SOUR{ch}:BURS:GATE:POL {gate_polarity}")

    def burst_on(self, ch: Channel):
        """Enable burst mode."""
        self.write(f":SOUR{ch}:BURS ON")

    def burst_off(self, ch: Channel):
        """Disable burst mode."""
        self.write(f":SOUR{ch}:BURS OFF")

    def set_burst_state(self, ch: Channel, on: bool):
        """Set burst mode state."""
        self.write(f":SOUR{ch}:BURS {'ON' if on else 'OFF'}")

    def get_burst_state(self, ch: Channel) -> bool:
        return self.query(f":SOUR{ch}:BURS?") == "ON"

    def trigger(self, ch: Channel | None = None):
        """Send a software trigger.

        Args:
            ch: Channel to trigger. If None, uses ``*TRG`` for global trigger.
        """
        if ch is None:
            self.write("*TRG")
        else:
            self.write(f":SOUR{ch}:BURS:TRIG")

    # -- Channel coupling ----------------------------------------------

    def set_freq_coupling(
        self,
        on: bool,
        mode: Literal["OFFS", "RAT"] | None = None,
        value: float | None = None,
    ):
        """Set frequency coupling.

        Args:
            on: Enable/disable.
            mode: ``"OFFS"`` (offset) or ``"RAT"`` (ratio).
            value: Offset value (Hz) or ratio value.
        """
        if mode is not None:
            self.write(f":COUP1:FREQ:MODE {mode}")
        if value is not None:
            if mode == "RAT":
                self.write(f":COUP1:FREQ:RAT {value}")
            else:
                self.write(f":COUP1:FREQ:OFFS {value}")
        self.write(f":COUP1:FREQ {'ON' if on else 'OFF'}")

    def set_amp_coupling(
        self,
        on: bool,
        mode: Literal["OFFS", "RAT"] | None = None,
        value: float | None = None,
    ):
        """Set amplitude coupling."""
        if mode is not None:
            self.write(f":COUP1:AMPL:MODE {mode}")
        if value is not None:
            if mode == "RAT":
                self.write(f":COUP1:AMPL:RAT {value}")
            else:
                self.write(f":COUP1:AMPL:OFFS {value}")
        self.write(f":COUP1:AMPL {'ON' if on else 'OFF'}")

    def set_phase_coupling(
        self,
        on: bool,
        mode: Literal["OFFS", "RAT"] | None = None,
        value: float | None = None,
    ):
        """Set phase coupling."""
        if mode is not None:
            self.write(f":COUP1:PHAS:MODE {mode}")
        if value is not None:
            if mode == "RAT":
                self.write(f":COUP1:PHAS:RAT {value}")
            else:
                self.write(f":COUP1:PHAS:DEV {value}")
        self.write(f":COUP1:PHAS {'ON' if on else 'OFF'}")

    def set_trigger_coupling(self, on: bool):
        """Set trigger coupling (global)."""
        self.write(f":COUP:TRIG {'ON' if on else 'OFF'}")

    # -- System commands -----------------------------------------------

    def idn(self) -> str:
        """Query instrument identification."""
        return self.query("*IDN?")

    def lock_panel(self, lock: bool = True):
        """Lock/unlock front panel keys."""
        self.write(f":SYST:KLOC {'ON' if lock else 'OFF'}")

    def set_display_brightness(self, brightness: int):
        """Set display brightness (0-100)."""
        self.write(f":SYST:DISP:BRIG {brightness}")

    def beep(self):
        """Emit a beep sound."""
        self.write(":SYST:BEEP")

    def copy_ch1_to_ch2(self):
        """Copy all channel 1 settings to channel 2."""
        self.write(":SYST:CSC")

    # -- Arbitrary waveform --------------------------------------------

    def upload_arb(
        self,
        ch: Channel,
        data: list[int],
        sample_rate: float,
        amp: float | None = None,
        offset: float | None = None,
        phase: float | None = None,
    ):
        """Upload 16-bit arbitrary waveform data.

        Args:
            ch: Channel.
            data: Sample data list, values range -32768 to +32767.
            sample_rate: Sample rate (Sa/s).
            amp: Amplitude (Vpp).
            offset: Offset (V).
            phase: Phase (degrees).
        """
        import struct

        self.output_off(ch)
        self.write(f":SOUR{ch}:APPL:SEQ")
        self.write(f":SOUR{ch}:FUNC:SEQ:FILT INS")

        # Pack as 16-bit little-endian signed integers
        raw = struct.pack(f"<{len(data)}h", *data)

        # Send in chunks (max 65536 bytes per chunk)
        chunk_size = 65536
        offset_byte = 0
        while offset_byte < len(raw):
            remaining = len(raw) - offset_byte
            if remaining > chunk_size:
                chunk = raw[offset_byte : offset_byte + chunk_size]
                header = self._ieee_header(len(chunk))
                self._inst.write_raw(
                    f":SOUR{ch}:TRAC:DATA:DAC16 VOLATILE,CON,".encode()
                    + header
                    + chunk
                )
                time.sleep(0.1)
            else:
                chunk = raw[offset_byte : offset_byte + remaining]
                header = self._ieee_header(len(chunk))
                self._inst.write_raw(
                    f":SOUR{ch}:TRAC:DATA:DAC16 VOLATILE,END,".encode()
                    + header
                    + chunk
                )
                time.sleep(0.1)
            offset_byte += chunk_size

        self.write(f":SOUR{ch}:FUNC:SEQ:SRAT {sample_rate}")
        if amp is not None:
            self.write(f":SOUR{ch}:VOLT {amp}")
        if offset is not None:
            self.write(f":SOUR{ch}:VOLT:OFFS {offset}")
        if phase is not None:
            self.write(f":SOUR{ch}:PHAS {phase}")

    @staticmethod
    def _ieee_header(length: int) -> bytes:
        """Generate IEEE 488.2 definite-length block header (#<N><length>)."""
        len_str = str(length)
        return f"#{len(len_str)}{len_str}".encode()

    # -- Convenience methods -------------------------------------------

    def all_off(self):
        """Disable all channel outputs."""
        self.output_off(1)
        self.output_off(2)

    def all_on(self):
        """Enable all channel outputs."""
        self.output_on(1)
        self.output_on(2)

    def status(self) -> dict:
        """Get a status summary for both channels."""
        info = {"idn": self.idn()}
        for ch in (1, 2):
            info[f"ch{ch}"] = {
                "output": self.get_output(ch),
                "waveform": self.get_waveform(ch),
                "freq": self.get_freq(ch),
                "amp": self.get_amp(ch),
                "offset": self.get_offset(ch),
                "phase": self.get_phase(ch),
                "burst": self.get_burst_state(ch),
            }
        return info

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def __repr__(self):
        connected = self._inst is not None
        return f"<DG822 connected={connected}>"
