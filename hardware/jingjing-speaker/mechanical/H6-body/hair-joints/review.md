# H6 rear-hair mount — frozen geometry, nominal assembly candidate

Two integral Ø3.0 mm core pins enter Ø3.3 mm pockets in the rear-hair receiver. A recessed M2x10 rear screw and an AF4 captive-side-loaded nut clamp the bearing face. The rear functional Ø4.3 mm access hole is intentionally visible; its screw is shown black. No adhesive-only or magnetic rear-hair load path is assumed.

The unique outputs are `output/H6_face_core_with_rear_hair_lock.stl` and `output/H6_rear_hair_keyed_M2.stl`. Both were reloaded from the real STL and are one closed volume. The core includes neck negative v3 `9178c644…b651`. Separate `hair-hardware-report.json` and STEP/STL files carry the two metal parts; the organic bodies must not be double-counted in engineering STEP mass.

The receiver is generated from real inner-hair ray intervals. It overlaps the source hair by 7.660528 mm³ and the core spreader overlaps its source by852.507781 mm³. A 6321-point dense containment check found no sampled backface beyond the first shell interval; minimum sampled burial is0.171463 mm. These are connection and sampled geometry evidence, not a resin strength proof.

Four new parts were checked against an81-object upper assembly set. No static intersection exceeded0.001 mm³. Rear withdrawal was sampled at115 positions to+Y45 mm, with maximum residual intersection0.000404189 mm³. Screw withdrawal, nominal straight AF1.5 access, and nut side load had no excess over the same threshold. This is neither exact zero at every continuous pose nor a full81×81 assembly audit. Construction failure evidence remains intact, including earlier front-module interference and zero-area STL residual facets.

## Required order

Load the nut before rear-hair assembly. Leave both magnetic front cosmetics off, fit rear hair from+Y onto the pins, install the rear M2 screw, then attach the front cosmetics. For maintenance remove **both** front cosmetics first, remove the M2 screw through the rear access hole, and withdraw rear hair along+Y without rotation. Whole neck/core removal follows its separate service procedure.

## Manufacturing and strength boundaries

Core/rear volume is29.790292/26.945496 cm³; at the explicit provisional1.15 g/cm³ resin assumption their masses are34.259/30.987 g. Rear weight is0.3039 N and its gravity moment about jointX is1.3010 Nmm. Actual resin strength, pin roots, receiver attachment, screw preload/creep, handling pull and impact are untested. Print orientation, post-cure, fit coupons, supplier fastener tolerance, tool handle clearance and repeat-assembly tests remain necessary. Do not derive an allowable handling load from overlap volume or the self-weight estimate.

The machine-readable source/hash contract is `requirements/h6-rear-hair-mount-interface.json`; final skin-integrated body/service and assembly mass are independently re-bound downstream. No PCB or frozen H1E/H5 files were modified.
