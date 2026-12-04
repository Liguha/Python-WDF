from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import (  # noqa: E402
    Capacitor,
    Inductor,
    LumpedElement,
    Netlist,
    Resistor,
    VoltageSource,
    WDFScheme,
)


@dataclass(frozen=True)
class Element:
    kind: str
    name: str
    nodes: tuple[str, str]
    value: float
    rs: float = 0.0


@dataclass(frozen=True)
class Circuit:
    name: str
    elements: tuple[Element, ...]
    output: tuple[str, str]

    @property
    def source(self) -> str:
        return next(element.name for element in self.elements if element.kind == "V")


def element(kind: str, name: str, nodes: tuple[str, str], value: float) -> Element:
    return Element(kind, name, nodes, value)


def source(name: str, nodes: tuple[str, str], rs: float) -> Element:
    return Element("V", name, nodes, 1.0, rs)


CIRCUITS: dict[str, Circuit] = {
    "bassman": Circuit(
        "bassman",
        (
            source("vin", ("in", "gnd"), 1e-3),
            element("C", "c1", ("in", "n1"), 0.25e-9),
            element("R", "r1", ("n1", "out"), 125e3),
            element("R", "r2", ("out", "n4"), 125e3),
            element("R", "r3", ("in", "n3"), 56e3),
            element("C", "c2", ("n3", "n4"), 20e-9),
            element("C", "c3", ("n3", "n6"), 20e-9),
            element("R", "r4", ("n4", "n5"), 0.5e6),
            element("R", "r5", ("n5", "n6"), 12.5e3),
            element("R", "r6", ("n6", "gnd"), 12.5e3),
        ),
        ("out", "gnd"),
    ),
    "rlc_lowpass": Circuit(
        "rlc_lowpass",
        (
            source("vin", ("in", "gnd"), 1e-3),
            element("R", "r1", ("in", "n2"), 25.0),
            element("L", "l1", ("n2", "out"), 10e-3),
            element("C", "c1", ("out", "gnd"), 1e-6),
        ),
        ("out", "gnd"),
    ),
    "bridgedt_bandstop": Circuit(
        "bridgedt_bandstop",
        (
            source("vin", ("in", "gnd"), 1e-3),
            element("R", "r1", ("gnd", "n2"), 53.8e3),
            element("R", "r2", ("in", "out"), 1e6),
            element("C", "c1", ("in", "n2"), 15e-9),
            element("C", "c2", ("n2", "out"), 15e-9),
            element("R", "r3", ("gnd", "out"), 1e6),
        ),
        ("out", "gnd"),
    ),
    "rlc_highpass": Circuit(
        "rlc_highpass",
        (
            source("vin", ("in", "gnd"), 1e-3),
            element("C", "c1", ("in", "n1"), 6.332573977646111e-7),
            element("L", "l1", ("n1", "out"), 10e-3),
            element("R", "r1", ("out", "gnd"), 251.32741228718345),
        ),
        ("out", "gnd"),
    ),
    "rlc_bandpass": Circuit(
        "rlc_bandpass",
        (
            source("vin", ("in", "gnd"), 1e-3),
            element("R", "r1", ("in", "n1"), 20.94395102393195),
            element("L", "l1", ("n1", "n2"), 10e-3),
            element("C", "c1", ("n2", "gnd"), 2.5330295910584444e-6),
        ),
        ("in", "n1"),
    ),
    "twin_t_notch": Circuit(
        "twin_t_notch",
        (
            source("vin", ("in", "gnd"), 1e-3),
            element("R", "r1", ("in", "n1"), 10e3),
            element("R", "r2", ("n1", "out"), 10e3),
            element("C", "c3", ("n1", "gnd"), 3.183098861837907e-8),
            element("C", "c1", ("in", "n2"), 1.5915494309189534e-8),
            element("C", "c2", ("n2", "out"), 1.5915494309189534e-8),
            element("R", "r3", ("n2", "gnd"), 5e3),
        ),
        ("out", "gnd"),
    ),
    "butterworth_lowpass_3": Circuit(
        "butterworth_lowpass_3",
        (
            source("vin", ("in", "gnd"), 50.0),
            element("L", "l1", ("in", "n1"), 3.9788735772973835e-3),
            element("C", "c2", ("n1", "gnd"), 3.1830988618379067e-6),
            element("L", "l3", ("n1", "out"), 3.9788735772973835e-3),
            element("R", "rload", ("out", "gnd"), 50.0),
        ),
        ("out", "gnd"),
    ),
    "butterworth_highpass_3": Circuit(
        "butterworth_highpass_3",
        (
            source("vin", ("in", "gnd"), 50.0),
            element("C", "c1", ("in", "n1"), 1.5915494309189533e-6),
            element("L", "l2", ("n1", "gnd"), 1.9894367886486917e-3),
            element("C", "c3", ("n1", "out"), 1.5915494309189533e-6),
            element("R", "rload", ("out", "gnd"), 50.0),
        ),
        ("out", "gnd"),
    ),
    "butterworth_lowpass_4": Circuit(
        "butterworth_lowpass_4",
        (
            source("vin", ("in", "gnd"), 50.0),
            element("L", "l1", ("in", "n1"), 6.090595990027705e-3),
            element("C", "c2", ("n1", "gnd"), 5.881599776824028e-6),
            element("L", "l3", ("n1", "n2"), 0.014703999442060073),
            element("C", "c4", ("n2", "gnd"), 2.4362383960110813e-6),
            element("R", "rload", ("n2", "gnd"), 50.0),
        ),
        ("n2", "gnd"),
    ),
    "parallel_rlc_notch": Circuit(
        "parallel_rlc_notch",
        (
            source("vin", ("in", "gnd"), 1e-3),
            element("R", "rp", ("in", "out"), 10e3),
            element("L", "lp", ("in", "out"), 10e-3),
            element("C", "cp", ("in", "out"), 6.332573977646111e-7),
            element("R", "rload", ("out", "gnd"), 50.0),
        ),
        ("out", "gnd"),
    ),
}


def _node_map(circuit: Circuit) -> dict[str, int]:
    mapping = {"gnd": 0}
    next_node = 1
    for element_ in circuit.elements:
        for node in element_.nodes:
            if node in mapping:
                continue
            mapping[node] = next_node
            next_node += 1
    return mapping


def build_wdf(circuit: Circuit, samplerate: int) -> WDFScheme:
    nodes = _node_map(circuit)
    lumped: list[LumpedElement] = []
    for element_ in circuit.elements:
        p, q = (nodes[node] for node in element_.nodes)
        if element_.kind == "R":
            component = Resistor(element_.value)
        elif element_.kind == "C":
            component = Capacitor(element_.value)
        elif element_.kind == "L":
            component = Inductor(element_.value)
        elif element_.kind == "V":
            component = VoltageSource(element_.rs, None)
        else:
            raise ValueError(f"Unsupported element kind: {element_.kind}")
        lumped.append(LumpedElement(element_.name, component, (p, q)))
    output = tuple(nodes[node] for node in circuit.output)
    return WDFScheme(samplerate, Netlist(*lumped), outputs=[output])


def _spice_node(node: str) -> str:
    return "0" if node == "gnd" else node


def spice_netlist(circuit: Circuit, n_points: int, f_start: float, f_stop: float) -> str:
    lines = [f"* {circuit.name}"]
    for element_ in circuit.elements:
        p, q = (_spice_node(node) for node in element_.nodes)
        if element_.kind == "V":
            internal = f"{element_.name}_int"
            lines.append(f"V{element_.name} {internal} {q} DC 0 AC 1")
            if element_.rs > 0:
                lines.append(f"R{element_.name}_rs {p} {internal} {element_.rs:.15g}")
            else:
                lines[-1] = f"V{element_.name} {p} {q} DC 0 AC 1"
        else:
            lines.append(f"{element_.kind}{element_.name} {p} {q} {element_.value:.15g}")
    out_p, out_m = (_spice_node(node) for node in circuit.output)
    if out_m == "0":
        output_expression = f"v({out_p})"
    else:
        output_expression = f"v({out_p})-v({out_m})"
    lines.extend(
        [
            ".control",
            "set wr_singlescale",
            f"ac lin {n_points} {f_start:.15g} {f_stop:.15g}",
            f"wrdata {circuit.name}.dat {output_expression}",
            "quit",
            ".endc",
            ".end",
        ]
    )
    return "\n".join(lines) + "\n"


def write_spice_netlists(directory: Path, n_points: int, f_start: float, f_stop: float) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for circuit in CIRCUITS.values():
        path = directory / f"{circuit.name}.cir"
        path.write_text(spice_netlist(circuit, n_points, f_start, f_stop))
