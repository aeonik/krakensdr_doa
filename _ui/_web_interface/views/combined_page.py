import dash_core_components as dcc
import dash_html_components as html

# isort: off
from maindash import spectrum_fig, waterfall_fig

# isort: on

from variables import doa_fig

layout = html.Div(
    [
        html.Div(
            [
                html.H1("Spectrum"),
                dcc.Graph(
                    id="spectrum-graph",
                    className="combined_spectrum_graph",
                    figure=spectrum_fig,
                    config={"edits": {"shapePosition": True}},
                ),
                dcc.Graph(
                    id="waterfall-graph",
                    className="combined_waterfall_graph",
                    figure=waterfall_fig,
                    config={"displaylogo": False},
                ),
                html.Div(
                    "Click a waterfall row for one recorded DoA result, or drag vertically "
                    "to average the interval between the yellow lines.",
                    className="combined_replay_hint",
                ),
                dcc.Store(id="waterfall-replay-selection", data=None),
                dcc.Store(id="waterfall-replay-request", data=None),
                dcc.Store(id="waterfall-replay-click", data=None),
                dcc.Store(id="spectrum-live-update", data=None),
                dcc.Interval(id="waterfall-replay-bind-timer", interval=250, max_intervals=240),
                html.Button(id="waterfall-replay-click-trigger", style={"display": "none"}),
                html.Div(id="waterfall-replay-bind-sink", style={"display": "none"}),
                html.Div(id="waterfall-replay-marker-sink", style={"display": "none"}),
                html.Div(id="spectrum-live-update-sink", style={"display": "none"}),
            ],
            className="combined_spectrum_panel",
        ),
        html.Div(
            [
                html.H1("DoA Estimation"),
                html.Div(
                    [
                        html.Div("MAX DOA Angle:", id="label_doa_max", className="field-label"),
                        html.Div("deg", id="body_doa_max", className="field-body"),
                    ],
                    className="field combined_doa_value",
                ),
                html.Div("Live DoA", id="body_doa_replay_status", className="combined_replay_status"),
                html.Button("Follow Live", id="btn-follow-live", className="btn combined_follow_live"),
                dcc.Graph(
                    id="doa-graph",
                    className="combined_doa_graph",
                    figure=doa_fig,
                ),
            ],
            className="combined_doa_panel",
        ),
    ],
    className="combined_page",
)
