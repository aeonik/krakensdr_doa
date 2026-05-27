import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from variables import figure_font_size, trace_colors, x, y
from vfo_interactions import (
    WATERFALL_HISTORY_ROWS,
    populate_waterfall_history_figure,
    update_spectrum_control_shape,
    waterfall_band_trace_data,
)

SPECTRUM_LIVE_UPDATE_INTERVAL_MS = 1000
WATERFALL_LIVE_UPDATE_INTERVAL_MS = 1000
WATERFALL_BAND_UPDATE_INTERVAL_MS = 1000


def init_spectrum_fig(web_interface, fig_layout, trace_colors):
    spectrum_fig = go.Figure(layout=fig_layout)

    scatter_plot = go.Scattergl(
        x=x,
        y=y,
        name="Channel {:d}".format(1),
        line=dict(color=trace_colors[1], width=1),
    )

    for m in range(0, web_interface.module_receiver.M):  # +1 for the auto decimation window selection
        scatter = scatter_plot
        scatter["name"] = "Channel {:d}".format(m)
        scatter["line"] = dict(color=trace_colors[m], width=1)
        spectrum_fig.add_trace(scatter)

    # trace_colors[web_interface.module_receiver.M + 2], width = 0)
    VFO_color = dict(color="green", width=0)
    # trace_colors[web_interface.module_receiver.M + 1], width = 0)
    VFO_squelch_color = dict(color="yellow", width=0)
    VFO_scatter = go.Scattergl(
        x=x,
        y=y,
        name="VFO" + str(0),
        line=VFO_color,
        # dict(color = trace_colors[m], width = 0),
        opacity=0.6,
        fill="toself",
        visible=False,
    )
    for i in range(web_interface.module_signal_processor.max_vfos):
        scatter = VFO_scatter
        scatter["name"] = "VFO" + str(i)
        scatter["line"] = VFO_color
        spectrum_fig.add_trace(scatter)

        scatter["name"] = "VFO" + str(i) + " Squelch"
        scatter["line"] = VFO_squelch_color
        spectrum_fig.add_trace(scatter)

        spectrum_fig.add_annotation(
            x=415640000,
            y=-5,
            text="VFO-" + str(i),
            font=dict(size=12, family="Courier New"),
            showarrow=False,
            yshift=10,
            visible=False,
        )

    # Now add the angle display text
    # web_interface.module_signal_processor.active_vfos):
    for _ in range(web_interface.module_signal_processor.max_vfos):
        spectrum_fig.add_annotation(
            x=415640000,
            y=-5,
            text="Angle",
            font=dict(size=12, family="Courier New"),
            showarrow=False,
            yshift=-5,
            visible=False,
        )

    spectrum_fig.update_xaxes(
        color="rgba(255,255,255,1)",
        title_font_size=20,
        tickfont_size=15,  # figure_font_size,
        # range=[np.min(x), np.max(x)],
        # rangemode='normal',
        mirror=True,
        ticks="outside",
        showline=True,
        # fixedrange=True
    )
    spectrum_fig.update_yaxes(
        title_text="Amplitude [dB]",
        color="rgba(255,255,255,1)",
        title_font_size=20,
        tickfont_size=figure_font_size,
        range=[-90, 0],
        mirror=True,
        ticks="outside",
        showline=True,
        # fixedrange=True
    )

    spectrum_fig.update_layout(margin=go.layout.Margin(b=5, t=0), hoverdistance=10000)
    spectrum_fig.update(layout_showlegend=False)
    update_spectrum_control_shape(web_interface, spectrum_fig)

    return spectrum_fig


def _visible_trace_indices(spectrum_fig, spectrum_rows):
    visible_indices = []
    for trace_index in range(min(len(spectrum_fig.data), spectrum_rows)):
        visible = spectrum_fig.data[trace_index].visible
        if visible is None or visible is True:
            visible_indices.append(trace_index)
    return visible_indices


def _spectrum_x_signature(x):
    if not np.size(x):
        return None
    return (int(np.size(x)), float(x[0]), float(x[-1]))


def _spectrum_live_update_payload(web_interface, spectrum_fig, x):
    spectrum_rows = np.size(web_interface.spectrum, 0) - 1
    trace_indices = _visible_trace_indices(spectrum_fig, spectrum_rows)
    payload = {
        "sequence": int(web_interface.daq_frame_index),
        "trace_indices": trace_indices,
        "y": [web_interface.spectrum[trace_index + 1, :].tolist() for trace_index in trace_indices],
        "annotation_updates": [],
        "line_updates": [],
    }

    x_signature = _spectrum_x_signature(x)
    if x_signature != getattr(web_interface, "_spectrum_live_x_signature", None):
        payload["x"] = [x.tolist() for _ in trace_indices]
        web_interface._spectrum_live_x_signature = x_signature

    for i in range(web_interface.module_signal_processor.active_vfos):
        max_index = web_interface.spectrum[web_interface.module_receiver.M + (i * 2 + 1), :].argmax()
        reverse_spectrum = web_interface.spectrum[web_interface.module_receiver.M + (i * 2 + 1), ::-1]
        max_index_reverse = reverse_spectrum.argmax()
        max_index_reverse = len(reverse_spectrum) - max_index_reverse - 1
        max_index_center = (max_index + max_index_reverse) // 2

        max_x = float(x[max_index_center])
        doa = web_interface.max_doas_list[i]
        if web_interface._doa_fig_type == "Compass":
            doa = (360 - doa + web_interface.compass_offset) % 360

        payload["annotation_updates"].append({"index": i, "x": max_x})
        payload["annotation_updates"].append(
            {
                "index": web_interface.module_signal_processor.max_vfos + i,
                "x": max_x,
                "text": str(doa) + "°",
            }
        )

        width = 3 if web_interface.selected_vfo == i else 0
        color = "green" if web_interface.squelch_update[i] else "red"
        payload["line_updates"].append(
            {
                "index": web_interface.module_receiver.M + (i * 2),
                "color": color,
                "width": width,
            }
        )

    return payload


def _add_waterfall_band_update(web_interface, payload):
    if not web_interface.waterfall_history:
        return

    last_update_ms = getattr(web_interface, "_waterfall_band_update_timestamp_ms", 0)
    if web_interface.daq_timestamp_ms - last_update_ms < WATERFALL_BAND_UPDATE_INTERVAL_MS:
        return

    band_x, band_y = waterfall_band_trace_data(list(web_interface.waterfall_history))
    payload["waterfall_band"] = {"x": band_x, "y": band_y}
    web_interface._waterfall_band_update_timestamp_ms = web_interface.daq_timestamp_ms


def _append_pending_waterfall_row(web_interface, z):
    pending = getattr(web_interface, "_pending_waterfall_rows", None)
    if pending is None:
        pending = {"z": [], "y": []}
        web_interface._pending_waterfall_rows = pending

    pending["z"].append(z.tolist())
    pending["y"].append(int(web_interface.daq_timestamp_ms))


def _pending_waterfall_extend_update(web_interface):
    pending = getattr(web_interface, "_pending_waterfall_rows", None)
    if not pending or not pending["z"]:
        return None

    last_update_ms = getattr(web_interface, "_waterfall_live_update_timestamp_ms", 0)
    if web_interface.daq_timestamp_ms - last_update_ms < WATERFALL_LIVE_UPDATE_INTERVAL_MS:
        return None

    web_interface._pending_waterfall_rows = {"z": [], "y": []}
    web_interface._waterfall_live_update_timestamp_ms = web_interface.daq_timestamp_ms
    return [
        dict(z=[pending["z"]], y=[pending["y"]]),
        [0],
        WATERFALL_HISTORY_ROWS,
    ]


def _spectrum_live_update_due(web_interface):
    last_update_ms = getattr(web_interface, "_spectrum_live_update_timestamp_ms", 0)
    if web_interface.daq_timestamp_ms - last_update_ms < SPECTRUM_LIVE_UPDATE_INTERVAL_MS:
        return False
    web_interface._spectrum_live_update_timestamp_ms = web_interface.daq_timestamp_ms
    return True


def plot_spectrum(app, web_interface, spectrum_fig, waterfall_fig):
    # if spectrum_fig == None:
    if web_interface.reset_spectrum_graph_flag:
        # Reset the peak hold each time the spectrum page is loaded
        web_interface.module_signal_processor.resetPeakHold()

        x = web_interface.spectrum[0, :] + web_interface.daq_center_freq * 10**6

        # Plot traces
        for m in range(np.size(web_interface.spectrum, 0) - 1):
            spectrum_fig.data[m]["x"] = x

        # As we use CH1 as the DISPLAY channel (due to lower noise characteristics), ensure we label it as CH1
        # also we can hide the other channels
        if web_interface.module_signal_processor.spectrum_fig_type == "Single":
            spectrum_fig.update_layout(hovermode="closest")
            spectrum_fig.data[0]["name"] = "Channel 1"
            hide_channels_from = 2 if web_interface.module_signal_processor.en_peak_hold else 1
            if hide_channels_from > 1:
                spectrum_fig.data[1]["name"] = "Peak Hold"
                peak_hold_color_rgb = px.colors.label_rgb(px.colors.hex_to_rgb(spectrum_fig.data[0]["line"]["color"]))
                peak_hold_color_rgba = f"rgba{peak_hold_color_rgb[3:-1]}, 0.5)"
                spectrum_fig.data[1]["line"]["color"] = peak_hold_color_rgba
            for m in range(web_interface.module_receiver.M):
                spectrum_fig.data[m]["visible"] = True if m < hide_channels_from else False
        else:
            spectrum_fig.update_layout(hovermode="x")
            for m in range(web_interface.module_receiver.M):
                spectrum_fig.data[m]["name"] = "Channel {:d}".format(m)
                spectrum_fig.data[m]["visible"] = True
                spectrum_fig.data[m]["line"]["color"] = trace_colors[m]

        # Hide non active traces
        for i in range(web_interface.module_signal_processor.max_vfos):
            if i < web_interface.module_signal_processor.active_vfos:
                spectrum_fig.data[web_interface.module_receiver.M + (i * 2)]["visible"] = True
                spectrum_fig.data[web_interface.module_receiver.M + (i * 2 + 1)]["visible"] = True
                spectrum_fig.layout.annotations[i]["visible"] = True
                spectrum_fig.layout.annotations[web_interface.module_signal_processor.max_vfos + i]["visible"] = True
            else:
                spectrum_fig.data[web_interface.module_receiver.M + (i * 2)]["visible"] = False
                spectrum_fig.data[web_interface.module_receiver.M + (i * 2 + 1)]["visible"] = False
                spectrum_fig.layout.annotations[i]["visible"] = False
                spectrum_fig.layout.annotations[web_interface.module_signal_processor.max_vfos + i]["visible"] = False

        waterfall_fig.data[0]["x"] = x
        waterfall_fig.update_xaxes(tickfont_size=1, range=[np.min(x), np.max(x)], showgrid=False)
        update_spectrum_control_shape(web_interface, spectrum_fig)
        populate_waterfall_history_figure(web_interface, waterfall_fig)
        web_interface._spectrum_live_x_signature = _spectrum_x_signature(x)
        web_interface._spectrum_live_update_timestamp_ms = web_interface.daq_timestamp_ms
        web_interface._waterfall_live_update_timestamp_ms = web_interface.daq_timestamp_ms
        web_interface._waterfall_band_update_timestamp_ms = web_interface.daq_timestamp_ms
        web_interface._pending_waterfall_rows = {"z": [], "y": []}

        web_interface.reset_spectrum_graph_flag = False
        app.push_mods(
            {
                "spectrum-graph": {"figure": spectrum_fig},
                "waterfall-graph": {"figure": waterfall_fig},
            }
        )

    else:
        # Update entire graph to update VFO-0 text. There is no way to just update annotations in Dash, but updating the entire spectrum is fast
        # enough to do on click
        x = web_interface.spectrum[0, :] + web_interface.daq_center_freq * 10**6
        for i in range(web_interface.module_signal_processor.active_vfos):
            # Find center of VFO display window
            maxIndex = web_interface.spectrum[web_interface.module_receiver.M + (i * 2 + 1), :].argmax()

            reverseSpectrum = web_interface.spectrum[web_interface.module_receiver.M + (i * 2 + 1), ::-1]
            maxIndexReverse = reverseSpectrum.argmax()
            maxIndexReverse = len(reverseSpectrum) - maxIndexReverse - 1
            maxIndexCenter = (maxIndex + maxIndexReverse) // 2

            # Update VFO Text Bearing
            doa = web_interface.max_doas_list[i]
            if web_interface._doa_fig_type == "Compass":
                doa = (360 - doa + web_interface.compass_offset) % 360
            spectrum_fig.layout.annotations[web_interface.module_signal_processor.max_vfos + i]["text"] = str(doa) + "°"

            maxX = x[maxIndexCenter]
            spectrum_fig.layout.annotations[i]["x"] = maxX
            spectrum_fig.layout.annotations[web_interface.module_signal_processor.max_vfos + i]["x"] = maxX

            # Update selected VFO border
            width = 0
            if web_interface.selected_vfo == i:
                width = 3

            # Update squelch/active colors
            if web_interface.squelch_update[i]:
                spectrum_fig.data[web_interface.module_receiver.M + (i * 2)]["line"] = dict(color="green", width=width)
            else:
                spectrum_fig.data[web_interface.module_receiver.M + (i * 2)]["line"] = dict(color="red", width=width)

        # Make y values too so that the graph does not rapidly flash with
        # random data on every click
        for m in range(1, np.size(web_interface.spectrum, 0)):
            spectrum_fig.data[m - 1]["x"] = x
            spectrum_fig.data[m - 1]["y"] = web_interface.spectrum[m, :]

        z = web_interface.spectrum[1, :]
        update_spectrum_control_shape(web_interface, spectrum_fig)
        _append_pending_waterfall_row(web_interface, z)
        app_updates = {}
        waterfall_extend_update = _pending_waterfall_extend_update(web_interface)
        if waterfall_extend_update is not None:
            app_updates["waterfall-graph"] = {"extendData": waterfall_extend_update}

        if _spectrum_live_update_due(web_interface):
            spectrum_live_update = _spectrum_live_update_payload(web_interface, spectrum_fig, x)
            _add_waterfall_band_update(web_interface, spectrum_live_update)
            app_updates["spectrum-live-update"] = {"data": spectrum_live_update}

        if app_updates:
            app.push_mods(app_updates)
