"""Reproducible engineering estimates, not thermal/acoustic test results.

Run from any directory. Reads the electrical baseline and local source evidence;
never modifies the native PCB or CAD files.
"""
from pathlib import Path
import hashlib
import json
import math

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scenario(name, i33, p_out, buck_eta, pa_eta, pa_enabled):
    buck_out = 3.3 * i33
    buck_in = buck_out / buck_eta
    # Active effective efficiency includes quiescent loss. The 40mW floor is
    # 8mA maximum no-load IQ at 5V; shutdown is bounded with 1uA at 5V.
    pa_in = max(.040, p_out / pa_eta) if pa_enabled else .000005
    aon_and_other = .125  # conservative 25mA allocation, NOT measured IQ
    downstream = buck_in + pa_in + aon_and_other
    # Approximate eFuse I^2R loss solved self-consistently at 5V.
    efuse_r = .045  # design estimate; actual temperature and tolerance pending
    current = (5 - math.sqrt(25 - 4 * efuse_r * downstream)) / (2 * efuse_r)
    efuse_heat = current * current * efuse_r
    input_power = downstream + efuse_heat
    return {
        "name": name,
        "assumptions": {"3V3_current_A": i33, "buck_efficiency": buck_eta,
                        "PA_effective_efficiency": pa_eta if pa_enabled else None,
                        "PA_enabled": pa_enabled, "AON_other_allocation_W": aon_and_other,
                        "input_voltage_V": 5, "efuse_R_estimate_ohm": efuse_r},
        "speaker_electrical_power_W": p_out,
        "buck_output_W": buck_out,
        "buck_conversion_loss_W": buck_in - buck_out,
        "PA_input_W": pa_in,
        "PA_chip_loss_W": pa_in - p_out,
        "efuse_loss_W": efuse_heat,
        "USB_average_power_estimate_W": input_power,
        "USB_average_current_estimate_A": current,
        "electronics_heat_estimate_W": input_power - p_out,
        "speaker_coil_plus_acoustic_energy_W": p_out,
        "conservative_total_heat_for_enclosure_design_W": input_power,
        "required_total_effective_thermal_resistance_for_15K_rise_K_per_W": 15 / input_power,
        "not_a_measured_state_or_guaranteed_bound": True,
    }


def main():
    cad_path = HERE.parent / 'cad-report.json'
    cad_bytes = cad_path.read_bytes()
    cad = json.loads(cad_bytes)
    cg = cad['acoustic_geometry']
    gain = 150 / (10 + 150)
    voltage = 1.8 * gain
    pnom = voltage**2 / 4
    pminus3 = pnom * 10**(-3 / 10)
    corner_voltage = 1.8 * 1.05 * 150 / (10 + 150 * .99)
    scenarios = [
        scenario("listening_assumption_PA_shutdown", .15, 0, .90, None, False),
        scenario("speech_continuous_reference_if_minus3dB_is_implemented", .30, pminus3, .90, .75, True),
        scenario("nominal_full_scale_continuous_reference", .30, pnom, .90, .75, True),
        scenario("continuous_stress_sensitivity_not_firmware_guarantee", .70, corner_voltage**2 / 3.2, .85, .65, True),
    ]
    sources = []
    for fn in ['source-manifest.json', 'h1-source-manifest.json']:
        manifest = json.loads((PROJECT / 'sources' / fn).read_text(encoding='utf-8-sig'))
        for item in manifest['sources']:
            if item.get('id') in ['esp32-s3-wroom-1-datasheet', 'tlv62569-datasheet',
                                  'pam8302a-datasheet', 'speaker-40mm-c50387224', 'jst-ph']:
                file = PROJECT / 'sources' / item['path']
                sources.append({"id": item['id'], "url": item['url'],
                                "path": str(file.relative_to(PROJECT)).replace('\\', '/'),
                                "sha256": sha(file), "original_manifest_sha_matches": sha(file) == item['sha256']})
    sources.extend([
        {"id": "PUI_sealed_speaker_enclosure_guidance", "url": "https://puiaudio.com/resource/speaker-enclosure-design-guide/",
         "access_date": "2026-12-05", "scope": "Sealed rear volume and volume tradeoffs only; not a 32mL design validation"},
        {"id": "Coilcraft_XAL40xx", "url": "https://www.coilcraft.com/getmedia/6adcb47d-8b55-416c-976e-1e22e0d2848c/xal4000.pdf",
         "access_date": "2026-12-05", "scope": "XAL4020 mechanical max 4.3x4.3x2.1mm; application temperature rise requires verification"},
    ])
    data = {
        "revision": "H3I-engineering-1", "status": "DESIGN_ESTIMATES_AND_GEOMETRIC_TARGETS_NOT_TESTED",
        "frozen_CAD_evidence": {"path": "mechanical/H3I-enclosure/cad-report.json",
                                "sha256": hashlib.sha256(cad_bytes).hexdigest(),
                                "CAD_part_count": len(cad['parts']),
                                "scope": "Listed ideal-solid geometry only; not complete160-featurePCB, decorative skin, cable path or tested assembly"},
        "electrical_baseline": {"supply": "USB-C CC 3A advertisement required, 5V, no PD negotiation",
                                "nominal_amp_gain": gain, "DAC_diff_full_scale_assumption_Vrms": 1.8,
                                "nominal_speaker_output_W_at_4ohm": pnom,
                                "minus3dB_output_W_at_4ohm_if_implemented": pminus3,
                                "firmware_minus3dB_implemented": False,
                                "DAC_plus5pct_Rminus1pct_3p2ohm_output_W_estimate": corner_voltage**2 / 3.2,
                                "warning": "3W is the driver label, not current default amplifier output. Internal PA resistance tolerance, DAC gain, clipping and actual THD remain unmeasured."},
        "power_and_heat_scenarios": scenarios,
        "instantaneous_current_is_not_continuous_heat": {
            "previous_peak_budget_note": "3V3 0.70A; PA80% and buck85% were design assumptions for current peak planning, not guaranteed efficiency",
            "USB_peak_at_SYS4p7_estimate_A": 2 * 1 / (4.7 * .8) + 2.31 / (4.7 * .85) + .025,
            "USB_peak_at_SYS3p75_estimate_A": 2 * 1 / (3.75 * .8) + 2.31 / (3.75 * .85) + .025,
            "meaning_of_factor2": "sinusoidal load instantaneous power peak, not 2x continuous PA chip dissipation",
            "all_values_are_design_estimates": True},
        "thermal_contract": {
            "self_selected_not_certification": True,
            "prototype_ambient_test_C": [25, 35],
            "provisional_local_air_goal_C": 50,
            "why_50": "Driver datasheet p2 operating maximum 50C; ESP32 N16R8 default ambient maximum65C also needs headroom. This does not establish safe winding or silicon junction temperature.",
            "ESP32_evidence": "datasheet p28: Wi-Fi TX355mA @3.3V25C 802.11b100%duty; RX95-97mA CPUidle. These are not whole voice firmware measurements.",
            "PAM_evidence": "p3 SO8 thetaJA115K/W, peak efficiency85typ88max and IQ4typ8max mA; actualPCB affects temperature. ThetaJA must not be treated as enclosure thermal resistance.",
            "vent_free_area_initial_target_each_inlet_outlet_mm2": [150, 200],
            "frozen_CAD_inlet_area_mm2": cg['inlet_area_mm2'],
            "frozen_CAD_outlet_area_mm2": cg['outlet_area_mm2'],
            "vent_target_status": "Engineering starting geometry allocation, not an airflow or temperature proof",
            "separation": "Low inlet and high outlet must connect through electronics corridor; never open sealed speaker chamber or mic tubes as ventilation.",
            "required_tests": ["RF transmit plus streaming audio sustained at35C ambient", "Buck/inductor/PA/eFuse/module hot spot temperatures", "Speaker frame and chamber air temperatures", "Input power logging and brownout/thermal throttling", "Noise/AEC tests while thermal/RF loads active"],
            "no_CFD_or_temperature_pass": True},
        "acoustics": {
            "driver": {"code": "C50387224", "max_envelope_mm": [40.2, 40.2, 6.5],
                       "nominal_impedance_ohm": 4, "impedance_tolerance_percent": 20,
                       "Fs_Hz": 400, "Fs_tolerance_percent": 20, "operating_range_C": [-25, 50],
                       "missing": ["Vas", "Qts", "Sd", "Xmax", "validated clamp land and gasket compression"]},
            "orientation": "Speaker front wave +worldY through rear cover; sealed rear wave volume lies toward-worldY. Rear-facing output is not a vented rear chamber.",
            "root_I1_geometric_rear_volume_lower_bound_ml": cg['net_lower_bound_ml'],
            "volume_status": "CAD subtracts entire driver envelope and1mL wire allowance; actual seal/gasket/clamp/displacement may change. No acoustic optimum claimed.",
            "front_plenum_root_pose_y_mm": [34, 44],
            "grille_starting_target_net_free_mm2": 600,
            "target_rationale": "Engineering trial target about half of a38mm nominal outlet area1134mm2, not a manufacturer mandated value or proven response criterion.",
            "I1_latest_observed_holes": cg['grille_holes'], "I1_observed_hole_diameter_mm": 2.4,
            "I1_observed_geometric_open_area_mm2": cg['grille_open_area_mm2'],
            "I1_observed_fraction_of_38mm_outlet": cg['relative_to_38mm_outlet_percent'] / 100,
            "I1_status": "Geometry candidate below600mm2 starting allocation; not automatically a functional failure. Needs test of insertion loss, resonance, flow noise, rear-wall placement sensitivity.",
            "central_spine": "SpineworldX±8,Y50..53 may shadow rear grille; side exits/plenum must be checked for minimum throat and clearance. Do not subtract a single projected strip as a complete acoustic model.",
            "gaskets": "Separate front plenum, sealed rear cup and electronics. Seal speaker rim and cable feedthrough; do not seal across moving diaphragm/suspension.",
            "tests": ["Leak/rattle check at operating output", "Sweep through voiceband with and without grille", "Compare proposed rear volume and driver frequency response", "AEC during near/far speech and speaker playback", "Rear-wall distance sensitivity"]},
        "mic_and_ribbon_open_items": {
            "mic_ports_world_mm": [[-22, 7.375, 117], [22, 7.375, 117]],
            "mic_path_status": "No proven short matched path through current enlarged waist. Side micdaughterboards or new cutout remains a design change, not implemented.",
            "ribbon_crosssection_reserve_mm": [27, 1.2],
            "ribbon_length_status": "Old200mm candidate belongs to prior pose; new horizontal stack needs fresh path, twist, insertion and bend validation. Minimum bend radius not verified.",
            "I2C": "Start100kHz. Existing2.2k pullups at120pF estimated tr226ns; 400k requires measured bus rise/capacitance.",
            "I2S": "Keep shared4.096MHzMCLK, ADC16kTDM4x16 and DAC16kstd2x16; source51ohm resistors remain. Ribbon routing and waveform integrity untested."},
        "source_evidence": sources,
    }
    assert hashlib.sha256(cad_path.read_bytes()).hexdigest() == data['frozen_CAD_evidence']['sha256'], 'CAD changed during derivation'
    (HERE / 'thermal-acoustic-input.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({"output": str(HERE / 'thermal-acoustic-input.json'), "scenarios": scenarios}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
