from pathlib import Path
import json
import math

pout = 8.0
pin = 0.32
vgg = 3.3 * 2870 / (1000 + 2870)
idd_60 = pout / (7.2 * 0.60)
idd_65 = pout / (7.2 * 0.65)
pdc_60 = 7.2 * idd_60
pdiss_60 = pdc_60 - pout
rth_jc = 6.5
switch_pin_w = 10 ** ((39.0 - 30) / 10)
area_mil2 = (4.0 / (0.048 * 10 ** 0.44)) ** (1 / 0.725)
width_mm_10k = area_mil2 / 1.378 * 0.0254
result = {
    "pout_8W_dBm": 10 * math.log10(pout * 1000),
    "reference_pin_0p32W_dBm": 10 * math.log10(pin * 1000),
    "reference_pout_8p6W_dBm": 10 * math.log10(8.6 * 1000),
    "reference_gain_at_8p6W_dB": 10 * math.log10(8.6 / pin),
    "stage1_reference_2p3W_dBm": 10 * math.log10(2.3 * 1000),
    "stage1_to_stage2_excess_dB_if_2p3W": 10 * math.log10(2.3 / pin),
    "idd_at_60pct_A": idd_60,
    "idd_at_65pct_A": idd_65,
    "design_current_with_2x_margin_A": 2 * idd_60,
    "selected_minimum_current_A": 4.0,
    "pdc_at_60pct_W": pdc_60,
    "pdiss_at_60pct_W": pdiss_60,
    "junction_to_case_rise_at_pdiss_C": pdiss_60 * rth_jc,
    "vgs_estimated_from_IDQ_curve_V": "approximately 2.43-2.45 at IDQ=200mA, VDS=7.4V, Ta=25C; graphical estimate only",
    "divider_topology": "PA_EN=P3V3=3.3V -> 1.00k -> VGG2 -> 2.87k -> GND; VGG2 -> 51ohm -> gate",
    "divider_no_load_V": vgg,
    "divider_current_mA": 3.3 / (1000 + 2870) * 1000,
    "divider_power_mW": 3.3 ** 2 / (1000 + 2870) * 1000,
    "divider_thevenin_ohm": 1000 * 2870 / (1000 + 2870),
    "max_gate_leakage_error_mV": 1000 * 2870 / (1000 + 2870) * 1e-6 * 1000,
    "divider_min_V_with_1pct_resistors": 3.3 * (2870 * 0.99) / (1000 * 1.01 + 2870 * 0.99),
    "divider_max_V_with_1pct_resistors": 3.3 * (2870 * 1.01) / (1000 * 0.99 + 2870 * 1.01),
    "switch_absolute_max_margin_dB_at_39dBm": 40.0 - 39.0,
    "switch_absolute_max_margin_percent_at_39dBm": (10 / switch_pin_w - 1) * 100,
    "trace_estimate": "IPC-2221 external-layer empirical estimate, 1oz copper, 4A, 10K rise",
    "trace_width_mm_4A_10K": width_mm_10k,
    "trace_layout_recommendation": ">=2.5mm or equivalent copper pour, short and wide, via array for layer transitions; verify by thermal test",
}
path = Path(__file__).resolve().parent / "case3_design_calculations.json"
path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
