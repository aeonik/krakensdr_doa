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
                dcc.Store(id="spectrum-live-update", data=None),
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
