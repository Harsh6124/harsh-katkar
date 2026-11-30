# Engineering Decisions

## 1. Technician Visit Decision

I would send a technician to **S05 – first priority**. The humidity channel has 29 readings outside the valid 0–100% range between 7 March and 11 March 2025. This repeated pattern suggests a possible humidity sensor or measurement-system problem. The technician should inspect the humidity sensor, wiring, calibration and logger.

S03 would be the next priority because its temperature channel contains out-of-range readings and a repeated value lasting more than three days.

## 2. Least Certain Flag

The invalid GPS fix indicators are the least certain flags. All eight stations have GPS warnings, but these warnings do not directly prove that the weather measurements are incorrect. They may indicate a GPS reception, clock or location-metadata issue. I would retain the weather measurements while checking the GPS system separately.

## 3. Possible AI Mistakes

Two possible mistakes in the automated checker are:

1. **False exclusion of valid readings:** A reading outside a broad screening limit is flagged for exclusion, but unusual environmental conditions or sensor specifications may explain it. Human verification should happen before permanently removing data.

2. **Incorrect stuck-sensor detection:** A repeated value over a long period may indicate a faulty sensor, but it could also occur under stable environmental conditions. The checker should treat this as a warning requiring further investigation rather than confirmed failure.

## 4. Scaling to 500 Stations

To scale the checker to 500 stations, I would process each station separately and use a common validation pipeline. The screening limits and logger intervals should be configurable using station metadata. Processing should be automated, with errors logged so that one faulty file does not stop the complete process. Results can be saved station-wise and combined into a central flags file and network health summary. Parallel processing can also be introduced to reduce execution time.

## 5. Solar-Noon Calculation for S04 on 20 March 2025

Station S04 has longitude 105.146° W and is located in the Mountain Daylight Time zone (UTC−6) on 20 March 2025.

The central meridian for UTC−6 is 90° W.

Longitude correction:

4 × (−105.146 − (−90)) = −60.584 minutes

The equation of time on 20 March is approximately −7.4 minutes.

Approximate solar noon:

12:00 − (−60.584 − 7.4) minutes ≈ 13:08 MDT.

Therefore, the Sun is expected to reach its highest point at approximately **1:08 PM local daylight time** at S04.