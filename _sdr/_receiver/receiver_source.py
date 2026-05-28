import os

try:
    from recorded_receiver import RecordedReceiver
    from simulated_receiver import SimulatedReceiver
except ImportError:
    from .recorded_receiver import RecordedReceiver
    from .simulated_receiver import SimulatedReceiver


def _settings_get(settings, key, default):
    if settings is None:
        return default
    if isinstance(settings, dict):
        return settings.get(key, default)
    return getattr(settings, key, default)


def receiver_source_from_settings(settings=None):
    source = os.getenv("KRAKEN_RECEIVER_SOURCE", _settings_get(settings, "receiver_source", "real"))
    source = str(source).strip().lower()
    if source == "simulated":
        return "synthetic"
    if source not in ("real", "synthetic", "recorded"):
        return "real"
    return source


def make_receiver(data_que, settings=None, data_interface=None, logging_level=10):
    source = receiver_source_from_settings(settings)

    if source == "synthetic":
        return SimulatedReceiver(data_que=data_que, settings=settings, logging_level=logging_level)

    if source == "recorded":
        return RecordedReceiver(data_que=data_que, settings=settings, logging_level=logging_level)

    if data_interface is None:
        data_interface = _settings_get(settings, "data_interface", "eth")

    try:
        from kraken_sdr_receiver import ReceiverRTLSDR
    except ImportError:
        from .kraken_sdr_receiver import ReceiverRTLSDR

    return ReceiverRTLSDR(data_que=data_que, data_interface=data_interface, logging_level=logging_level)
