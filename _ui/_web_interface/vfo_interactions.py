from variables import HZ_TO_MHZ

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


def update_spectrum_control_shape(web_interface, spectrum_fig):
    spectrum_fig.update_layout(shapes=[spectrum_vfo_shape(web_interface)])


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
