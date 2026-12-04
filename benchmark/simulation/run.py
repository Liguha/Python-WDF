from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SIMULATION_DIR = Path(__file__).resolve().parent
BENCHMARK_DIR = SIMULATION_DIR.parent
ROOT = BENCHMARK_DIR.parent
for path in (SIMULATION_DIR, BENCHMARK_DIR, ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from metrics import compute_all, save_metrics  # noqa: E402
from wdf_circuits import CIRCUITS, build_wdf, write_spice_netlists  # noqa: E402

DEFAULT_SAMPLERATE = 40_000
DEFAULT_DURATION = 1.0
DEFAULT_F_MIN = 20.0
DEFAULT_F_MAX = 20_000.0
DEFAULT_BANDS = 10


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run WDF and ngspice benchmark data generation")
    parser.add_argument("--samplerate", type=int, default=DEFAULT_SAMPLERATE)
    parser.add_argument("--duration", type=float, default=DEFAULT_DURATION)
    parser.add_argument("--f-min", type=float, default=DEFAULT_F_MIN)
    parser.add_argument("--f-max", type=float, default=DEFAULT_F_MAX)
    parser.add_argument("--bands", type=int, default=DEFAULT_BANDS)
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--skip-wdf", action="store_true")
    parser.add_argument("--skip-spice", action="store_true")
    parser.add_argument("--skip-metrics", action="store_true")
    return parser.parse_args()


def run_wdf(names: list[str], samplerate: int, duration: float, runtime: Path) -> list[str]:
    wdf_dir = runtime / "wdf"
    wdf_dir.mkdir(parents=True, exist_ok=True)
    n_samples = int(round(samplerate * duration))
    delta = np.zeros(n_samples, dtype=float)
    delta[0] = 1.0
    completed: list[str] = []

    for name in names:
        circuit = CIRCUITS[name]
        started = time.perf_counter()
        try:
            scheme = build_wdf(circuit, samplerate)
            impulse = np.asarray(
                scheme.process_signal({circuit.source: delta})[0], dtype=float
            )
        except Exception as error:  # noqa: BLE001
            print(f"[WDF] {name}: FAILED ({type(error).__name__}: {error})")
            continue
        response = np.fft.rfft(impulse)
        frequencies = np.fft.rfftfreq(impulse.size, 1.0 / samplerate)
        np.savez_compressed(
            wdf_dir / f"{name}.npz", frequencies=frequencies, response=response
        )
        elapsed = time.perf_counter() - started
        print(f"[WDF] {name}: {impulse.size} samples in {elapsed:.2f} s")
        completed.append(name)
    return completed


def run_ngspice(netlist_dir: Path, runtime: Path) -> list[str]:
    spice_dir = runtime / "spice"
    spice_dir.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["bash", str(netlist_dir / "run.sh"), str(spice_dir), str(netlist_dir)],
        check=True,
        text=True,
        capture_output=True,
    )
    if result.stdout.strip():
        print(result.stdout.strip())
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)

    completed: list[str] = []
    for dat_path in sorted(spice_dir.glob("*.dat")):
        name = dat_path.stem
        data = np.loadtxt(dat_path)
        if data.ndim != 2 or data.shape[1] < 3:
            print(f"[SPICE] {name}: unexpected data shape {data.shape}")
            continue
        frequencies = data[:, 0]
        response = data[:, 1] + 1j * data[:, 2]
        np.savez_compressed(
            spice_dir / f"{name}.npz", frequencies=frequencies, response=response
        )
        print(f"[SPICE] {name}: {frequencies.size} bins")
        completed.append(name)
    return completed


def tool_version(command: list[str]) -> str:
    try:
        result = subprocess.run(command, check=False, text=True, capture_output=True)
        lines = (result.stdout or result.stderr).strip().splitlines()
        for line in lines:
            stripped = line.strip()
            if stripped and set(stripped) != {"*"}:
                return stripped
        return "unknown"
    except Exception:  # noqa: BLE001
        return "unavailable"


def write_manifest(runtime: Path, args: argparse.Namespace, wdf_names: list[str], spice_names: list[str]) -> None:
    try:
        commit = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            check=True,
            text=True,
            capture_output=True,
        ).stdout.strip()
    except Exception:  # noqa: BLE001
        commit = "unknown"
    manifest = {
        "samplerate": args.samplerate,
        "duration": args.duration,
        "n_samples": int(round(args.samplerate * args.duration)),
        "f_min": args.f_min,
        "f_max": args.f_max,
        "bands": args.bands,
        "spice_start": 1.0,
        "spice_stop": args.samplerate / 2.0,
        "spice_points": args.samplerate // 2,
        "wdf_circuits": wdf_names,
        "spice_circuits": spice_names,
        "git_commit": commit,
        "python": sys.version.splitlines()[0],
        "ngspice": tool_version(["ngspice", "--version"]),
    }
    (runtime / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main() -> None:
    args = parse_args()
    runtime = SIMULATION_DIR / "runtime"
    netlist_dir = SIMULATION_DIR / "spice_circuits"
    names = args.only if args.only else list(CIRCUITS)
    unknown = sorted(set(names) - set(CIRCUITS))
    if unknown:
        raise SystemExit(f"Unknown circuits: {', '.join(unknown)}")

    if not args.skip_spice:
        write_spice_netlists(
            netlist_dir,
            n_points=args.samplerate // 2,
            f_start=1.0,
            f_stop=args.samplerate / 2.0,
        )

    wdf_names = (
        [name for name in names if (runtime / "wdf" / f"{name}.npz").exists()]
        if args.skip_wdf
        else run_wdf(names, args.samplerate, args.duration, runtime)
    )
    spice_names = (
        [name for name in names if (runtime / "spice" / f"{name}.npz").exists()]
        if args.skip_spice
        else run_ngspice(netlist_dir, runtime)
    )

    available = [
        name
        for name in names
        if name in wdf_names
        and name in spice_names
        and (runtime / "wdf" / f"{name}.npz").exists()
        and (runtime / "spice" / f"{name}.npz").exists()
    ]

    if not args.skip_metrics and available:
        results = compute_all(
            runtime,
            available,
            fs=args.samplerate,
            f_min=args.f_min,
            f_max=args.f_max,
            n_bands=args.bands,
        )
        save_metrics(results, runtime / "metrics.json")
        print(f"[metrics] wrote {runtime / 'metrics.json'} for {len(results)} circuits")

    write_manifest(runtime, args, wdf_names, spice_names)


if __name__ == "__main__":
    main()
