Name: Harsh Katkar
Email: 1262252751@mitwpu.edu.in 
Video: https://drive.google.com/file/d/19uWQF5mhHmsAAxLy-hhR1Mo3b-A5rmAS/view?usp=sharing
Run: python checker.py "../ridgeline_data_pack"

# Weather Station Network Health Checker

## Project Overview

This project performs automated data-quality checks on weather station observations. It processes station data and identifies possible issues such as invalid values, repeated sensor readings, duplicate timestamps, missing timestamps and invalid GPS fix indicators.

## Features

- Checks multiple weather stations.
- Identifies missing and duplicate timestamps.
- Detects values outside broad screening limits.
- Identifies possible stuck sensor readings.
- Checks GPS fix indicators.
- Generates a consolidated `flags.csv` file.

## Project Structure

```text
aeron-project/
├── checker.py
├── create_report.py
├── flags.csv
├── report.pdf
├── DECISIONS.md
├── README.md
└── ai_logs/
```

## Requirements

- Python 3
- pandas
- numpy

Install the required packages:

```bash
pip install pandas numpy
```

For report generation:

```bash
pip install reportlab
```

## How to Run

Place the provided dataset folder next to the project folder, then run:

```bash
python checker.py "../ridgeline_data_pack"
```

The checker generates `flags.csv` in the project directory.

Generate the network health report using:

```bash
python create_report.py
```

This generates `report.pdf`.

## Results

The checker processed 8 weather stations and generated 44 quality flags.

The main findings include:
- Humidity screening-limit violations at S05.
- Temperature anomalies and a possible stuck sensor at S03.
- Duplicate and missing timestamps at S06 and S08.
- Invalid GPS fix indicators across all eight stations.

These flags require appropriate review and should not automatically be treated as confirmed sensor failures.

## Limitations

The checker uses broad screening limits and simple repeated-value checks. Some unusual readings may be valid under specific environmental conditions. Manual inspection is recommended before permanently excluding or correcting observations.

## Author

Harsh Katkar
