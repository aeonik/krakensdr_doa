# isort: off
from maindash import app, waterfall_fig, web_interface

# isort: on

from dash_devices.dependencies import Input, Output
from kraken_web_config import generate_config_page_layout
from kraken_web_doa import plot_doa
from variables import doa_fig
from vfo_interactions import update_waterfall_control_shapes
from views import combined_page, generate_doa_page, spectrum_page


@app.callback(
    [
        Output("page-content", "children"),
        Output("header_config", "className"),
        Output("header_spectrum", "className"),
        Output("header_doa", "className"),
        Output("header_combined", "className"),
    ],
    [Input("url", "pathname")],
)
def display_page(pathname):
    # CHECK CONTEXT, was this called by url or timer?
    # if self.needs_refresh:
    #    self.needs_refresh = False
    web_interface.pathname = pathname

    def clear_replay_state():
        web_interface.waterfall_replay_active = False
        web_interface.waterfall_replay_interval_ms = None
        update_waterfall_control_shapes(web_interface, waterfall_fig)

    if pathname == "/" or pathname == "/init":
        web_interface.module_signal_processor.en_spectrum = False
        return [
            generate_config_page_layout(web_interface),
            "header_active",
            "header_inactive",
            "header_inactive",
            "header_inactive",
        ]
    elif pathname == "/config":
        web_interface.module_signal_processor.en_spectrum = False
        return [
            generate_config_page_layout(web_interface),
            "header_active",
            "header_inactive",
            "header_inactive",
            "header_inactive",
        ]
    elif pathname == "/spectrum":
        clear_replay_state()
        web_interface.module_signal_processor.en_spectrum = True
        web_interface.reset_spectrum_graph_flag = True
        return [spectrum_page.layout, "header_inactive", "header_active", "header_inactive", "header_inactive"]
    elif pathname == "/doa":
        clear_replay_state()
        web_interface.module_signal_processor.en_spectrum = False
        web_interface.reset_doa_graph_flag = True
        plot_doa(app, web_interface, doa_fig)
        return [generate_doa_page.layout, "header_inactive", "header_inactive", "header_active", "header_inactive"]
    elif pathname == "/combined":
        clear_replay_state()
        web_interface.module_signal_processor.en_spectrum = True
        web_interface.reset_spectrum_graph_flag = True
        web_interface.reset_doa_graph_flag = True
        plot_doa(app, web_interface, doa_fig)
        return [combined_page.layout, "header_inactive", "header_inactive", "header_inactive", "header_active"]
    return Output("dummy_output", "children", "")
