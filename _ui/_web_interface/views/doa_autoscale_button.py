import dash_html_components as html

DOA_FLOOR_STEP_DB = 1.0


def doa_autoscale_button_text(web_interface):
    return "Auto Scale: On" if web_interface.doa_plot_autoscale else "Auto Scale: Off"


def doa_autoscale_button_class(web_interface):
    state_class = "doa_autoscale_on" if web_interface.doa_plot_autoscale else "doa_autoscale_off"
    return f"btn doa_autoscale_btn {state_class}"


def get_doa_autoscale_button(web_interface):
    return html.Button(
        doa_autoscale_button_text(web_interface),
        id="btn-doa-autoscale",
        className=doa_autoscale_button_class(web_interface),
        n_clicks=0,
    )


def get_doa_noise_floor_button():
    return html.Button(
        "Find Noise Floor",
        id="btn-doa-noise-floor",
        className="btn doa_noise_floor_btn",
        n_clicks=0,
    )


def get_doa_floor_step_down_button():
    return html.Button(
        f"Floor -{int(DOA_FLOOR_STEP_DB)} dB",
        id="btn-doa-floor-step-down",
        className="btn doa_floor_step_btn",
        n_clicks=0,
    )


def get_doa_floor_step_up_button():
    return html.Button(
        f"Floor +{int(DOA_FLOOR_STEP_DB)} dB",
        id="btn-doa-floor-step-up",
        className="btn doa_floor_step_btn",
        n_clicks=0,
    )
