import plotly.graph_objects as go
from variables import fig_layout
from vfo_interactions import WATERFALL_HISTORY_ROWS, update_waterfall_control_shapes


def init_waterfall(web_interface):
    waterfall_fig = go.Figure(layout=fig_layout)
    waterfall_init_x = list(
        range(0, web_interface.module_signal_processor.spectrum_plot_size - 1)
    )  # [1] * web_interface.module_signal_processor.spectrum_window_size
    waterfall_fig.add_trace(
        go.Heatmapgl(
            x=waterfall_init_x,
            y=[],
            z=[],
            zsmooth=False,
            showscale=False,
            # hoverinfo='skip',
            colorscale=[
                [0.0, "#000020"],  # CREDIT: Youssef SDR# color scale
                [0.0714, "#000030"],
                [0.1428, "#000050"],
                [0.2142, "#000091"],
                [0.2856, "#1E90FF"],
                [0.357, "#FFFFFF"],
                [0.4284, "#FFFF00"],
                [0.4998, "#FE6D16"],
                [0.5712, "#FE6D16"],
                [0.6426, "#FF0000"],
                [0.714, "#FF0000"],
                [0.7854, "#C60000"],
                [0.8568, "#9F0000"],
                [0.9282, "#750000"],
                [1.0, "#4A0000"],
            ],
        )
    )
    waterfall_fig.add_trace(
        go.Scattergl(
            x=[],
            y=[],
            mode="lines",
            line={"color": "rgba(30, 220, 100, 0.8)", "width": 5},
            hoverinfo="skip",
            showlegend=False,
            name="Monitored VFO",
        )
    )

    waterfall_fig.update_xaxes(tickfont_size=1)
    waterfall_fig.update_yaxes(
        type="date",
        tickformat="%H:%M:%S.%L",
        nticks=6,
        tickfont_size=12,
        automargin=True,
        showgrid=False,
    )
    waterfall_fig.update_layout(
        margin=go.layout.Margin(t=5),
        hoverdistance=10000,
        dragmode="select",
        selectdirection="v",
        clickmode="event+select",
    )  # Set hoverdistance to 1000 seems to be a hack that fixed clickData events not always firing
    update_waterfall_control_shapes(web_interface, waterfall_fig)
    waterfall_fig.layout.meta = {"max_history_rows": WATERFALL_HISTORY_ROWS}

    return waterfall_fig
