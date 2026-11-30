# DECISIONS.md

## 01 — The visit

I recommend S07 Riverbend Farm. First identify the replacement wind meter and check its installation, free movement, cable and recorded units. If wind allows, compare it with a trusted handheld meter and record the result. Do not change past readings without evidence.

From 26 March 2025 at 15:40 UTC, S07’s wind-speed ratio against nearby stations changed from 1.00 to 0.25 and stayed there; wind direction continued to agree. The maintenance log records a different-brand replacement after the cups cracked. S02 North Mesa School is second: its pressure rose 8.1 hPa after an uncalibrated board swap, but a provisional adjustment can be made in a separate analysis copy. S07 comes first because a visit can guide future wind readings; its historical scale cannot safely be corrected from the old series alone.

## 02 — The least certain call

My least certain decision is to keep S04’s +1.4°C daytime temperature rise after the white fence was repainted on 15 March. The timing and changed surroundings could have affected the sensor. However, there is no independent evidence that the readings are faulty, and a difference from nearby stations alone is not proof. An independent temperature record spanning the repaint, with a trusted reference beside S04, would best settle the question.

## 03 — Where the AI was wrong

An early AI strategy listed: “S04 wind 779, S07 RH 440, S05 wind 435, S02 ghi 745” as long flatlines, and described “S04 ≈+2.3 °C whole pack (flag)”. I checked these claims against the observations. No six-hour wind or humidity flatline existed; S02’s 67 zero-sunlight readings were at night. S04’s whole-period difference was about +0.37°C, with a +1.4°C daytime step—not a confirmed offset. I rejected the unsupported claims and kept only findings supported by evidence. These quotations are from the initial strategy recorded in the OpenCode transcript.

## 04 — Next year

For 500 stations, automate checks with strong evidence: timestamp gaps and GPS-confirmed clock changes, impossible values, exact duplicates, clear stuck readings, GPS/message integrity, and contextual solar and rain checks.

Group related flags and rank them by impact and confidence. Prioritise impossible values, long outages and faults supported by maintenance records or independent measurements. Suppress expected night-time sunlight zeros and duplicate alerts. A peer difference alone should not create an urgent fault; send borderline spikes and weaker comparisons to a review queue.

Never automatically correct readings or exclude a whole station based only on comparison with neighbours. Require independent evidence for corrections, retain uncertainty labels, track false alarms and missed faults, and audit a sample of quiet stations to improve thresholds.

## 05 — By hand: S04 solar calculation

On 20 March 2025, S04 is at **39.754° N, 105.146° W** (`stations.csv`). Solar noon in UTC minutes after midnight is `720 − 4 × longitude − Equation of Time`, with west longitude negative. For this date, the Equation of Time is approximately −8.16 minutes:

`720 − 4(−105.146) − (−8.16) = 1,148.744 minutes`

`1,148.744 ÷ 60 = 19.1457 hours`, or about **19:09 UTC**. This gives an expected time to compare with S04’s sunlight peak; timing alone does not prove a sensor fault.
