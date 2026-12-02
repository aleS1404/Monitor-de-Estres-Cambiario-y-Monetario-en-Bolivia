"""Une todos los Excel descargados en tablas listas para modelar."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from .parse import key_rows, parse_workbook, source_key_rows

FILE_RE = re.compile(r"Semanal_(\d{4})_(\d{2})\.xlsx$")


def _sorted_files(raw_dir: Path) -> list[Path]:
    items = []
    for p in raw_dir.glob("Semanal_*.xlsx"):
        m = FILE_RE.search(p.name)
        if m:
            items.append(((int(m.group(1)), int(m.group(2))), p))
    return [p for _, p in sorted(items)]


def build_key_tables(monthly: pd.DataFrame, weekly_daily: pd.DataFrame,
                     catalog: pd.DataFrame, out_dir: Path) -> dict[str, Path]:
    """Reconstruye las tablas clave desde los datos largos y el layout validado."""
    rows = key_rows(catalog)
    inv = {row: name for name, row in rows.items()}
    mk = monthly[monthly["row"].isin(inv)].assign(var=lambda d: d["row"].map(inv))
    mk = mk[mk["freq"] == "M"].pivot(index="date", columns="var", values="value").sort_index()
    required = {"rib", "ipc", "depositos_mn", "depositos_me", "tc_oficial"}
    if not required <= set(mk.columns):
        raise ValueError(f"Faltan variables BCB: {sorted(required - set(mk.columns))}")
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"monthly_key": out_dir / "monthly_key.csv"}
    mk.to_csv(paths["monthly_key"])

    if len(weekly_daily):
        parts = []
        for source, part in weekly_daily.groupby("source_file"):
            source_inv = {row: name for name, row in source_key_rows(source).items()}
            selected = part[part["row"].isin(source_inv)].copy()
            selected["var"] = selected["row"].map(source_inv)
            parts.append(selected)
        keyed = pd.concat(parts, ignore_index=True)
        keyed = keyed.sort_values("source_file").drop_duplicates(["freq", "date", "var"], keep="last")
        dk = keyed.pivot(index=["freq", "date"], columns="var", values="value").sort_index()
        paths["daily_key"] = out_dir / "daily_key.csv"
        dk.to_csv(paths["daily_key"])
    return paths


def build(raw_dir: Path, out_dir: Path, keep_vintages: bool = False) -> dict[str, Path]:
    """Genera en out_dir:
      catalog.csv            filas/etiquetas del archivo más reciente
      monthly_long.csv       historia anual+mensual (del archivo MÁS RECIENTE)
      weekly_daily_long.csv  semanas y días de todos los archivos (última versión de cada dato)
      monthly_key.csv        variables clave en formato ancho (fecha x variable)
      daily_key.csv          variables clave diarias/semanales (ancho)
      vintages.csv.gz        (opcional) todas las versiones, para estudiar revisiones
    """
    files = _sorted_files(raw_dir)
    if not files:
        raise FileNotFoundError(f"No hay archivos Semanal_*.xlsx en {raw_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    latest = files[-1]
    long_latest, catalog = parse_workbook(latest)
    key_rows(catalog)  # falla antes de sobrescribir datos si el BCB cambió el layout

    monthly = long_latest[long_latest["freq"].isin(["A", "M"])].copy()

    wd_parts = []
    for p in files:
        try:
            lg, _ = parse_workbook(p) if p != latest else (long_latest, None)
        except Exception as e:  # noqa: BLE001
            print(f"  ! no se pudo leer {p.name}: {e}")
            continue
        wd = lg[lg["freq"].isin(["W", "D"])].copy()
        wd["vintage"] = p.name
        wd_parts.append(wd)
    wd_all = pd.concat(wd_parts, ignore_index=True) if wd_parts else pd.DataFrame()
    if len(wd_all):
        wd_last = (wd_all.sort_values("vintage")
                   .drop_duplicates(["row", "freq", "date"], keep="last")
                   .drop(columns="vintage"))
    else:
        wd_last = wd_all

    prev_path = out_dir / "weekly_daily_long.csv"
    if prev_path.exists() and len(wd_last):      # acumula entre ejecuciones (CI no conserva los Excel crudos)
        prev = pd.read_csv(prev_path, parse_dates=["date"])
        wd_combined = pd.concat([prev, wd_last], ignore_index=True)
        wd_last = (wd_combined
                   .drop_duplicates(["row", "freq", "date"], keep="last")
                   .sort_values(["row", "freq", "date"]).reset_index(drop=True))
    else:
        wd_combined = wd_last

    paths = {}
    catalog.to_csv(paths.setdefault("catalog", out_dir / "catalog.csv"), index=False)
    monthly.to_csv(paths.setdefault("monthly_long", out_dir / "monthly_long.csv"), index=False)
    wd_last.to_csv(paths.setdefault("weekly_daily_long", out_dir / "weekly_daily_long.csv"), index=False)

    paths.update(build_key_tables(monthly, wd_combined, catalog, out_dir))

    if keep_vintages and len(wd_all):
        wd_all.to_csv(paths.setdefault("vintages", out_dir / "vintages.csv.gz"), index=False)

    print(f"Archivos usados: {len(files)} (más reciente: {latest.name})")
    print(f"Mensual: {monthly.date.min().date()} -> {monthly.date.max().date()} | filas weekly/daily: {len(wd_last)}")
    return paths
