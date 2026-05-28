import numpy as np
import plotly.graph_objects as go
from variables import (
    DEFAULT_DOA_PLOT_MAX_DB,
    DEFAULT_DOA_PLOT_MIN_DB,
    doa_fig,
    figure_font_size,
)

DOA_ANGLE_MIN = 0
DOA_ANGLE_MAX = 359


def _doa_log_range(web_interface):
    try:
        doa_log_min = float(web_interface.doa_plot_min_db)
        doa_log_max = float(web_interface.doa_plot_max_db)
    except (AttributeError, TypeError, ValueError):
        return [DEFAULT_DOA_PLOT_MIN_DB, DEFAULT_DOA_PLOT_MAX_DB]

    if doa_log_min >= doa_log_max:
        return [DEFAULT_DOA_PLOT_MIN_DB, DEFAULT_DOA_PLOT_MAX_DB]

    return [doa_log_min, doa_log_max]


def _empty_display_data(web_interface):
    doa_log_min = _doa_log_range(web_interface)[0]
    return np.arange(DOA_ANGLE_MAX + 1), np.full(DOA_ANGLE_MAX + 1, doa_log_min, dtype=float)


def _doa_autoscale_enabled(web_interface):
    return bool(getattr(web_interface, "doa_plot_autoscale", False))


def _has_doa_result(web_interface):
    return (
        web_interface.doa_thetas is not None
        and web_interface.doa_results
        and web_interface.doa_results[0].size > 0
        and web_interface.doas
    )


def estimate_doa_noise_floor_db(web_interface):
    if not _has_doa_result(web_interface):
        return None

    result = np.asarray(web_interface.doa_results[0], dtype=float)
    finite_result = result[np.isfinite(result)]
    if finite_result.size == 0:
        return None

    noise_floor = np.percentile(finite_result, 10)
    noise_floor = float(np.floor(noise_floor))

    try:
        doa_log_max = float(web_interface.doa_plot_max_db)
    except (AttributeError, TypeError, ValueError):
        doa_log_max = DEFAULT_DOA_PLOT_MAX_DB

    if noise_floor >= doa_log_max:
        noise_floor = doa_log_max - 1.0

    return noise_floor


def _display_data(web_interface, thetas, result, doa, suffix=""):
    doa_max_str = str(doa) + "°" + suffix

    if web_interface._doa_fig_type == "Polar":
        thetas = np.append(thetas, thetas[0])
        result = np.append(result, result[0])
    elif web_interface._doa_fig_type == "Compass":
        thetas = np.append(thetas, thetas[0])
        result = np.append(result, result[0])
        doa_max_str = str((360 - doa + web_interface.compass_offset) % 360) + "°" + suffix
        thetas = (360 - thetas + web_interface.compass_offset) % 360

    return thetas, result, doa_max_str


def _configure_doa_figure(web_interface, doa_fig, thetas, result):
    doa_log_range = _doa_log_range(web_interface)
    doa_autoscale = _doa_autoscale_enabled(web_interface)

    doa_fig.data = []
    doa_fig.update_layout(
        uirevision="doa-autoscale" if doa_autoscale else "doa-fixed-scale",
        transition=dict(duration=0),
    )

    if web_interface._doa_fig_type == "Linear":
        doa_fig.add_trace(
            go.Scattergl(
                x=thetas,
                y=result,
            )
        )

        doa_fig.update_xaxes(
            title_text="Incident angle [deg]",
            color="rgba(255,255,255,1)",
            title_font_size=20,
            tickfont_size=figure_font_size,
            mirror=True,
            ticks="outside",
            showline=True,
            range=[DOA_ANGLE_MIN, DOA_ANGLE_MAX],
            fixedrange=True,
        )
        doa_fig.update_yaxes(
            title_text="Amplitude [dB]",
            color="rgba(255,255,255,1)",
            title_font_size=20,
            tickfont_size=figure_font_size,
            mirror=True,
            ticks="outside",
            showline=True,
            range=None if doa_autoscale else doa_log_range,
            autorange=True if doa_autoscale else False,
            fixedrange=False if doa_autoscale else True,
        )
    elif web_interface._doa_fig_type == "Polar":
        doa_fig.add_trace(
            go.Scatterpolar(
                theta=thetas,
                r=result,
                name="DOA Angle",
                fill="toself",
            )
        )

        doa_fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    tickfont=dict(size=figure_font_size),
                    range=None if doa_autoscale else doa_log_range,
                    autorange=True if doa_autoscale else False,
                ),
                angularaxis=dict(rotation=90, tickfont_size=figure_font_size),
            )
        )
    elif web_interface._doa_fig_type == "Compass":
        doa_fig.add_trace(
            go.Scatterpolar(
                theta=thetas,
                r=result,
                name="DOA Angle",
                fill="toself",
            )
        )

        doa_fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    tickfont=dict(size=figure_font_size),
                    range=None if doa_autoscale else doa_log_range,
                    autorange=True if doa_autoscale else False,
                ),
                angularaxis=dict(
                    rotation=90 + web_interface.compass_offset,
                    direction="clockwise",
                    tickfont_size=figure_font_size,
                    tickmode="array",
                    tickvals=[0, 45, 90, 135, 180, 225, 270, 315],
                    ticktext=["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
                ),
            )
        )


def push_doa_display(app, web_interface, doa_fig, thetas, result, doa, suffix=""):
    thetas, result, doa_max_str = _display_data(web_interface, thetas, result, doa, suffix)

    if not doa_fig.data:
        _configure_doa_figure(web_interface, doa_fig, thetas, result)
        graph_update = {"figure": doa_fig}
    elif web_interface._doa_fig_type == "Linear":
        graph_update = {"extendData": [dict(x=[thetas], y=[result]), [0], len(thetas)]}
    else:
        graph_update = {"extendData": [dict(theta=[thetas], r=[result]), [0], len(thetas)]}

    app.push_mods(
        {
            "doa-graph": graph_update,
            "body_doa_max": {"children": doa_max_str},
        }
    )


def plot_replay_doa(app, web_interface, thetas, result, doa):
    push_doa_display(app, web_interface, doa_fig, thetas, result, doa, " (replay)")


def plot_doa(app, web_interface, doa_fig, push_reset=False):
    if web_interface.reset_doa_graph_flag:
        doa_max_str = "deg"
        if _has_doa_result(web_interface):
            thetas, result, doa_max_str = _display_data(
                web_interface,
                web_interface.doa_thetas,
                web_interface.doa_results[0],
                web_interface.doas[0],
            )
        else:
            thetas, result = _empty_display_data(web_interface)

        _configure_doa_figure(web_interface, doa_fig, thetas, result)

        web_interface.reset_doa_graph_flag = False
        if push_reset:
            app.push_mods(
                {
                    "doa-graph": {"figure": doa_fig},
                    "body_doa_max": {"children": doa_max_str},
                }
            )
    else:
        if _has_doa_result(web_interface):
            thetas = web_interface.doa_thetas
            result = web_interface.doa_results[0]
            push_doa_display(app, web_interface, doa_fig, thetas, result, web_interface.doas[0])
