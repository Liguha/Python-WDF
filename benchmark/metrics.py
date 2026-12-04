from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np


def hz_to_mel(hz: np.ndarray | float) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + np.asarray(hz, dtype=float) / 700.0)


def mel_to_hz(mel: np.ndarray | float) -> np.ndarray:
    return 700.0 * (10.0 ** (np.asarray(mel, dtype=float) / 2595.0) - 1.0)


def mel_edges(f_min: float, f_max: float, n_bands: int) -> np.ndarray:
    return mel_to_hz(np.linspace(hz_to_mel(f_min), hz_to_mel(f_max), n_bands + 1))


def align_spectra(f_wdf: np.ndarray, h_wdf: np.ndarray, f_spice: np.ndarray, h_spice: np.ndarray, tolerance: float = 1e-6) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mask = (f_wdf >= f_spice[0] - tolerance) & (f_wdf <= f_spice[-1] + tolerance)
    f_common = f_wdf[mask]
    h_common = h_wdf[mask]
    if f_common.shape == f_spice.shape and np.allclose(f_common, f_spice, atol=tolerance):
        return f_common, h_common, h_spice
    if f_common.shape != f_spice.shape:
        raise ValueError(f"Spectrum bin counts differ after alignment: WDF {f_common.shape}, SPICE {f_spice.shape}")
    if not np.allclose(f_common, f_spice, atol=tolerance):
        h_spice = np.interp(f_common, f_spice, h_spice.real) + 1j * np.interp(f_common, f_spice, h_spice.imag)
    return f_common, h_common, h_spice


def align_polarity(h_wdf: np.ndarray, h_spice: np.ndarray) -> tuple[np.ndarray, float]:
    correlation = np.vdot(h_spice, h_wdf)
    polarity = 1.0 if correlation.real >= 0.0 else -1.0
    return h_wdf * polarity, polarity


def _esr_stats(f: np.ndarray, h_wdf: np.ndarray, h_spice: np.ndarray) -> dict[str, float]:
    abs_spice = np.abs(h_spice)
    peak_spice = float(np.max(abs_spice))
    valid = abs_spice > peak_spice * 1e-6
    if not np.any(valid):
        valid = np.ones_like(abs_spice, dtype=bool)
    error = np.abs(h_wdf - h_spice)
    esr = 20.0 * np.log10(np.maximum(error[valid], peak_spice * 1e-15) / abs_spice[valid])
    return {
        "min_esr_db": float(np.min(esr)),
        "mean_esr_db": float(np.mean(esr)),
        "max_esr_db": float(np.max(esr)),
        "median_esr_db": float(np.median(esr)),
        "rms_esr_db": float(np.sqrt(np.mean(esr**2))),
        "n_bins": int(f.size),
        "n_valid_bins": int(np.count_nonzero(valid)),
        "n_ignored_bins": int(np.count_nonzero(~valid)),
    }


@dataclass(frozen=True)
class CircuitMetrics:
    name: str
    bands: list[dict[str, float]]
    warped_bands: list[dict[str, float]]


def compute_circuit_metrics(name: str, f_wdf: np.ndarray, h_wdf: np.ndarray, f_spice: np.ndarray, h_spice: np.ndarray, fs: int, f_min: float, f_max: float, n_bands: int = 10) -> CircuitMetrics:
    f, hw, hs = align_spectra(f_wdf, h_wdf, f_spice, h_spice)
    hw, _ = align_polarity(hw, hs)
    band_mask = (f >= f_min) & (f <= f_max)
    f_band = f[band_mask]
    hw_band = hw[band_mask]
    hs_band = hs[band_mask]

    f_warp = (fs / np.pi) * np.tan(np.pi * f_band / fs)
    warp_valid = (f_warp >= f_spice[0]) & (f_warp <= f_spice[-1])
    hs_warp = np.interp(f_warp, f_spice, h_spice.real) + 1j * np.interp(f_warp, f_spice, h_spice.imag)

    edges = mel_edges(f_min, f_max, n_bands)
    bands: list[dict[str, float]] = []
    warped_bands: list[dict[str, float]] = []
    for index in range(n_bands):
        low = float(edges[index])
        high = float(edges[index + 1])
        mask = (f_band >= low) & (f_band <= high) if index == n_bands - 1 else (f_band >= low) & (f_band < high)
        if not np.any(mask):
            continue
        stats = _esr_stats(f_band[mask], hw_band[mask], hs_band[mask])
        stats.update({"band": float(index), "f_low": low, "f_high": high})
        bands.append(stats)

        warp_mask = mask & warp_valid
        if np.any(warp_mask):
            warped_stats = _esr_stats(f_band[warp_mask], hw_band[warp_mask], hs_warp[warp_mask])
            warped_stats.update({"band": float(index), "f_low": low, "f_high": high})
            warped_bands.append(warped_stats)

    return CircuitMetrics(name=name, bands=bands, warped_bands=warped_bands)


def load_spectrum(runtime_dir: Path, kind: str, name: str) -> tuple[np.ndarray, np.ndarray]:
    data = np.load(runtime_dir / kind / f"{name}.npz")
    return data["frequencies"], data["response"]


def compute_all(runtime_dir: Path, names: list[str], fs: int, f_min: float, f_max: float, n_bands: int = 10) -> list[CircuitMetrics]:
    results: list[CircuitMetrics] = []
    for name in names:
        f_wdf, h_wdf = load_spectrum(runtime_dir, "wdf", name)
        f_spice, h_spice = load_spectrum(runtime_dir, "spice", name)
        results.append(compute_circuit_metrics(name, f_wdf, h_wdf, f_spice, h_spice, fs, f_min, f_max, n_bands))
    return results


def save_metrics(results: list[CircuitMetrics], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([asdict(result) for result in results], indent=2) + "\n")
