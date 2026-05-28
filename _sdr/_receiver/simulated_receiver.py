import logging
import os
import time

import numpy as np

try:
    from iq_header import IQHeader
    from synthetic_doa import generate_ula_frame
except ImportError:
    from .iq_header import IQHeader
    from .synthetic_doa import generate_ula_frame


def _settings_get(settings, key, default):
    if settings is None:
        return default
    if isinstance(settings, dict):
        return settings.get(key, default)
    return getattr(settings, key, default)


def _env_or_setting(settings, env_key, setting_key, default, value_type):
    value = os.getenv(env_key)
    if value is None:
        value = _settings_get(settings, setting_key, default)
    try:
        return value_type(value)
    except (TypeError, ValueError):
        return default


def _truthy(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")


class SimulatedReceiver:
    def __init__(self, data_que, settings=None, logging_level=10):
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging_level)
        self.data_que = data_que
        self.data_interface = "synthetic"
        self.rec_ip_addr = "127.0.0.1"

        center_freq_mhz = _env_or_setting(settings, "KRAKEN_SYNTHETIC_CENTER_FREQ_MHZ", "center_freq", 433.920, float)
        self.daq_center_freq = int(center_freq_mhz * 10**6)
        self.daq_rx_gain = _env_or_setting(settings, "KRAKEN_SYNTHETIC_GAIN_DB", "uniform_gain", 0, float)
        self.daq_agc = False
        self.receiver_connection_status = True

        self.M = _env_or_setting(settings, "KRAKEN_SYNTHETIC_CHANNELS", "synthetic_channels", 5, int)
        self.cpi_length = _env_or_setting(settings, "KRAKEN_SYNTHETIC_CPI_LENGTH", "synthetic_cpi_length", 262144, int)
        self.sample_rate = _env_or_setting(
            settings, "KRAKEN_SYNTHETIC_SAMPLE_RATE", "synthetic_sample_rate", 2400000, int
        )
        self.tone_offset_hz = self._default_tone_offset_hz(settings)
        self.theta_deg = _env_or_setting(settings, "KRAKEN_SYNTHETIC_THETA_DEG", "synthetic_theta_deg", 45.0, float)
        self.snr_db = _env_or_setting(settings, "KRAKEN_SYNTHETIC_SNR_DB", "synthetic_snr_db", 20.0, float)
        self.d_over_lambda = self._default_d_over_lambda(settings)
        self.signal_model = str(
            os.getenv("KRAKEN_SYNTHETIC_SIGNAL_MODEL", _settings_get(settings, "synthetic_signal_model", "multitone"))
        ).lower()
        self.signal_bandwidth_hz = _env_or_setting(
            settings, "KRAKEN_SYNTHETIC_SIGNAL_BW_HZ", "synthetic_signal_bandwidth_hz", 4000.0, float
        )
        self.signal_tone_count = _env_or_setting(
            settings, "KRAKEN_SYNTHETIC_SIGNAL_TONES", "synthetic_signal_tones", 9, int
        )
        self.sample_bit_depth = 64
        self.realtime = _truthy(
            os.getenv(
                "KRAKEN_SYNTHETIC_REALTIME",
                _settings_get(settings, "synthetic_realtime", "1"),
            )
        )

        rng_seed = _env_or_setting(settings, "KRAKEN_SYNTHETIC_SEED", "synthetic_seed", 0, int)
        self.rng = np.random.default_rng(rng_seed)
        self.iq_header = IQHeader()
        self.iq_samples = np.empty((self.M, self.cpi_length), dtype=np.complex64)
        self.iq_frame_bytes = None
        self._cpi_index = 0
        self._sample_index = 0
        self._next_frame_time = time.monotonic()
        self._source_tone_offsets_hz, self._source_tone_phases, self._source_tone_weights = self._source_tones()

        self._update_header()
        self._put_status("conn-ok")

    def _default_tone_offset_hz(self, settings):
        env_value = os.getenv("KRAKEN_SYNTHETIC_TONE_OFFSET_HZ")
        if env_value is not None:
            try:
                return float(env_value)
            except ValueError:
                return 0.0

        setting_value = _settings_get(settings, "synthetic_tone_offset_hz", None)
        if setting_value is not None:
            try:
                return float(setting_value)
            except (TypeError, ValueError):
                return 0.0

        vfo_freq = _settings_get(settings, "vfo_freq_0", None)
        if vfo_freq is not None:
            try:
                return float(vfo_freq) - self.daq_center_freq
            except (TypeError, ValueError):
                return 0.0

        return 0.0

    def _default_d_over_lambda(self, settings):
        env_value = os.getenv("KRAKEN_SYNTHETIC_D_OVER_LAMBDA")
        if env_value is not None:
            try:
                return float(env_value)
            except ValueError:
                return 0.5

        setting_value = _settings_get(settings, "synthetic_d_over_lambda", None)
        if setting_value is not None:
            try:
                return float(setting_value)
            except (TypeError, ValueError):
                return 0.5

        ant_spacing_meters = _settings_get(settings, "ant_spacing_meters", None)
        center_freq_mhz = _settings_get(settings, "center_freq", None)
        if ant_spacing_meters is not None and center_freq_mhz is not None:
            try:
                wavelength_m = 300 / float(center_freq_mhz)
                return float(ant_spacing_meters) / wavelength_m
            except (TypeError, ValueError, ZeroDivisionError):
                return 0.5

        return 0.5

    def _source_tones(self):
        if self.signal_model == "tone" or self.signal_tone_count <= 1 or self.signal_bandwidth_hz <= 0:
            return None, None, None

        tone_count = max(int(self.signal_tone_count), 1)
        tone_offsets_hz = np.linspace(
            -self.signal_bandwidth_hz / 2,
            self.signal_bandwidth_hz / 2,
            tone_count,
            dtype=np.float64,
        )
        phases = self.rng.uniform(0, 2 * np.pi, tone_count)
        weights = np.hanning(tone_count + 2)[1:-1]
        weights = weights / np.sqrt(np.sum(weights**2))
        return tone_offsets_hz, phases, weights

    def _put_status(self, status):
        try:
            self.data_que.put([[status]], False)
        except Exception:
            pass

    def _update_header(self):
        self.iq_header.sync_word = IQHeader.SYNC_WORD
        self.iq_header.frame_type = IQHeader.FRAME_TYPE_DATA
        self.iq_header.hardware_id = "SIMULATED"
        self.iq_header.unit_id = 0
        self.iq_header.active_ant_chs = self.M
        self.iq_header.ioo_type = 0
        self.iq_header.rf_center_freq = int(self.daq_center_freq)
        self.iq_header.adc_sampling_freq = int(self.sample_rate)
        self.iq_header.sampling_freq = int(self.sample_rate)
        self.iq_header.cpi_length = int(self.cpi_length)
        self.iq_header.time_stamp = int(time.time() * 1000)
        self.iq_header.daq_block_index = self._cpi_index
        self.iq_header.cpi_index = self._cpi_index
        self.iq_header.ext_integration_cntr = self._cpi_index
        self.iq_header.data_type = 0
        self.iq_header.sample_bit_depth = self.sample_bit_depth
        self.iq_header.adc_overdrive_flags = 0
        gain = 0 if self.daq_agc else int(float(self.daq_rx_gain) * 10)
        self.iq_header.if_gains = [gain] * 32
        self.iq_header.delay_sync_flag = 1
        self.iq_header.iq_sync_flag = 1
        self.iq_header.sync_state = 1
        self.iq_header.noise_source_state = 0
        self.iq_header.header_version = 7

    def _wait_for_frame_time(self):
        if not self.realtime or self.sample_rate <= 0:
            return

        now = time.monotonic()
        if self._next_frame_time > now:
            time.sleep(self._next_frame_time - now)
        self._next_frame_time = max(self._next_frame_time, now) + self.cpi_length / self.sample_rate

    def get_iq_online(self):
        if not self.receiver_connection_status:
            self.receiver_connection_status = True
            self._put_status("conn-ok")

        self._wait_for_frame_time()
        self._update_header()
        self.iq_samples = generate_ula_frame(
            channels=self.M,
            samples=self.cpi_length,
            sample_rate=self.sample_rate,
            tone_offset_hz=self.tone_offset_hz,
            theta_deg=self.theta_deg,
            d_over_lambda=self.d_over_lambda,
            snr_db=self.snr_db,
            rng=self.rng,
            start_sample=self._sample_index,
            source_tone_offsets_hz=self._source_tone_offsets_hz,
            source_tone_phases=self._source_tone_phases,
            source_tone_weights=self._source_tone_weights,
        )
        self._cpi_index += 1
        self._sample_index += self.cpi_length
        return 0

    def set_center_freq(self, center_freq):
        self.daq_center_freq = int(center_freq)
        self._put_status("config-ok")

    def set_if_gain(self, gain):
        self.daq_rx_gain = gain
        self.daq_agc = False
        self._put_status("config-ok")

    def set_if_agc(self):
        self.daq_agc = True
        self._put_status("config-ok")

    def eth_close(self):
        self.receiver_connection_status = False
        self._put_status("disconn-ok")
        return 0

    def close(self):
        return self.eth_close()
