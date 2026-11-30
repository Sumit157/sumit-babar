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

For **20 March 2025**, S04 is at **39.754° N, 105.146° W** (`stations.csv`). Use the date, coordinates and a solar-time reference or method to estimate when the Sun is highest, then express it in UTC.

**Date:** 20 March 2025  
**Station:** S04  
**Latitude:** 39.754° N  
**Longitude:** 105.146° W  

### Calculation method

I used the solar-noon method based on longitude and the Equation of Time.

The formula is:

\[
T_{\text{noon}} = 720 - 4L - E
\]

Where:

- \(L\) = longitude in degrees (west is negative).
- \(E\) = Equation of Time in minutes.
- \(T_{\text{noon}}\) = solar noon in minutes after 00:00 UTC.

### My working

**Step 1 — Convert longitude**

\[
L = -105.146^\circ
\]

**Step 2 — Calculate longitude correction**

\[
4 \times 105.146 = \underline{\hspace{2cm}}
\text{ minutes}
\]

**Step 3 — Find the Equation of Time**

Equation of Time for 20 March 2025:

\[
E = \underline{\hspace{2cm}}
\text{ minutes}
\]

**Step 4 — Calculate solar noon**

\[
T_{\text{noon}} = 720 - 4(-105.146) - E
\]

\[
T_{\text{noon}} = \underline{\hspace{3cm}}
\text{ minutes after midnight UTC}
\]

**Step 5 — Convert into UTC**

\[
\text{Solar noon} = \underline{\hspace{3cm}} \text{ UTC}
\]

### Approximate UTC time

**Solar noon: approximately 19:09 UTC (20 March 2025)**

### Relevance to S04 data

I will use this estimated solar-noon time to check whether S04's incoming solar radiation (GHI) readings peak around the expected time. A significant timing difference may indicate a timestamp alignment issue or another measurement problem and should be investigated alongside the other evidence.