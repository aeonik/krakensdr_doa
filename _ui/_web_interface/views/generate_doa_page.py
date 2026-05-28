import dash_core_components as dcc
import dash_html_components as html

# isort: off
from maindash import web_interface

# isort: on

from variables import doa_fig
from views.doa_autoscale_button import (
    get_doa_autoscale_button,
    get_doa_floor_step_down_button,
    get_doa_floor_step_up_button,
    get_doa_noise_floor_button,
)


def get_layout():
    return html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.Div("MAX DOA Angle:", id="label_doa_max", className="field-label"),
                            html.Div("deg", id="body_doa_max", className="field-body"),
                        ],
                        className="field doa_value_field",
                    ),
                    get_doa_autoscale_button(web_interface),
                    get_doa_floor_step_down_button(),
                    get_doa_floor_step_up_button(),
                    get_doa_noise_floor_button(),
                ],
                className="doa_toolbar",
            ),
            dcc.Graph(
                style={"height": "inherit"},
                id="doa-graph",
                figure=doa_fig,
            ),
        ],
        style={"width": "100%", "height": "80vh"},
    )


layout = get_layout()
