
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


REQUIRED = [
    "timestamp_utc",
    "temp_c",
    "rh_pct",
    "pressure_hpa",
    "wind_kmh",
    "wind_dir_deg",
    "rain_mm",
    "ghi_wm2",
]

OUTPUT_COLUMNS = [
    "station_id",
    "channel",
    "start_utc",
    "end_utc",
    "issue",
    "action",
    "note",
]

# Broad screening limits, not absolute climate-validity limits.
LIMITS = {
    "temp_c": (-60, 70),
    "rh_pct": (0, 100),
    "pressure_hpa": (300, 1100),
    "wind_kmh": (0, 150),
    "wind_dir_deg": (0, 360),
    "rain_mm": (0, None),
    "ghi_wm2": (0, 1600),
}

STUCK_CHANNELS = [
    "temp_c",
    "rh_pct",
    "pressure_hpa",
    "wind_kmh",
]

STUCK_MINUTES = 12 * 60


def fmt_time(value):
    return pd.Timestamp(value).strftime("%Y-%m-%d %H:%M")


def add_flag(flags, station, channel, start, end,
             issue, action, note):

    flags.append({
        "station_id": station,
        "channel": channel,
        "start_utc": fmt_time(start),
        "end_utc": fmt_time(end),
        "issue": issue,
        "action": action,
        "note": note,
    })


def add_period_flags(flags, station, times, mask,
                     channel, issue, action, note):

    times = pd.Series(
        pd.to_datetime(times, errors="coerce")
    ).reset_index(drop=True)

    mask = pd.Series(mask).fillna(False).astype(bool).reset_index(drop=True)

    valid = times.notna() & mask
    positions = np.flatnonzero(valid.to_numpy())

    if not len(positions):
        return

    groups = []
    current = [positions[0]]

    for pos in positions[1:]:
        prev = current[-1]

        adjacent = pos == prev + 1

        time_adjacent = (
            times.iloc[pos] - times.iloc[prev]
        ) == pd.Timedelta(minutes=10)

        if adjacent and time_adjacent:
            current.append(pos)
        else:
            groups.append(current)
            current = [pos]

    groups.append(current)

    for group in groups:
        add_flag(
            flags,
            station,
            channel,
            times.iloc[group[0]],
            times.iloc[group[-1]],
            issue,
            action,
            note,
        )


def check_columns(df, station):

    missing = [
        column for column in REQUIRED
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"{station}: missing required columns: {', '.join(missing)}"
        )


def check_timestamps(df, station, flags,
                     expected_start, expected_end, interval):

    parsed = pd.to_datetime(
        df["timestamp_utc"],
        errors="coerce"
    )

    invalid_positions = np.flatnonzero(parsed.isna().to_numpy())

    for pos in invalid_positions:
        add_flag(
            flags,
            station,
            "timestamp_utc",
            expected_start,
            expected_start,
            "Invalid timestamp",
            "exclude",
            f"Row {pos + 2} has a timestamp that cannot be parsed; "
            "its time position is unknown."
        )

    valid = parsed.dropna()

    if valid.empty:
        return

    # Detect duplicate timestamps.
    duplicate_values = valid.duplicated(keep=False)

    duplicate_unique_times = pd.DatetimeIndex(
        valid[duplicate_values].unique()
    ).sort_values()

    if len(duplicate_unique_times):

        duplicate_counts = valid.value_counts()

        total_extra_rows = int(
            (duplicate_counts - 1).clip(lower=0).sum()
        )

        add_period_flags(
            flags,
            station,
            pd.Series(duplicate_unique_times),
            pd.Series([True] * len(duplicate_unique_times)),
            "timestamp_utc",
            "Duplicate timestamps",
            "exclude",
            f"{total_extra_rows} extra rows occur at repeated "
            "timestamps. Inspect original sensor values before "
            "retaining one record."
        )

    # Detect missing timestamps over the common network period.
    observed = pd.DatetimeIndex(
        valid.unique()
    ).sort_values()

    expected = pd.date_range(
        expected_start,
        expected_end,
        freq=f"{interval}min"
    )

    missing = expected.difference(observed)

    if len(missing):

        missing_series = pd.Series(missing)

        run_start = previous = missing_series.iloc[0]
        run_count = 1

        for ts in missing_series.iloc[1:]:

            if ts - previous == pd.Timedelta(minutes=interval):
                previous = ts
                run_count += 1

            else:
                add_flag(
                    flags,
                    station,
                    "all",
                    run_start,
                    previous,
                    "Missing timestamps",
                    "exclude",
                    f"{run_count} expected records are absent "
                    f"at {interval}-minute intervals."
                )

                run_start = previous = ts
                run_count = 1

        add_flag(
            flags,
            station,
            "all",
            run_start,
            previous,
            "Missing timestamps",
            "exclude",
            f"{run_count} expected records are absent "
            f"at {interval}-minute intervals."
        )


def check_sensor_values(df, station, flags, interval):

    work = df.copy()

    work["_time"] = pd.to_datetime(
        work["timestamp_utc"],
        errors="coerce"
    )

    work = (
        work.dropna(subset=["_time"])
        .sort_values("_time")
        .reset_index(drop=True)
    )

    times = work["_time"]

    for channel in REQUIRED[1:]:

        numeric = pd.to_numeric(
            work[channel],
            errors="coerce"
        )

        missing_or_non_numeric = numeric.isna()

        add_period_flags(
            flags,
            station,
            times,
            missing_or_non_numeric,
            channel,
            "Missing or non-numeric sensor value",
            "exclude",
            "The field is empty or cannot be interpreted as a number."
        )

        lower, upper = LIMITS[channel]

        outside = numeric.notna()

        if lower is not None:
            outside &= numeric < lower

        if upper is not None:
            outside |= (
                numeric.notna() & (numeric > upper)
            )

        add_period_flags(
            flags,
            station,
            times,
            outside,
            channel,
            "Value outside screening limits",
            "exclude",
            f"Value is outside the broad screening range "
            f"{lower} to {upper}; verify against sensor "
            "specifications and local conditions."
        )

    # Detect prolonged identical sensor readings.
    for channel in STUCK_CHANNELS:

        values = pd.to_numeric(
            work[channel],
            errors="coerce"
        )

        run_id = values.ne(values.shift()).cumsum()

        for _, group in work.groupby(run_id):

            vals = pd.to_numeric(
                group[channel],
                errors="coerce"
            )

            if vals.isna().any() or len(group) < 2:
                continue

            ts = group["_time"]

            diffs = ts.diff().dropna()

            if not (
                diffs == pd.Timedelta(minutes=interval)
            ).all():
                continue

            duration = (
                ts.iloc[-1] - ts.iloc[0]
            ) + pd.Timedelta(minutes=interval)

            if duration >= pd.Timedelta(minutes=STUCK_MINUTES):

                add_flag(
                    flags,
                    station,
                    channel,
                    ts.iloc[0],
                    ts.iloc[-1],
                    "Possible stuck sensor",
                    "exclude",
                    f"Exactly repeated readings continued for "
                    f"about {duration}. Check the sensor and logger; "
                    "a naturally stable value is also possible."
                )


def check_gps(gps_file, station, flags):

    if not gps_file.exists():
        return

    invalid = []

    try:
        with gps_file.open(
            "r",
            encoding="utf-8",
            errors="replace"
        ) as file:

            for line in file:

                line = line.strip()

                if not line or "," not in line:
                    continue

                logger_time, sentence = line.split(",", 1)

                ts = pd.to_datetime(
                    logger_time,
                    errors="coerce"
                )

                fields = sentence.split(",")

                if pd.isna(ts) or not fields:
                    continue

                sentence_type = fields[0].split("*")[0]

                bad = False

                # RMC status V means invalid.
                if sentence_type.endswith("RMC") and len(fields) > 2:
                    bad = fields[2].strip() == "V"

                # GGA fix quality 0 means invalid.
                elif sentence_type.endswith("GGA") and len(fields) > 6:
                    bad = fields[6].strip() == "0"

                if bad:
                    invalid.append(ts)

    except OSError as exc:
        print(f"WARNING: could not read {gps_file}: {exc}")
        return

    if invalid:

        add_flag(
            flags,
            station,
            "metadata",
            min(invalid),
            max(invalid),
            "Invalid GPS fix indicators",
            "keep",
            f"{len(invalid)} GPS sentences report an invalid "
            "RMC/GGA fix. This is a clock/location warning, "
            "not proof that weather measurements are wrong."
        )


def load_interval(data_folder):

    metadata = data_folder / "stations.csv"

    if metadata.exists():

        stations = pd.read_csv(metadata)

        if "logger_interval_min" in stations.columns:

            values = pd.to_numeric(
                stations["logger_interval_min"],
                errors="coerce"
            ).dropna()

            if (
                len(values)
                and values.nunique() == 1
                and int(values.iloc[0]) > 0
            ):
                return int(values.iloc[0])

    return 10


def main():

    parser = argparse.ArgumentParser(
        description="Check weather station data quality."
    )

    parser.add_argument(
        "data_folder",
        help="Folder containing data/, gps/ and station metadata."
    )

    args = parser.parse_args()

    data_folder = Path(
        args.data_folder
    ).expanduser().resolve()

    data_dir = data_folder / "data"

    if not data_dir.is_dir():
        parser.error(
            f"Expected a data/ folder inside: {data_folder}"
        )

    station_files = sorted(
        data_dir.glob("*.csv")
    )

    if not station_files:
        parser.error(
            "No station CSV files found in data/."
        )

    # Find the common observation boundaries.
    all_times = []

    for path in station_files:

        try:
            raw = pd.read_csv(
                path,
                usecols=["timestamp_utc"]
            )

            parsed = pd.to_datetime(
                raw["timestamp_utc"],
                errors="coerce"
            ).dropna()

            if not parsed.empty:
                all_times.extend([
                    parsed.min(),
                    parsed.max()
                ])

        except Exception as exc:
            print(
                f"WARNING: could not inspect timestamps "
                f"in {path.name}: {exc}"
            )

    if not all_times:
        parser.error(
            "No valid timestamps found in station files."
        )

    interval = load_interval(data_folder)

    network_start = min(all_times).floor(
        f"{interval}min"
    )

    network_end = max(all_times).ceil(
        f"{interval}min"
    )

    flags = []
    errors = []

    for csv_file in station_files:

        station = csv_file.stem.upper()

        print(f"Checking {station}...")

        try:

            df = pd.read_csv(csv_file)

            check_columns(df, station)

            check_timestamps(
                df,
                station,
                flags,
                network_start,
                network_end,
                interval
            )

            check_sensor_values(
                df,
                station,
                flags,
                interval
            )

            gps_file = (
                data_folder / "gps" / f"{station}.nmea"
            )

            check_gps(
                gps_file,
                station,
                flags
            )

        except Exception as exc:

            errors.append(
                f"{station}: {exc}"
            )

            print(
                f"ERROR: {errors[-1]}"
            )

    result = pd.DataFrame(
        flags,
        columns=OUTPUT_COLUMNS
    )

    if not result.empty:

        result = result.sort_values(
            [
                "station_id",
                "start_utc",
                "channel",
                "issue"
            ],
            kind="stable"
        )

    output_path = Path.cwd() / "flags.csv"

    result.to_csv(
        output_path,
        index=False
    )

    print("\n--------------------------------")
    print("DATA QUALITY CHECK COMPLETED")
    print("--------------------------------")

    print(
        f"Stations discovered: {len(station_files)}"
    )

    print(
        f"Flags generated: {len(result)}"
    )

    print(
        f"Output: {output_path.resolve()}"
    )

    if errors:

        print("Stations with processing errors:")

        for error in errors:
            print(" -", error)

        raise SystemExit(1)


if __name__ == "__main__":
    main()
