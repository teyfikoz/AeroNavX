import gradio as gr
import aeronavx as an

def route_info(origin: str, dest: str) -> tuple:
    origin = origin.strip().upper()
    dest = dest.strip().upper()

    if not origin or not dest:
        return "—", "—", "—", "—", "—", "—"

    try:
        orig_ap = an.get_by_iata(origin)
    except Exception:
        return f"Airport '{origin}' not found", "—", "—", "—", "—", "—"

    try:
        dest_ap = an.get_by_iata(dest)
    except Exception:
        return f"—", f"Airport '{dest}' not found", "—", "—", "—", "—"

    dist = an.distance_km(
        orig_ap.latitude_deg, orig_ap.longitude_deg,
        dest_ap.latitude_deg, dest_ap.longitude_deg,
    )
    flight_h = an.estimate_flight_time(orig_ap, dest_ap)
    h, m = int(flight_h), int((flight_h % 1) * 60)

    orig_str = f"{orig_ap.name}\n{orig_ap.municipality or ''}, {orig_ap.iso_country}"
    dest_str = f"{dest_ap.name}\n{dest_ap.municipality or ''}, {dest_ap.iso_country}"
    dist_str = f"{dist:,.0f} km  ({dist * 0.621371:,.0f} mi)"
    time_str = f"~{h}h {m:02d}m"

    # Travel profile
    try:
        op = an.airport_travel_profile(origin)
        orig_profile = f"Purpose: {', '.join(op.dominant_purposes)}\nAvg hotel: ${op.avg_price_usd}/night"
    except Exception:
        orig_profile = "Profile unavailable"

    try:
        dp = an.airport_travel_profile(dest)
        dest_profile = f"Purpose: {', '.join(dp.dominant_purposes)}\nAvg hotel: ${dp.avg_price_usd}/night"
    except Exception:
        dest_profile = "Profile unavailable"

    combined_profile = f"FROM {origin}:\n{orig_profile}\n\nTO {dest}:\n{dest_profile}"

    return orig_str, dest_str, dist_str, time_str, combined_profile, ""


examples = [
    ["IST", "JFK"],
    ["LHR", "DXB"],
    ["CDG", "LAX"],
    ["NRT", "SYD"],
    ["AMS", "SIN"],
    ["FRA", "GRU"],
]

with gr.Blocks(title="AeroNavX — Flight Route Calculator", theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """# ✈️ AeroNavX — Flight Route Calculator

Calculate **distance, flight time and travel profile** for any airport pair.
Powered by [AeroNavX](https://github.com/teyfikoz/aeronavx) — 84,000+ airports worldwide.
"""
    )

    with gr.Row():
        origin_input = gr.Textbox(label="Origin IATA code", placeholder="e.g. IST", max_lines=1, scale=1)
        dest_input = gr.Textbox(label="Destination IATA code", placeholder="e.g. JFK", max_lines=1, scale=1)
        calc_btn = gr.Button("Calculate", variant="primary", scale=1)

    with gr.Row():
        orig_out = gr.Textbox(label="Origin airport", interactive=False, lines=2)
        dest_out = gr.Textbox(label="Destination airport", interactive=False, lines=2)

    with gr.Row():
        dist_out = gr.Textbox(label="Great-circle distance", interactive=False)
        time_out = gr.Textbox(label="Estimated flight time", interactive=False)

    profile_out = gr.Textbox(label="Destination travel profiles", lines=6, interactive=False)
    err_out = gr.Textbox(label="", visible=False)

    gr.Examples(examples=examples, inputs=[origin_input, dest_input])

    calc_btn.click(
        route_info,
        inputs=[origin_input, dest_input],
        outputs=[orig_out, dest_out, dist_out, time_out, profile_out, err_out],
    )

    gr.Markdown(
        """---
📦 `pip install aeronavx` · [GitHub](https://github.com/teyfikoz/aeronavx) · [Sponsor](https://github.com/sponsors/teyfikoz)
"""
    )

demo.launch()
