import json
import logging
import os
import time
from pathlib import Path

import numpy as np

try:
    from iq_header import IQHeader
except ImportError:
    from .iq_header import IQHeader


def _settings_get(settings, key, default):
    if settings is None:
        return default
    if isinstance(settings, dict):
        return settings.get(key, default)
    return getattr(settings, key, default)


def _truthy(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")


class RecordedReceiver:
    def __init__(self, data_que, settings=None, logging_level=10):
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging_level)
        self.data_que = data_que
        self.data_interface = "recorded"
        self.rec_ip_addr = "127.0.0.1"
        self.receiver_connection_status = False

        recording_dir = os.getenv("KRAKEN_RECORDING_DIR", _settings_get(settings, "recording_dir", ""))
        self.recording_dir = Path(recording_dir).expanduser() if recording_dir else None
        self.loop = _truthy(os.getenv("KRAKEN_RECORDED_LOOP", _settings_get(settings, "recorded_loop", "1")))
        self.realtime = _truthy(
            os.getenv("KRAKEN_RECORDED_REALTIME", _settings_get(settings, "recorded_realtime", "0"))
        )
        self._next_frame_time = time.monotonic()
        self._frame_index = 0
        self._frames = []
        self._metadata = {}

        self.daq_center_freq = 433920000
        self.daq_rx_gain = 0
        self.daq_agc = False
        self.M = 5
        self.cpi_length = 262144
        self.sample_rate = 2400000
        self.sample_bit_depth = 64
        self.iq_header = IQHeader()
        self.iq_samples = np.empty((self.M, self.cpi_length), dtype=np.complex64)
        self.iq_frame_bytes = None

        self._load_recording()
        self._update_header()

    def _put_status(self, status):
        try:
            self.data_que.put([[status]], False)
        except Exception:
            pass

    def _load_recording(self):
        if self.recording_dir is None:
            self.logger.error("KRAKEN_RECORDING_DIR or recording_dir is required for recorded receiver source")
            return

        metadata_path = self.recording_dir / "metadata.json"
        try:
            with metadata_path.open("r", encoding="utf-8") as file:
                self._metadata = json.load(file)
        except OSError as error:
            self.logger.error("Could not read recorded receiver metadata %s: %s", metadata_path, error)
            return

        self.daq_center_freq = int(self._metadata.get("center_freq", self.daq_center_freq))
        self.sample_rate = int(self._metadata.get("sample_rate", self.sample_rate))
        self.M = int(self._metadata.get("channels", self.M))
        self.cpi_length = int(self._metadata.get("cpi_length", self.cpi_length))
        self.sample_bit_depth = int(self._metadata.get("sample_bit_depth", self.sample_bit_depth))

        self._frames = sorted(self.recording_dir.glob("frame_*.npy"))
        if not self._frames:
            self.logger.error("No frame_*.npy files found in %s", self.recording_dir)
            return

        self.receiver_connection_status = True
        self._put_status("conn-ok")

    def _update_header(self):
        self.iq_header.sync_word = IQHeader.SYNC_WORD
        self.iq_header.frame_type = IQHeader.FRAME_TYPE_DATA
        self.iq_header.hardware_id = "RECORDED"
        self.iq_header.unit_id = 0
        self.iq_header.active_ant_chs = self.M
        self.iq_header.ioo_type = 0
        self.iq_header.rf_center_freq = int(self.daq_center_freq)
        self.iq_header.adc_sampling_freq = int(self.sample_rate)
        self.iq_header.sampling_freq = int(self.sample_rate)
        self.iq_header.cpi_length = int(self.cpi_length)
        self.iq_header.time_stamp = int(time.time() * 1000)
        self.iq_header.daq_block_index = self._frame_index
        self.iq_header.cpi_index = self._frame_index
        self.iq_header.ext_integration_cntr = self._frame_index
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
        if not self.receiver_connection_status or not self._frames:
            self.iq_header = IQHeader()
            self.iq_samples = np.empty(0)
            return -1

        if self._frame_index >= len(self._frames):
            if not self.loop:
                self.iq_header = IQHeader()
                self.iq_samples = np.empty(0)
                return -1
            self._frame_index = 0

        self._wait_for_frame_time()
        frame_path = self._frames[self._frame_index]
        frame = np.load(frame_path)
        expected_shape = (self.M, self.cpi_length)
        if frame.shape != expected_shape:
            self.logger.error("Recorded frame %s has shape %s, expected %s", frame_path, frame.shape, expected_shape)
            self.iq_header = IQHeader()
            self.iq_samples = np.empty(0)
            return -1

        self.iq_samples = np.ascontiguousarray(frame.astype(np.complex64, copy=False))
        self._update_header()
        self._frame_index += 1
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
