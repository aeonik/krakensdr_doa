from datetime import datetime, timezone

import numpy as np
from variables import HZ_TO_MHZ

WATERFALL_HISTORY_ROWS = 120
MIN_VFO_BW_HZ = 100


def analysis_vfo_index(web_interface):
    output_vfo = web_interface.module_signal_processor.output_vfo
    if output_vfo >= 0:
        return output_vfo
    return web_interface.selected_vfo


def vfo_band_hz(web_interface, vfo_index=None):
    if vfo_index is None:
        vfo_index = analysis_vfo_index(web_interface)
    center_hz = web_interface.module_signal_processor.vfo_freq[vfo_index]
    bandwidth_hz = web_interface.module_signal_processor.vfo_bw[vfo_index]
    return center_hz - bandwidth_hz / 2, center_hz + bandwidth_hz / 2


def spectrum_vfo_shape(web_interface):
    lower_hz, upper_hz = vfo_band_hz(web_interface)
    return {
        "type": "rect",
        "xref": "x",
        "yref": "paper",
        "x0": lower_hz,
        "x1": upper_hz,
        "y0": 0,
        "y1": 1,
        "editable": True,
        "fillcolor": "rgba(0, 190, 70, 0.14)",
        "line": {"color": "rgb(30, 220, 100)", "width": 2},
        "layer": "above",
    }


def waterfall_vfo_shape(web_interface):
    lower_hz, upper_hz = vfo_band_hz(web_interface)
    return {
        "type": "rect",
        "xref": "x",
        "yref": "paper",
        "x0": lower_hz,
        "x1": upper_hz,
        "y0": 0,
        "y1": 1,
        "editable": False,
        "fillcolor": "rgba(0, 190, 70, 0.12)",
        "line": {"color": "rgb(30, 220, 100)", "width": 1},
        "layer": "above",
    }


def replay_cursor_shape(timestamp_ms):
    return {
        "type": "line",
        "xref": "paper",
        "yref": "y",
        "x0": 0,
        "x1": 1,
        "y0": timestamp_ms,
        "y1": timestamp_ms,
        "editable": True,
        "line": {"color": "rgb(255, 206, 0)", "width": 3},
        "layer": "above",
    }


def update_spectrum_control_shape(web_interface, spectrum_fig):
    spectrum_fig.update_layout(shapes=[spectrum_vfo_shape(web_interface)])


def update_waterfall_control_shapes(web_interface, waterfall_fig):
    shapes = [waterfall_vfo_shape(web_interface)]
    if web_interface.waterfall_replay_timestamp_ms is not None:
        shapes.append(replay_cursor_shape(web_interface.waterfall_replay_timestamp_ms))
    waterfall_fig.update_layout(shapes=shapes)


def apply_spectrum_shape_edit(web_interface, relayout_data):
    if not relayout_data:
        return None

    lower_hz, upper_hz = vfo_band_hz(web_interface)
    edited = False
    if "shapes[0].x0" in relayout_data:
        lower_hz = float(relayout_data["shapes[0].x0"])
        edited = True
    if "shapes[0].x1" in relayout_data:
        upper_hz = float(relayout_data["shapes[0].x1"])
        edited = True
    if not edited and "shapes" in relayout_data and relayout_data["shapes"]:
        shape = relayout_data["shapes"][0]
        if "x0" in shape and "x1" in shape:
            lower_hz = float(shape["x0"])
            upper_hz = float(shape["x1"])
            edited = True
    if not edited:
        return None

    lower_hz, upper_hz = sorted((lower_hz, upper_hz))
    sampling_bw_hz = web_interface.daq_fs * 10**6 / max(web_interface.module_signal_processor.dsp_decimation, 1)
    if sampling_bw_hz > 0:
        min_hz = web_interface.module_receiver.daq_center_freq - sampling_bw_hz / 2
        max_hz = web_interface.module_receiver.daq_center_freq + sampling_bw_hz / 2
        lower_hz = max(min(lower_hz, max_hz - MIN_VFO_BW_HZ), min_hz)
        upper_hz = min(max(upper_hz, min_hz + MIN_VFO_BW_HZ), max_hz)
    if upper_hz - lower_hz < MIN_VFO_BW_HZ:
        upper_hz = lower_hz + MIN_VFO_BW_HZ

    index = analysis_vfo_index(web_interface)
    center_hz = int(round((lower_hz + upper_hz) / 2))
    bandwidth_hz = int(round(upper_hz - lower_hz))
    web_interface.module_signal_processor.vfo_freq[index] = center_hz
    web_interface.module_signal_processor.vfo_bw[index] = bandwidth_hz
    return {
        "index": index,
        "center_mhz": center_hz * HZ_TO_MHZ,
        "bandwidth_hz": bandwidth_hz,
    }


def capture_waterfall_snapshot(web_interface):
    if web_interface.spectrum is None or web_interface.daq_timestamp_ms <= 0:
        return

    index = analysis_vfo_index(web_interface)
    doa_result = np.array([])
    doa_thetas = np.array([])
    if (
        web_interface.module_signal_processor.output_vfo >= 0
        and web_interface.doa_results
        and np.size(web_interface.doa_results[0])
    ):
        doa_result = np.array(web_interface.doa_results[0], copy=True)
        doa_thetas = np.array(web_interface.doa_thetas, copy=True)

    web_interface.waterfall_history.append(
        {
            "timestamp_ms": web_interface.daq_timestamp_ms,
            "spectrum": np.array(web_interface.spectrum[1, :], copy=True),
            "vfo_index": index,
            "vfo_center_hz": web_interface.module_signal_processor.vfo_freq[index],
            "vfo_bw_hz": web_interface.module_signal_processor.vfo_bw[index],
            "doa_result": doa_result,
            "doa_thetas": doa_thetas,
        }
    )


def populate_waterfall_history_figure(web_interface, waterfall_fig):
    rows = list(web_interface.waterfall_history)
    waterfall_fig.data[0]["z"] = [row["spectrum"] for row in rows]
    waterfall_fig.data[0]["y"] = [row["timestamp_ms"] for row in rows]
    update_waterfall_control_shapes(web_interface, waterfall_fig)


def _timestamp_ms(value):
    if isinstance(value, (int, float)):
        return int(value)
    value = value.replace("Z", "+00:00")
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return int(timestamp.timestamp() * 1000)


def replay_timestamp_from_relayout(relayout_data):
    if not relayout_data:
        return None

    for key in ("shapes[1].y0", "shapes[1].y1"):
        if key in relayout_data:
            return _timestamp_ms(relayout_data[key])
    if "shapes" in relayout_data and len(relayout_data["shapes"]) > 1:
        shape = relayout_data["shapes"][1]
        if "y0" in shape:
            return _timestamp_ms(shape["y0"])
    return None


def select_recorded_doa_at_time(web_interface, timestamp):
    if timestamp is None or not web_interface.waterfall_history:
        return None

    timestamp_ms = _timestamp_ms(timestamp)
    row = min(web_interface.waterfall_history, key=lambda history_row: abs(history_row["timestamp_ms"] - timestamp_ms))
    web_interface.waterfall_replay_timestamp_ms = row["timestamp_ms"]

    selected_lower, selected_upper = vfo_band_hz(web_interface)
    row_lower = row["vfo_center_hz"] - row["vfo_bw_hz"] / 2
    row_upper = row["vfo_center_hz"] + row["vfo_bw_hz"] / 2
    band_matches = (
        row["vfo_index"] == analysis_vfo_index(web_interface)
        and selected_lower < row_upper
        and selected_upper > row_lower
    )
    if not band_matches or not row["doa_result"].size:
        web_interface.waterfall_replay_active = False
        return {
            "row": row,
            "has_result": False,
            "status": "No recorded DoA result is available for the monitored VFO at that row.",
        }

    replay_time = datetime.fromtimestamp(row["timestamp_ms"] / 1000, tz=timezone.utc).strftime("%H:%M:%S.%f")[:-3]
    doa = row["doa_thetas"][np.argmax(row["doa_result"])]
    web_interface.waterfall_replay_active = True
    return {
        "row": row,
        "has_result": True,
        "doa_result": row["doa_result"],
        "doa_thetas": row["doa_thetas"],
        "doa": doa,
        "status": f"Replay: {replay_time} UTC recorded DoA row.",
    }
