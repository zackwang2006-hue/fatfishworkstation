"""Read-only independent comparison of JLCEDA native netlists and frozen intent.

Run after exporting both boards and reading ALL pin.noConnected booleans back:
  python hardware/jingjing-speaker/scripts/verify_h1_native_netlists.py
  python .../verify_h1_native_netlists.py --board AudioFrontEnd
  python .../verify_h1_native_netlists.py --self-test

Defaults: verification/h1/<Board>-native-netlist.json and <Board>-nc-flags.json.
NC evidence format (not a list of intended NCs):
  {"board":"AudioFrontEnd", "netlist_sha256":"<raw export file SHA256>",
   "components":[{"ref":"U101","pins":[
     {"pinNumber":"1","noConnected":false}, ...]}]}
Alternatively use top-level "pins":[{"ref":...,"pinNumber":...,"noConnected":...}].
Evidence must include every physical pin; no missing flag is treated as false.
Only an empty net or a singleton auto-net N$<id> is allowed for explicit NC.
Exit 0 means comparison passed, 1 mismatch, 2 input/schema/tooling failure.
This does not launch EDA, repair data, or certify PCB geometry/hardware behavior.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTO_NET = re.compile(r"^N\$[A-Za-z0-9_.-]+$")
BOARDS = {"AudioFrontEnd": 68, "MainPower": 88}
TEST_POINTS = {"TP1": "UART_TX", "TP2": "UART_RX", "TP3": "GND", "TP4": "3V3_DIG"}
TEST_POINT_DEVICE = "d45be48edf5f4f4eb9e20c75671b7f3b"
TEST_POINT_PACKAGE = "Test-Point-0.5mm"


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key}")
        result[key] = value
    return result


def loads(text):
    return json.loads(text, object_pairs_hook=no_duplicate_keys)


def read_json(path):
    return loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def unwrap_native(document):
    """Accept the raw export or an archived CLI result containing its JSON text."""
    if isinstance(document, dict) and "result" in document:
        if document.get("returncode", 0) != 0 or document["result"].get("ok") is not True:
            raise ValueError("Native export tool result was not successful")
        document = document["result"].get("value")
    if isinstance(document, dict) and "netlist" in document and "components" not in document:
        document = document["netlist"]
    if isinstance(document, str):
        document = loads(document)
    if not isinstance(document, dict) or not isinstance(document.get("components"), dict):
        raise ValueError("Expected JLCEDA native components object, not an intent/summary file")
    return document


def is_no(value):
    return isinstance(value, str) and value.strip().lower() in {"no", "false", "0"}


def compare_board(design, native, evidence, board, netlist_hash, expected_count=None):
    errors, notes = [], []

    def fail(code, **detail):
        errors.append(dict(code=code, **detail))

    expected = {}
    expected_pins = {}
    for part in design.get("components", []):
        ref = part.get("ref")
        if not isinstance(ref, str) or not ref:
            fail("INVALID_DESIGN_REF", ref=ref)
            continue
        if ref in expected:
            fail("DUPLICATE_DESIGN_REF", ref=ref)
        expected[ref] = part
        pins = part.get("pins", {})
        ncs = part.get("nc_pins", [])
        if not isinstance(pins, dict) or not isinstance(ncs, list):
            raise ValueError(f"Invalid design pins/nc_pins for {ref}")
        if len(ncs) != len(set(ncs)):
            fail("DUPLICATE_DESIGN_NC", ref=ref)
        for pin, net in pins.items():
            if not isinstance(pin, str) or not isinstance(net, str) or not net:
                fail("INVALID_DESIGN_PIN_NET", ref=ref, pin=pin, net=net)
            expected_pins[(ref, str(pin))] = net
        for pin in ncs:
            if str(pin) in pins:
                fail("DESIGN_PIN_BOTH_CONNECTED_AND_NC", ref=ref, pin=pin)
            expected_pins[(ref, str(pin))] = None
    if expected_count is not None and len(expected) != expected_count:
        fail("DESIGN_COMPONENT_COUNT", expected=expected_count, actual=len(expected))

    actual = {}
    actual_pins = {}
    actual_net_endpoints = defaultdict(set)
    ignored = []
    for unique_id, component in native["components"].items():
        if not isinstance(component, dict) or not isinstance(component.get("props"), dict):
            fail("MALFORMED_NATIVE_COMPONENT", native_id=unique_id)
            continue
        props = component["props"]
        ref = props.get("Designator")
        physical = not is_no(props.get("Convert to PCB"))
        if ref not in expected and not physical:
            ignored.append(dict(native_id=unique_id, ref=ref, reason="explicit Convert to PCB=no"))
            # Its endpoints still count: a supposedly NC pin cannot be connected to it.
        else:
            if not isinstance(ref, str) or not ref:
                fail("NATIVE_COMPONENT_WITHOUT_DESIGNATOR", native_id=unique_id)
                ref = f"<unnamed:{unique_id}>"
            if ref in actual:
                fail("DUPLICATE_NATIVE_REF", ref=ref, native_id=unique_id)
            actual[ref] = component
        pinmap = component.get("pinInfoMap")
        if not isinstance(pinmap, dict):
            fail("MISSING_NATIVE_PIN_MAP", ref=ref)
            continue
        for key, entry in pinmap.items():
            if not isinstance(entry, dict):
                fail("MALFORMED_NATIVE_PIN", ref=ref, pin=key)
                continue
            pin = str(key)
            if str(entry.get("number", "")) != pin:
                fail("NATIVE_PIN_NUMBER_KEY_MISMATCH", ref=ref, key=pin, number=entry.get("number"))
            props_number = entry.get("props", {}).get("Pin Number")
            if props_number is not None and str(props_number) != pin:
                fail("NATIVE_PIN_PROPERTY_MISMATCH", ref=ref, pin=pin, property=props_number)
            endpoint = (str(ref), pin)
            if endpoint in actual_pins:
                fail("DUPLICATE_NATIVE_ENDPOINT", ref=ref, pin=pin)
            if "net" not in entry:
                fail("MISSING_NATIVE_NET_FIELD", ref=ref, pin=pin)
            net = entry.get("net")
            if net is not None and not isinstance(net, str):
                fail("INVALID_NATIVE_NET_TYPE", ref=ref, pin=pin)
            actual_pins[endpoint] = net
            if isinstance(net, str) and net:
                actual_net_endpoints[net].add(endpoint)

    for ref in sorted(set(expected) - set(actual)):
        fail("MISSING_COMPONENT", ref=ref)
    for ref in sorted(set(actual) - set(expected)):
        fail("EXTRA_PCB_COMPONENT", ref=ref)
    for ref in sorted(set(actual) & set(expected)):
        props = actual[ref]["props"]
        part = expected[ref]
        if is_no(props.get("Convert to PCB")):
            fail("EXPECTED_COMPONENT_EXCLUDED_FROM_PCB", ref=ref)
        supplement = part.get("native_supplement_kind") == "pcb_test_point"
        supplier = props.get("Supplier Part")
        if supplement:
            # System-library copper test points have no purchased supplier part.
            if supplier not in (None, ""):
                fail("SUPPLEMENT_HAS_SUPPLIER_PART", ref=ref, actual=supplier)
            if not is_no(props.get("Add into BOM")):
                fail("SUPPLEMENT_NOT_EXCLUDED_FROM_BOM", ref=ref, actual=props.get("Add into BOM"))
            if props.get("FootprintName") != part.get("package"):
                fail("SUPPLEMENT_FOOTPRINT_MISMATCH", ref=ref, expected=part.get("package"), actual=props.get("FootprintName"))
            if str(props.get("Convert to PCB", "")).lower() != "yes":
                fail("SUPPLEMENT_NOT_EXPLICITLY_PCB", ref=ref)
        elif supplier != part.get("code"):
            fail("SUPPLIER_PART_MISMATCH", ref=ref, expected=part.get("code"), actual=props.get("Supplier Part"))
        # These properties were explicitly written by the H1 placement job.
        if props.get("Jingjing DNP") != ("YES" if part.get("dnp") else "NO"):
            fail("DNP_PROPERTY_MISMATCH", ref=ref, expected=part.get("dnp"), actual=props.get("Jingjing DNP"))
        if props.get("Jingjing Value") != part.get("value"):
            fail("VALUE_PROPERTY_MISMATCH", ref=ref, expected=part.get("value"), actual=props.get("Jingjing Value"))
        wanted = {pin for owner, pin in expected_pins if owner == ref}
        found = set(actual[ref].get("pinInfoMap", {}))
        for pin in sorted(wanted - found):
            fail("MISSING_PIN", ref=ref, pin=pin)
        for pin in sorted(found - wanted):
            fail("EXTRA_PIN", ref=ref, pin=pin)

    # A separate readback is mandatory because NC markers are not reliably in netlists.
    flags = {}
    if not isinstance(evidence, dict):
        raise ValueError("NC evidence must be an object")
    if evidence.get("board") != board:
        fail("NC_EVIDENCE_BOARD", expected=board, actual=evidence.get("board"))
    if evidence.get("netlist_sha256") != netlist_hash:
        fail("NC_EVIDENCE_HASH", expected=netlist_hash, actual=evidence.get("netlist_sha256"))
    records = []
    if "components" in evidence:
        if not isinstance(evidence["components"], list):
            raise ValueError("NC evidence components must be a list")
        for part in evidence["components"]:
            for pin in part.get("pins", []):
                records.append(dict(pin, ref=part.get("ref")))
    elif isinstance(evidence.get("pins"), list):
        records = evidence["pins"]
    else:
        fail("NC_EVIDENCE_PIN_LIST_MISSING")
    for entry in records:
        endpoint = (str(entry.get("ref", "")), str(entry.get("pinNumber", entry.get("pin", ""))))
        if endpoint in flags:
            fail("DUPLICATE_NC_FLAG", ref=endpoint[0], pin=endpoint[1])
        flag = entry.get("noConnected")
        if type(flag) is not bool:
            fail("NC_FLAG_NOT_BOOLEAN", ref=endpoint[0], pin=endpoint[1], value=flag)
        flags[endpoint] = flag
    for endpoint in sorted(set(expected_pins) - set(flags)):
        fail("MISSING_NC_FLAG", ref=endpoint[0], pin=endpoint[1])
    for endpoint in sorted(set(flags) - set(expected_pins)):
        fail("EXTRA_NC_FLAG_ENDPOINT", ref=endpoint[0], pin=endpoint[1])

    merged = defaultdict(set)
    split = defaultdict(set)
    for endpoint, wanted in expected_pins.items():
        ref, pin = endpoint
        if endpoint not in actual_pins:
            continue
        found = actual_pins[endpoint]
        if wanted is None:
            if flags.get(endpoint) is not True:
                fail("NC_MARKER_REQUIRED", ref=ref, pin=pin)
            if found not in (None, ""):
                if not isinstance(found, str) or not AUTO_NET.fullmatch(found):
                    fail("NC_ON_NAMED_NET", ref=ref, pin=pin, net=found)
                elif actual_net_endpoints[found] != {endpoint}:
                    fail("NC_NET_NOT_SINGLETON", ref=ref, pin=pin, net=found,
                         endpoints=sorted(actual_net_endpoints[found]))
        else:
            if flags.get(endpoint) is not False:
                fail("CONNECTED_PIN_MARKED_NC", ref=ref, pin=pin)
            if found != wanted:
                fail("PIN_NET_MISMATCH", ref=ref, pin=pin, expected=wanted, actual=found)
            if isinstance(found, str) and found:
                merged[found].add(wanted)
                split[wanted].add(found)
    for net, intended in sorted(merged.items()):
        if len(intended) > 1:
            fail("ACCIDENTAL_NET_MERGE", actual_net=net, intended_nets=sorted(intended))
    for net, found in sorted(split.items()):
        if len(found) > 1:
            fail("ACCIDENTAL_NET_SPLIT", intended_net=net, actual_nets=sorted(found))
    notes.append("DNP parts remain expected physical footprints; this compares wires, not conduction through components.")
    return dict(board=board, status="pass" if not errors else "fail", errors=errors,
                expected_components=len(expected), actual_components=len(actual),
                expected_pins=len(expected_pins), actual_expected_component_pins=sum(
                    owner in expected for owner, _ in actual_pins),
                expected_nc_pins=sum(x is None for x in expected_pins.values()),
                native_nc_flags=len(flags), ignored_non_pcb_components=ignored, notes=notes)


def verify_main_derivation(semantic, derived, mapping, semantic_hash):
    """Independently validate derived pin aliases against the frozen source/mapping."""
    errors = []
    if mapping.get("frozen_input_sha256") != semantic_hash:
        errors.append(dict(code="PIN_MAPPING_SOURCE_HASH_MISMATCH"))
    mapped = {x["ref"]: x for x in mapping.get("components", [])}
    source_parts = {x["ref"]: x for x in semantic["components"]}
    native_parts = {x["ref"]: x for x in derived["components"]}
    if len(mapped) != len(mapping.get("components", [])):
        errors.append(dict(code="DUPLICATE_MAPPING_REF"))
    if set(mapped) != set(mapping.get("complete_target_refs", [])):
        errors.append(dict(code="MAPPING_TARGET_SET_CHANGED"))
    if set(mapped) - set(source_parts):
        errors.append(dict(code="MAPPING_UNKNOWN_COMPONENT"))
    if len(source_parts) != len(semantic["components"]) or len(native_parts) != len(derived["components"]):
        errors.append(dict(code="DUPLICATE_DERIVATION_REF"))
    if len(source_parts) != 88:
        errors.append(dict(code="MAIN_FROZEN_BASE_COUNT", expected=88, actual=len(source_parts)))
    supplements = {}
    if "native_supplements" in derived:
        block = derived["native_supplements"]
        if not isinstance(block, dict) or not isinstance(block.get("components"), list):
            errors.append(dict(code="INVALID_NATIVE_SUPPLEMENTS_SCHEMA"))
        else:
            if not isinstance(block.get("reason"), str) or not block["reason"].strip():
                errors.append(dict(code="SUPPLEMENT_REASON_MISSING"))
            supplements = {x["ref"]: x for x in block["components"]}
            if len(block["components"]) != 4 or set(supplements) != set(TEST_POINTS):
                errors.append(dict(code="SUPPLEMENT_REF_SET_NOT_APPROVED"))
            for ref, part in supplements.items():
                net = TEST_POINTS.get(ref)
                valid = (net is not None and ref not in source_parts
                         and part.get("code") == ""
                         and part.get("mpn") == "PCB copper test point"
                         and part.get("value") == f"{net} test point"
                         and part.get("pins") == {"1": net}
                         and part.get("nc_pins") == []
                         and part.get("dnp") is False
                         and part.get("add_into_bom") is False
                         and part.get("native_supplement_kind") == "pcb_test_point"
                         and part.get("native_device_uuid") == TEST_POINT_DEVICE
                         and part.get("package") == TEST_POINT_PACKAGE)
                if not valid:
                    errors.append(dict(code="INVALID_NATIVE_SUPPLEMENT_RECORD", ref=ref))
                if native_parts.get(ref) != part:
                    errors.append(dict(code="SUPPLEMENT_COPY_DIFFERS_FROM_COMPONENT", ref=ref))
    if set(source_parts) | set(supplements) != set(native_parts):
        errors.append(dict(code="DERIVED_COMPONENT_SET_CHANGED"))
    for ref, part in source_parts.items():
        if ref not in native_parts:
            continue
        target = native_parts[ref]
        for key in ("code", "mpn", "value", "dnp", "package"):
            if target.get(key) != part.get(key):
                errors.append(dict(code="DERIVED_SEMANTICS_CHANGED", ref=ref, field=key))
        if target.get("add_into_bom", True) != part.get("add_into_bom", True) or target.get("native_supplement_kind"):
            errors.append(dict(code="DERIVED_BASE_BOM_STATUS_CHANGED", ref=ref))
        m = mapped.get(ref, {})
        if m and (m.get("code") != part["code"] or m.get("status") != "approved_for_native_wiring_mapping"):
            errors.append(dict(code="UNAPPROVED_NATIVE_MAPPING", ref=ref))
        aliases = m.get("desired_pin_to_actual_pin", {})
        if m and set(aliases) != set(part["pins"]) | set(part.get("nc_pins", [])):
            errors.append(dict(code="MAPPING_PIN_COVERAGE", ref=ref))
        if len(set(str(x) for x in aliases.values())) != len(aliases):
            errors.append(dict(code="MAPPING_COLLAPSES_PHYSICAL_PINS", ref=ref))
        wanted = {}
        for pin, net in part["pins"].items():
            actual = str(aliases.get(pin, pin))
            if actual in wanted and wanted[actual] != net:
                errors.append(dict(code="MAPPING_SHORTS_SOURCE_NETS", ref=ref, pin=actual))
            wanted[actual] = net
        for pin, net in m.get("extra_native_pin_connections", {}).items():
            if pin in wanted and wanted[pin] != net:
                errors.append(dict(code="MAPPING_EXTRA_PIN_CONFLICT", ref=ref, pin=pin))
            wanted[pin] = net
        ncs = {str(aliases.get(pin, pin)) for pin in part.get("nc_pins", [])}
        if wanted != target["pins"] or ncs != set(target.get("nc_pins", [])):
            errors.append(dict(code="DERIVED_PINS_DIFFER_FROM_REVIEWED_MAPPING", ref=ref))
        if m and (wanted != m.get("actual_pin_to_net") or ncs != set(m.get("actual_nc_pins", []))):
            errors.append(dict(code="MAPPING_INTERNAL_INCONSISTENCY", ref=ref))
    return errors


def self_test():
    design = {"components": [
        {"ref": "U1", "code": "C1", "value": "IC", "dnp": False,
         "pins": {"1": "VDD", "2": "SIG"}, "nc_pins": ["3"]},
        {"ref": "C1", "code": "C2", "value": "100n", "dnp": True,
         "pins": {"1": "VDD", "2": "GND"}, "nc_pins": []}]}
    native = {"components": {}}
    evidence = {"board": "Fixture", "netlist_sha256": "fixture", "pins": []}
    for i, c in enumerate(design["components"]):
        pm = {pin: {"number": pin, "net": net} for pin, net in c["pins"].items()}
        pm.update({pin: {"number": pin, "net": "N$1"} for pin in c["nc_pins"]})
        native["components"][str(i)] = {"props": {"Designator": c["ref"], "Supplier Part": c["code"],
            "Convert to PCB": "yes", "Jingjing DNP": "YES" if c["dnp"] else "NO", "Jingjing Value": c["value"]}, "pinInfoMap": pm}
        evidence["pins"].extend({"ref": c["ref"], "pinNumber": pin, "noConnected": pin in c["nc_pins"]} for pin in pm)
    cases = []
    def run(name, mutate=None, want=None):
        a, b, c = copy.deepcopy(design), copy.deepcopy(native), copy.deepcopy(evidence)
        if mutate: mutate(a, b, c)
        result = compare_board(a, b, c, "Fixture", "fixture", 2)
        codes = {x["code"] for x in result["errors"]}
        ok = not codes if want is None else want in codes
        cases.append(dict(name=name, passed=ok, codes=sorted(codes)))
    run("valid singleton NC")
    run("valid empty NC", lambda a,b,c: b["components"]["0"]["pinInfoMap"]["3"].update(net=""))
    run("missing component", lambda a,b,c: b["components"].pop("1"), "MISSING_COMPONENT")
    run("extra PCB component", lambda a,b,c: b["components"].update(extra={"props":{"Designator":"R9","Convert to PCB":"yes"},"pinInfoMap":{}}), "EXTRA_PCB_COMPONENT")
    run("missing pin", lambda a,b,c: b["components"]["0"]["pinInfoMap"].pop("2"), "MISSING_PIN")
    run("extra pin", lambda a,b,c: b["components"]["0"]["pinInfoMap"].update({"4":{"number":"4","net":"GND"}}), "EXTRA_PIN")
    run("wrong supplier", lambda a,b,c: b["components"]["0"]["props"].update({"Supplier Part":"C99"}), "SUPPLIER_PART_MISMATCH")
    run("accidental merge", lambda a,b,c: b["components"]["0"]["pinInfoMap"]["2"].update(net="VDD"), "ACCIDENTAL_NET_MERGE")
    run("accidental split", lambda a,b,c: b["components"]["1"]["pinInfoMap"]["1"].update(net="N$2"), "ACCIDENTAL_NET_SPLIT")
    run("NC tied real net", lambda a,b,c: b["components"]["0"]["pinInfoMap"]["3"].update(net="GND"), "NC_ON_NAMED_NET")
    run("NC joined other pin", lambda a,b,c: b["components"]["1"]["pinInfoMap"]["2"].update(net="N$1"), "NC_NET_NOT_SINGLETON")
    run("missing NC flag", lambda a,b,c: c["pins"].pop(2), "MISSING_NC_FLAG")
    run("connected pin falsely NC", lambda a,b,c: c["pins"][0].update(noConnected=True), "CONNECTED_PIN_MARKED_NC")
    run("NC flag string not boolean", lambda a,b,c: c["pins"][2].update(noConnected="true"), "NC_FLAG_NOT_BOOLEAN")
    run("stale evidence hash", lambda a,b,c: c.update(netlist_sha256="stale"), "NC_EVIDENCE_HASH")
    run("DNP omitted footprint", lambda a,b,c: b["components"]["1"]["props"].update({"Convert to PCB":"no"}), "EXPECTED_COMPONENT_EXCLUDED_FROM_PCB")
    run("duplicate ref", lambda a,b,c: b["components"].update(extra=copy.deepcopy(b["components"]["0"])), "DUPLICATE_NATIVE_REF")
    run("wrong pin key", lambda a,b,c: b["components"]["0"]["pinInfoMap"]["2"].update(number="3"), "NATIVE_PIN_NUMBER_KEY_MISMATCH")
    try:
        loads('{"pins":{"1":1,"1":2}}')
        dup_ok = False
    except ValueError:
        dup_ok = True
    cases.append(dict(name="reject duplicate JSON keys", passed=dup_ok))
    # Supplement authorization is checked independently of the native endpoint
    # comparison, with 88 unchanged purchased instances in every fixture.
    base = {"components": [{"ref": f"U{i}", "code": f"C{i}", "mpn": "IC",
        "value": "IC", "package": "P", "dnp": False, "pins": {"1": "VDD"}, "nc_pins": []}
        for i in range(1, 89)]}
    addition = [{"ref": ref, "code": "", "mpn": "PCB copper test point",
        "value": f"{net} test point", "package": TEST_POINT_PACKAGE,
        "pins": {"1": net}, "nc_pins": [], "dnp": False, "add_into_bom": False,
        "native_supplement_kind": "pcb_test_point", "native_device_uuid": TEST_POINT_DEVICE}
        for ref, net in TEST_POINTS.items()]
    extended = copy.deepcopy(base)
    extended["components"].extend(copy.deepcopy(addition))
    extended["native_supplements"] = {"reason": "UART test pads", "components": copy.deepcopy(addition)}
    alias_fixture = {"frozen_input_sha256": "fixture", "components": [], "complete_target_refs": []}
    def derivation_case(name, mutate=None, want=None):
        d = copy.deepcopy(extended)
        if mutate: mutate(d)
        codes = {x["code"] for x in verify_main_derivation(base, d, alias_fixture, "fixture")}
        cases.append(dict(name=name, passed=(not codes if want is None else want in codes), codes=sorted(codes)))
    def change_supplement(d, **fields):
        for parts in [d["components"], d["native_supplements"]["components"]]:
            next(p for p in parts if p["ref"] == "TP1").update(fields)
    derivation_case("approved four copper test points")
    derivation_case("supplement added to procurement", lambda d: change_supplement(d, code="C99"), "INVALID_NATIVE_SUPPLEMENT_RECORD")
    derivation_case("supplement BOM true", lambda d: change_supplement(d, add_into_bom=True), "INVALID_NATIVE_SUPPLEMENT_RECORD")
    derivation_case("supplement DNP true", lambda d: change_supplement(d, dnp=True), "INVALID_NATIVE_SUPPLEMENT_RECORD")
    derivation_case("supplement wrong net", lambda d: change_supplement(d, pins={"1":"5V_SYS"}), "INVALID_NATIVE_SUPPLEMENT_RECORD")
    derivation_case("supplement two pins", lambda d: change_supplement(d, pins={"1":"UART_TX","2":"GND"}), "INVALID_NATIVE_SUPPLEMENT_RECORD")
    derivation_case("supplement unapproved device", lambda d: change_supplement(d, native_device_uuid="unapproved"), "INVALID_NATIVE_SUPPLEMENT_RECORD")
    derivation_case("supplement unapproved package", lambda d: change_supplement(d, package="IC_PACKAGE"), "INVALID_NATIVE_SUPPLEMENT_RECORD")
    derivation_case("supplement copy mismatch", lambda d: d["components"][-4].update(value="wrong"), "SUPPLEMENT_COPY_DIFFERS_FROM_COMPONENT")
    derivation_case("supplement missing from components", lambda d: d["components"].pop(), "DERIVED_COMPONENT_SET_CHANGED")
    derivation_case("supplement missing approval", lambda d: d["native_supplements"]["components"].pop(), "SUPPLEMENT_REF_SET_NOT_APPROVED")
    derivation_case("original purchased instance changed", lambda d: d["components"][0].update(code="C99"), "DERIVED_SEMANTICS_CHANGED")
    # Native readback must show an actual PCB footprint excluded from the BOM.
    tp_design = {"components": [copy.deepcopy(addition[0])]}
    tp_native = {"components": {"t": {"props": {"Designator":"TP1", "Add into BOM":"no",
        "Convert to PCB":"yes", "Jingjing DNP":"NO", "Jingjing Value":"UART_TX test point",
        "FootprintName":TEST_POINT_PACKAGE}, "pinInfoMap":{"1":{"number":"1","net":"UART_TX"}}}}}
    tp_flags = {"board":"TPFixture", "netlist_sha256":"fixture",
                "pins":[{"ref":"TP1","pinNumber":"1","noConnected":False}]}
    def native_tp_case(name, mutate=None, want=None):
        b = copy.deepcopy(tp_native)
        if mutate: mutate(b["components"]["t"]["props"])
        codes = {x["code"] for x in compare_board(tp_design,b,tp_flags,"TPFixture","fixture",1)["errors"]}
        cases.append(dict(name=name, passed=(not codes if want is None else want in codes), codes=sorted(codes)))
    native_tp_case("native nonprocurement PCB test point")
    native_tp_case("native test point wrongly in BOM", lambda p:p.update({"Add into BOM":"yes"}), "SUPPLEMENT_NOT_EXCLUDED_FROM_BOM")
    native_tp_case("native test point has Ccode", lambda p:p.update({"Supplier Part":"C99"}), "SUPPLEMENT_HAS_SUPPLIER_PART")
    native_tp_case("native test point wrong footprint", lambda p:p.update({"FootprintName":"IC"}), "SUPPLEMENT_FOOTPRINT_MISMATCH")
    print(json.dumps(dict(scope="Synthetic checker regression cases; not native design acceptance", cases=cases,
                          passed=sum(x["passed"] for x in cases), failed=sum(not x["passed"] for x in cases)), indent=2))
    return 0 if all(x["passed"] for x in cases) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", choices=["all", *BOARDS], default="all")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--report", type=Path)
    ap.add_argument("--audio-design", type=Path, default=ROOT/"requirements/h1-audio-design.json")
    ap.add_argument("--main-design", type=Path, default=ROOT/"verification/h1/h1-main-native-design.json")
    ap.add_argument("--main-semantic-design", type=Path, default=ROOT/"requirements/h1-power-interface.json")
    ap.add_argument("--main-pin-mapping", type=Path, default=ROOT/"verification/h1/native-main-pin-mapping.json")
    for short, board in [("audio", "AudioFrontEnd"), ("main", "MainPower")]:
        ap.add_argument(f"--{short}-netlist", type=Path, default=ROOT/f"verification/h1/{board}-native-netlist.json")
        ap.add_argument(f"--{short}-nc-flags", type=Path, default=ROOT/f"verification/h1/{board}-nc-flags.json")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    selected = list(BOARDS) if args.board == "all" else [args.board]
    report = dict(scope="Native exported endpoint/identity/NC comparison only; not geometry or hardware acceptance",
                  timestamp_utc=datetime.now(timezone.utc).isoformat(), boards=[])
    exit_code = 0
    for board in selected:
        short = "audio" if board == "AudioFrontEnd" else "main"
        paths = {key: getattr(args, f"{short}_{key}") for key in ("design", "netlist", "nc_flags")}
        try:
            design = read_json(paths["design"])
            native = unwrap_native(read_json(paths["netlist"]))
            evidence = read_json(paths["nc_flags"])
            # Main's only allowed expansion is the independently validated four
            # test points. Counting alone is never the authorization to add parts.
            expected_count = len(design["components"]) if board == "MainPower" else BOARDS[board]
            result = compare_board(design, native, evidence, board, sha(paths["netlist"]), expected_count)
            if board == "MainPower":
                semantic = read_json(args.main_semantic_design)
                mapping = read_json(args.main_pin_mapping)
                result["errors"].extend(verify_main_derivation(semantic, design, mapping, sha(args.main_semantic_design)))
                paths.update(semantic_design=args.main_semantic_design, pin_mapping=args.main_pin_mapping)
                result["status"] = "fail" if result["errors"] else "pass"
            result["inputs"] = {key: {"path": str(path.resolve()), "sha256": sha(path)} for key, path in paths.items()}
            if result["errors"]:
                exit_code = max(exit_code, 1)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            result = dict(board=board, status="input_error", errors=[dict(code="INPUT_OR_SCHEMA_ERROR", detail=str(exc))],
                          paths={k: str(v.resolve()) for k,v in paths.items()})
            exit_code = 2
        report["boards"].append(result)
    report["status"] = "pass" if exit_code == 0 else "fail"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = args.report or ROOT/f"verification/h1/{stamp}-native-netlist-comparison.json"
    if path.exists():
        path = path.with_name(path.stem+"-"+stamp+path.suffix)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(dict(status=report["status"], report=str(path.resolve()), exit_code=exit_code,
                          boards=[dict(board=x["board"],status=x["status"],errors=len(x["errors"])) for x in report["boards"]]), ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
