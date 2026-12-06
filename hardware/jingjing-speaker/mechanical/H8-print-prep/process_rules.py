"""Inspection rules, deliberately separate from nominal CAD coupon variants."""
def candidate_limits():
    return {
        'supplier_size_reference': 'JLC generic +/-0.2mm below100mm, +/-0.3% above100mm; holes separately +/-0.3mm. These are supplier references, NOT functional fit approval.',
        'CAD_variant_clearance_mm': [.15,.20,.25,.30,.40],
        'CAD_variant_definition': 'Nominal radial or per-side CAD allowance; actual baseline variants are separately identified in each coupon manifest. This is NOT measured or required operating clearance.',
        'selected_CAD_variant_clearance_mm': None,
        'measured_trial_clearance_mm': None,
        'required_min_operating_gap_mm': None,
        'allowed_max_operating_gap_mm': None,
        'functional_limit_rule': 'Measure same-process male/female specimens and actual purchased metal parts. For a circular pair report measured radial gap=(female_min_diameter-male_max_diameter)/2, separately from selected CAD variant. Approve operating min/max only after insertion/retention/bearing/seal/adhesive tests, aging and coating. A passing nominal variant does not numerically define production minimum clearance.',
        'multi_pin_budget': 'For paired pins/holes also measure both centre patterns and axis direction/straightness over full engagement. After best permissible rigid alignment, the residual centre/axis offset at EACH pin and depth consumes its measured radial gap. Pitch mismatch, angular error, profile and coating allowances must be budgeted without double counting; simultaneous paired insertion is required. Diameter subtraction alone is insufficient.',
        'additional_required_test_limits': ['insertion and removal force', 'retention or anti-rotation under intended load', 'remaining wall and bearing area', 'seal or adhesive gap where applicable', 'paint/cure/time dimensional change'],
        'current_nominal_interface_is_not_a_production_pass': True,
        'profile_trial_review_trigger_mm': .2,
        'profile_limit_basis': 'Generic JLC small-feature dimensional reference used only to trigger supplier discussion at local surface targets; it is not a specified form tolerance or production acceptance band.',
        'final_profile_limit_supplier_confirmation': None,
        'test_material_SKU_and_process': None,
        'final_production_numeric_limits': None,
    }
