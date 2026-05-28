import queue

try:
    from simulated_receiver import SimulatedReceiver
    from synthetic_doa import estimate_ula_bartlett, mean_channel_coherence
except ImportError:
    from .simulated_receiver import SimulatedReceiver
    from .synthetic_doa import estimate_ula_bartlett, mean_channel_coherence


def main():
    receiver = SimulatedReceiver(
        queue.Queue(),
        settings={
            "synthetic_realtime": "0",
            "synthetic_theta_deg": 45.0,
            "synthetic_snr_db": 30.0,
            "synthetic_signal_bandwidth_hz": 4000.0,
            "synthetic_signal_tones": 9,
        },
        logging_level=50,
    )
    failed = receiver.get_iq_online()
    if failed:
        raise SystemExit("failed to generate frame")

    print(f"generated frame shape={receiver.iq_samples.shape} dtype={receiver.iq_samples.dtype}")
    estimated_doa = estimate_ula_bartlett(receiver.iq_samples, receiver.d_over_lambda)
    coherence = mean_channel_coherence(receiver.iq_samples)
    print(f"estimated_doa≈{estimated_doa}deg")
    print(f"mean_channel_coherence={coherence:.3f}")
    if abs(estimated_doa - 45) > 3:
        raise SystemExit("estimated DoA outside expected range")
    if coherence < 0.95:
        raise SystemExit("channel coherence outside expected range")
    print("ok")


if __name__ == "__main__":
    main()
