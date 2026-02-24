"""Rigol DG822 Usage Examples

Authors: Zihan Zang & Claude Opus

Run: uv run examples.py <example_name>
(Requires DG822 connected via USB)
"""

import sys

from dg822 import DG822


def example_basic_sine():
    """Example 1: Basic sine wave output"""
    with DG822() as dg:
        dg.connect()

        # CH1: 1 kHz, 2 Vpp sine wave
        dg.set_waveform(1, "SIN", freq=1e3, amp=2, offset=0, phase=0)
        dg.set_impedance(1, "INF")
        dg.output_on(1)

        # CH2: 1 kHz, 2 Vpp sine wave
        dg.set_waveform(2, "SIN", freq=1e3, amp=2, offset=0, phase=0)
        dg.set_impedance(2, "INF")
        dg.output_on(2)

        print("CH1: 1 kHz Sine, 2 Vpp")
        print(dg.status())


def example_dual_channel():
    """Example 2: Dual channel with different waveforms"""
    with DG822() as dg:
        dg.connect()

        # CH1: 10 kHz square wave, 3.3 Vpp, 1.65V offset (0~3.3V)
        dg.set_waveform(1, "SQU", freq=10e3, amp=3.3, offset=1.65)
        dg.set_square_duty(1, 50)
        dg.set_impedance(1, "INF")

        # CH2: 100 kHz pulse, 5 Vpp
        dg.set_waveform(2, "PULSE", freq=100e3, amp=5, offset=0)
        dg.set_pulse_width(2, 2e-6)       # 2 us pulse width
        dg.set_pulse_edge(2, leading=20e-9, trailing=20e-9)  # 20 ns edges
        dg.set_impedance(2, "INF")

        dg.all_on()
        print("Dual channel output enabled")


def example_burst_triggered():
    """Example 3: N-cycle burst mode (internal trigger)"""
    with DG822() as dg:
        dg.connect()

        # CH1: 10 kHz sine, 5 cycles per burst
        dg.set_waveform(1, "SIN", freq=10e3, amp=2)
        dg.set_impedance(1, 50)
        dg.set_burst(
            1,
            mode="TRIG",
            ncycles=5,
            trig_source="INT",
            period=0.005,   # 5 ms burst period
            delay=0,
            phase=0,
            idle="FPT",     # Idle at first point of waveform
        )
        dg.burst_on(1)
        dg.output_on(1)

        print("CH1: Burst mode, 5 cycles @ 10 kHz, repeating every 5 ms")


def example_burst_manual():
    """Example 4: Manual trigger burst (software trigger)"""
    with DG822() as dg:
        dg.connect()

        # CH2: 1 MHz sine, burst 10 cycles, manual trigger
        dg.set_waveform(2, "SIN", freq=1e6, amp=1)
        dg.set_impedance(2, 50)
        dg.set_burst(
            2,
            mode="TRIG",
            ncycles=10,
            trig_source="MAN",
        )
        dg.burst_on(2)
        dg.output_on(2)

        input("Press Enter to trigger...")
        dg.trigger(2)
        print("Burst triggered once")

        input("Press Enter to trigger again...")
        dg.trigger(2)
        print("Burst triggered twice")


def example_burst_gated():
    """Example 5: Gated burst mode"""
    with DG822() as dg:
        dg.connect()

        # CH1: 50 kHz square wave, external gate
        dg.set_waveform(1, "SQU", freq=50e3, amp=3.3, offset=1.65)
        dg.set_burst(
            1,
            mode="GAT",
            trig_source="EXT",
            gate_polarity="NORM",  # Output when gate is high
        )
        dg.burst_on(1)
        dg.output_on(1)

        print("CH1: Gated burst, waiting for external gate signal")


def example_burst_both_channels():
    """Example 6: Burst on both channels"""
    with DG822() as dg:
        dg.connect()

        # CH1: Sine burst
        dg.set_waveform(1, "SIN", freq=5e3, amp=2)
        dg.set_burst(1, mode="TRIG", ncycles=3, trig_source="INT", period=0.002)
        dg.burst_on(1)

        # CH2: Pulse burst
        dg.set_waveform(2, "PULSE", freq=20e3, amp=3)
        dg.set_pulse_width(2, 10e-6)
        dg.set_burst(2, mode="TRIG", ncycles=8, trig_source="INT", period=0.001)
        dg.burst_on(2)

        # Enable trigger coupling - both channels trigger simultaneously
        dg.set_trigger_coupling(True)

        dg.all_on()
        print("Dual channel burst enabled with trigger coupling")


def example_phase_coupling():
    """Example 7: Phase coupling - maintain fixed phase offset between channels"""
    with DG822() as dg:
        dg.connect()

        # Two channels at same frequency, 90 degree phase difference
        dg.set_waveform(1, "SIN", freq=1e3, amp=2, phase=0)
        dg.set_waveform(2, "SIN", freq=1e3, amp=2, phase=90)

        # Phase coupling: CH2 = CH1 + 90 degrees
        dg.set_phase_coupling(on=True, mode="OFFS", value=90)

        dg.all_on()
        dg.align_phase()

        print("Phase coupling: CH2 = CH1 + 90 deg")


def example_freq_coupling():
    """Example 8: Frequency coupling - CH2 freq always 2x CH1"""
    with DG822() as dg:
        dg.connect()

        dg.set_waveform(1, "SIN", freq=1e3, amp=2)
        dg.set_waveform(2, "SIN", freq=2e3, amp=2)

        # Frequency ratio coupling
        dg.set_freq_coupling(on=True, mode="RAT", value=2)

        dg.all_on()
        print("Frequency coupling: CH2 = CH1 * 2")
        print("Changing CH1 frequency will automatically update CH2")


def example_query_status():
    """Example 9: Query instrument status"""
    with DG822() as dg:
        dg.connect()

        status = dg.status()
        print(f"Instrument: {status['idn']}")
        for ch in (1, 2):
            info = status[f"ch{ch}"]
            print(f"\nCH{ch}:")
            print(f"  Output: {'ON' if info['output'] else 'OFF'}")
            print(f"  Waveform: {info['waveform']}")
            print(f"  Frequency: {info['freq']:.6g} Hz")
            print(f"  Amplitude: {info['amp']:.4g} Vpp")
            print(f"  Offset: {info['offset']:.4g} V")
            print(f"  Phase: {info['phase']:.1f} deg")
            print(f"  Burst: {'ON' if info['burst'] else 'OFF'}")

        err = dg.check_error()
        print(f"\nError status: {err}")


def example_quick_setup():
    """Example 10: Quick setup - ultrasonic drive burst"""
    with DG822() as dg:
        dg.connect()
        dg.reset()

        # CH1: 40 kHz sine burst, 100 cycles per burst
        dg.set_waveform(1, "SIN", freq=40e3, amp=10, offset=0)
        dg.set_impedance(1, 50)
        dg.set_burst(
            1,
            mode="TRIG",
            ncycles=100,
            trig_source="INT",
            period=0.01,    # 100 Hz repetition rate
            idle="CENT",
        )
        dg.burst_on(1)
        dg.output_on(1)

        # CH2: Sync signal, same rep rate but low amplitude
        dg.set_waveform(2, "SQU", freq=100, amp=3.3, offset=1.65)
        dg.set_impedance(2, "INF")
        dg.output_on(2)

        print("Ultrasonic drive burst configured")


if __name__ == "__main__":
    examples = {
        "sine": example_basic_sine,
        "dual": example_dual_channel,
        "burst": example_burst_triggered,
        "manual": example_burst_manual,
        "gated": example_burst_gated,
        "both": example_burst_both_channels,
        "phase": example_phase_coupling,
        "freq": example_freq_coupling,
        "status": example_query_status,
        "quick": example_quick_setup,
    }

    if len(sys.argv) < 2 or sys.argv[1] not in examples:
        print("Usage: uv run examples.py <example_name>")
        print(f"Available: {', '.join(examples.keys())}")
        sys.exit(1)

    examples[sys.argv[1]]()
