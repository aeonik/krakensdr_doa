import numpy as np


def generate_ula_frame(
    *,
    channels,
    samples,
    sample_rate,
    tone_offset_hz,
    theta_deg,
    d_over_lambda,
    snr_db,
    rng,
    start_sample=0,
    source_tone_offsets_hz=None,
    source_tone_phases=None,
    source_tone_weights=None,
):
    """Generate one coherent ULA IQ frame using the app's steering convention."""
    sample_numbers = start_sample + np.arange(samples, dtype=np.float64)
    t = sample_numbers / sample_rate
    base = _coherent_baseband_source(
        t,
        tone_offset_hz,
        source_tone_offsets_hz,
        source_tone_phases,
        source_tone_weights,
    )

    theta = np.deg2rad(theta_deg)
    k = np.arange(channels, dtype=np.float32)
    phase = -2 * np.pi * d_over_lambda * k * np.sin(theta)

    signal = np.exp(1j * phase[:, None]) * base[None, :]

    signal_power = 1.0
    noise_power = signal_power / (10 ** (snr_db / 10))
    noise = rng.normal(0, np.sqrt(noise_power / 2), size=signal.shape) + 1j * rng.normal(
        0, np.sqrt(noise_power / 2), size=signal.shape
    )

    return (signal + noise).astype(np.complex64)


def _coherent_baseband_source(t, tone_offset_hz, source_tone_offsets_hz, source_tone_phases, source_tone_weights):
    if source_tone_offsets_hz is None:
        return np.exp(2j * np.pi * tone_offset_hz * t)

    base = np.zeros(t.size, dtype=np.complex128)
    for offset_hz, phase, weight in zip(source_tone_offsets_hz, source_tone_phases, source_tone_weights):
        frequency_hz = tone_offset_hz + offset_hz
        base += weight * np.exp(2j * np.pi * frequency_hz * t + 1j * phase)

    base_power = np.mean(np.abs(base) ** 2)
    if base_power > 0:
        base /= np.sqrt(base_power)
    return base


def estimate_ula_bartlett(frame, d_over_lambda=0.5):
    """Small dependency-free estimator for smoke tests."""
    correlation = frame @ frame.conj().T / frame.shape[1]
    channels = frame.shape[0]
    element_index = np.arange(channels, dtype=np.float32)
    y = -element_index * d_over_lambda

    scores = np.empty(360, dtype=np.float32)
    for theta_deg in range(360):
        theta = np.deg2rad(theta_deg)
        steering_vector = np.exp(1j * 2 * np.pi * y * np.sin(theta))
        scores[theta_deg] = np.abs(steering_vector.conj().T @ correlation @ steering_vector)

    return int(np.argmax(scores))


def mean_channel_coherence(frame):
    correlation = frame @ frame.conj().T / frame.shape[1]
    channel_power = np.real(np.diag(correlation))
    norm = np.sqrt(channel_power[:, None] * channel_power[None, :])
    coherence = np.abs(correlation / np.maximum(norm, np.finfo(np.float32).eps))
    off_diagonal = coherence[~np.eye(coherence.shape[0], dtype=bool)]
    return float(np.mean(off_diagonal))
