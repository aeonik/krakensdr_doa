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


def replay_boundary_shape(timestamp_ms):
    return {
        "type": "line",
        "xref": "paper",
        "yref": "y",
        "x0": 0,
        "x1": 1,
        "y0": timestamp_ms,
        "y1": timestamp_ms,
        "editable": False,
        "line": {"color": "rgb(255, 206, 0)", "width": 3},
        "layer": "above",
    }


def update_spectrum_control_shape(web_interface, spectrum_fig):
    spectrum_fig.update_layout(shapes=[spectrum_vfo_shape(web_interface)])


def update_waterfall_control_shapes(web_interface, waterfall_fig):
    shapes = []
    if web_interface.waterfall_replay_interval_ms is not None:
        shapes = [replay_boundary_shape(timestamp_ms) for timestamp_ms in web_interface.waterfall_replay_interval_ms]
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


def waterfall_band_segment(history_row):
    lower_hz = history_row["vfo_center_hz"] - history_row["vfo_bw_hz"] / 2
    upper_hz = history_row["vfo_center_hz"] + history_row["vfo_bw_hz"] / 2
    timestamp_ms = history_row["timestamp_ms"]
    return [lower_hz, upper_hz, None], [timestamp_ms, timestamp_ms, None]


def populate_waterfall_history_figure(web_interface, waterfall_fig):
    rows = list(web_interface.waterfall_history)
    waterfall_fig.data[0]["z"] = [row["spectrum"] for row in rows]
    waterfall_fig.data[0]["y"] = [row["timestamp_ms"] for row in rows]
    band_x = []
    band_y = []
    for row in rows:
        segment_x, segment_y = waterfall_band_segment(row)
        band_x.extend(segment_x)
        band_y.extend(segment_y)
    waterfall_fig.data[1]["x"] = band_x
    waterfall_fig.data[1]["y"] = band_y
    update_waterfall_control_shapes(web_interface, waterfall_fig)


def _timestamp_ms(value):
    if isinstance(value, (int, float)):
        return int(value)
    value = value.replace("Z", "+00:00")
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return int(timestamp.timestamp() * 1000)


def replay_interval_from_selection(web_interface, selected_data):
    if not selected_data or not web_interface.waterfall_history:
        return None

    selection_range = selected_data.get("range", {}).get("y")
    if selection_range and len(selection_range) == 2:
        interval_ms = tuple(sorted(_timestamp_ms(value) for value in selection_range))
        if interval_ms[0] != interval_ms[1]:
            return interval_ms

    point_timestamps = [
        _timestamp_ms(point["y"])
        for point in selected_data.get("points", [])
        if point.get("y") is not None
    ]
    if not point_timestamps:
        return None
    if len(point_timestamps) == 1:
        return _selected_row_interval(web_interface, point_timestamps[0])
    return min(point_timestamps), max(point_timestamps)


def _selected_row_interval(web_interface, timestamp_ms):
    rows = list(web_interface.waterfall_history)
    selected_index = min(range(len(rows)), key=lambda index: abs(rows[index]["timestamp_ms"] - timestamp_ms))
    selected_timestamp_ms = rows[selected_index]["timestamp_ms"]
    if len(rows) == 1:
        margin_ms = max(web_interface.daq_cpi // 2, 1)
        return selected_timestamp_ms - margin_ms, selected_timestamp_ms + margin_ms

    if selected_index == 0:
        margin_ms = max((rows[1]["timestamp_ms"] - selected_timestamp_ms) // 2, 1)
        return selected_timestamp_ms - margin_ms, selected_timestamp_ms + margin_ms
    if selected_index == len(rows) - 1:
        margin_ms = max((selected_timestamp_ms - rows[-2]["timestamp_ms"]) // 2, 1)
        return selected_timestamp_ms - margin_ms, selected_timestamp_ms + margin_ms

    return (
        (rows[selected_index - 1]["timestamp_ms"] + selected_timestamp_ms) // 2,
        (selected_timestamp_ms + rows[selected_index + 1]["timestamp_ms"]) // 2,
    )


def select_recorded_doa_near_time(web_interface, timestamp):
    if timestamp is None or not web_interface.waterfall_history:
        return None

    timestamp_ms = _timestamp_ms(timestamp)
    return select_recorded_doa_interval(web_interface, _selected_row_interval(web_interface, timestamp_ms))


def select_recorded_doa_interval(web_interface, interval_ms):
    if interval_ms is None:
        return None

    interval_ms = tuple(_timestamp_ms(timestamp) for timestamp in interval_ms)
    web_interface.waterfall_replay_interval_ms = interval_ms
    lower_timestamp_ms, upper_timestamp_ms = sorted(interval_ms)

    selected_lower, selected_upper = vfo_band_hz(web_interface)
    matches = []
    for row in web_interface.waterfall_history:
        row_lower = row["vfo_center_hz"] - row["vfo_bw_hz"] / 2
        row_upper = row["vfo_center_hz"] + row["vfo_bw_hz"] / 2
        if (
            lower_timestamp_ms <= row["timestamp_ms"] <= upper_timestamp_ms
            and row["vfo_index"] == analysis_vfo_index(web_interface)
            and selected_lower < row_upper
            and selected_upper > row_lower
            and row["doa_result"].size
        ):
            matches.append(row)

    if not matches:
        web_interface.waterfall_replay_active = False
        return {
            "matches": [],
            "has_result": False,
            "status": "No recorded DoA result is available for the monitored VFO in that time interval.",
        }

    replay_start = datetime.fromtimestamp(lower_timestamp_ms / 1000, tz=timezone.utc).strftime("%H:%M:%S.%f")[:-3]
    replay_stop = datetime.fromtimestamp(upper_timestamp_ms / 1000, tz=timezone.utc).strftime("%H:%M:%S.%f")[:-3]
    averaged_result = np.mean(np.stack([row["doa_result"] for row in matches]), axis=0)
    thetas = matches[-1]["doa_thetas"]
    doa = thetas[np.argmax(averaged_result)]
    web_interface.waterfall_replay_active = True
    return {
        "matches": matches,
        "has_result": True,
        "doa_result": averaged_result,
        "doa_thetas": thetas,
        "doa": doa,
        "status": f"Replay: {replay_start}-{replay_stop} UTC ({len(matches)} recorded row(s)).",
    }
