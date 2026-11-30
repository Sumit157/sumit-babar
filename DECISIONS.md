# DECISIONS.md

## 01 — The visit

I recommend S07 Riverbend Farm. First identify the replacement meter and check its installation, free movement, cable and recorded units. If wind allows, compare it with a trusted handheld meter. Record the result; do not adjust past readings without evidence.

From 26 March 2025 at 15:40 UTC, S07’s wind-speed ratio against nearby stations changed from 1.00 to 0.25 and stayed there. Wind direction continued to agree, and the maintenance log records a different-brand replacement after the old cups cracked. Later S07 wind readings are excluded, but its other readings remain usable.

S02 North Mesa School is second. Pressure rose by 8.1 hPa after an uncalibrated board swap, but a separate copy can be adjusted for this summary. S07 comes first because a visit can guide future wind readings; its old data alone cannot support a safe correction.

## 02 — The least certain call

My least certain decision is to keep S04’s 1.4°C daytime rise after the fence was repainted white on 15 March. The timing and changed surroundings could matter, but the evidence does not show the readings are wrong. Temperature comparisons are context, not proof of a fault.

An independent temperature record spanning the repaint, with S04 beside a trusted reference, would help settle it.

## 03 — Where the AI was wrong

The strategy records four early flatline claims that could not be reproduced and an unsupported S04 temperature offset of +2.3°C. Checks found no six-hour wind or humidity flatline, only 67 S02 night-time sunlight zeros, and an S04 whole-period difference of +0.37°C with a +1.4°C daytime step—not a confirmed offset.


## 04 — Next year

For 500 stations, keep automated checks with clear evidence: time gaps and GPS-confirmed clock changes, impossible values, exact duplicates, stuck readings, GPS/NMEA integrity, and solar and rain checks with context.

Group related flags and rank them by impact and confidence. Prioritise impossible values, long outages and faults backed by maintenance or independent measurements. Do not treat a peer difference alone as an actionable fault; route it and borderline spikes for review, not urgent alerts. Suppress expected night-time sunlight zeros and duplicate alerts.

Never let network comparison alone trigger correction or station-wide exclusion. Require independent support, label uncertain readings for review, track false alarms and missed faults, and periodically check quiet stations and documented thresholds.

## 05 — By hand: S04 solar calculation

For **20 March 2025**, S04 is at **39.754° N, 105.146° W** (`stations.csv`). Use the date, coordinates and a solar-time reference or method to estimate when the Sun is highest, then express it in UTC. Do this yourself, without code or AI.

1. Given coordinates
- Date: 20 March 2025
- Latitude: \(39.754^\circ N\)
- Longitude: \(105.146^\circ W=-105.146^\circ\)
2. Longitude correction

The Earth rotates approximately 15° per hour, so each degree of longitude represents 4 minutes.
\[
105.146\times4 = \underline{\hspace{2cm}}\text{ minutes}
\]


**Approximate UTC time:** ____________________

Use this time to check whether S04’s sunlight readings peak when expected. [Candidate: add handwritten working and result.]
