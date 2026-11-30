# DECISIONS.md

## 01 — The visit

I recommend visiting **S07 Riverbend Farm** first. The technician should identify the replacement anemometer and inspect its installation, free movement, cabling and recorded units. If wind conditions allow, they should compare it with a trusted handheld meter. The findings should be documented before making any adjustments. Historical readings should not be changed without supporting evidence.

From 26 March 2025 at 15:40 UTC, S07's wind-speed ratio against nearby stations changed from 1.00 to 0.25 and remained there. Wind direction continued to agree with neighbouring stations. The maintenance log also records a different-brand replacement after the original anemometer cups cracked. Therefore, subsequent S07 wind-speed readings are excluded, while its other channels remain usable.

**S02 North Mesa School** is my second choice. Its pressure readings increased by approximately 8.1 hPa after an uncalibrated board replacement. A separate, provisional correction can be applied for analysis. S07 takes priority because a physical inspection could help establish whether future wind measurements are reliable. The available evidence does not justify an unsupported historical correction.

## 02 — The least certain call

My least certain decision is to keep S04's approximately 1.4 °C daytime temperature rise following the white fence repaint on 15 March.

The timing and changes to the surrounding environment could have influenced the readings. However, the available evidence does not establish that the temperature measurements are faulty. Comparisons with nearby stations provide useful context but are not sufficient proof of a sensor fault.

An independent temperature record covering the repaint period, ideally from a trusted reference sensor placed alongside S04, would help determine whether the change reflects a real local temperature difference or a measurement issue.

## 03 — Where the AI was wrong

The AI initially reported four flatline issues that could not be reproduced from the data and suggested an unsupported +2.3 °C offset for S04.

I checked these claims against the source observations. The checks did not support a six-hour wind or humidity flatline. The 67 S02 night-time sunlight zeros were consistent with darkness rather than a sensor fault. For S04, the whole-period temperature difference was approximately +0.37 °C, while the observed daytime step was approximately +1.4 °C. This did not establish a confirmed temperature offset.

I therefore rejected the unsupported claims and retained only findings that could be supported by the available evidence.

## 04 — Next year

For a network of 500 stations, I would use automated checks with clear evidence requirements. These would cover timestamp gaps, GPS-confirmed clock changes, physically impossible values, exact duplicates, stuck readings, GPS/NMEA integrity, and solar and rainfall behaviour.

Related flags should be grouped and ranked by impact and confidence. Impossible values, long outages and faults supported by maintenance records or independent measurements should receive priority. Differences between neighbouring stations alone should not trigger urgent alerts. Borderline spikes and unusual readings should be routed for review.

The system should suppress expected night-time sunlight zeros and avoid repeatedly generating alerts for the same incident. It should also distinguish channel-level problems from whole-station failures.

Corrections and station-wide exclusions must never be triggered by network comparisons alone. They should require independent supporting evidence. Uncertain readings should be labelled for review, while false alarms and missed faults should be tracked to improve the detection rules over time. Quiet stations and existing thresholds should also be checked periodically.

## 05 — By hand: S04 solar calculation

For **20 March 2025**, S04 is located at **39.754° N, 105.146° W**, according to `stations.csv`.

The approximate solar-noon time can be estimated using longitude and the Equation of Time.

**Date:** 20 March 2025  
**Station:** S04  
**Latitude:** 39.754° N  
**Longitude:** 105.146° W

### Calculation method

I used the solar-noon formula:

\[
T_{\text{noon}} = 720 - 4L - E
\]

Where:

- \(L\) is longitude in degrees, with west represented as negative.
- \(E\) is the Equation of Time in minutes.
- \(T_{\text{noon}}\) is solar noon in minutes after 00:00 UTC.

### Working

**Step 1 — Convert longitude**

\[
L = -105.146^\circ
\]

**Step 2 — Calculate longitude correction**

\[
4 \times 105.146 = 420.584 \text{ minutes}
\]

**Step 3 — Equation of Time**

For 20 March 2025, the approximate Equation of Time is:

\[
E \approx -8.16 \text{ minutes}
\]

**Step 4 — Calculate solar noon**

\[
T_{\text{noon}} = 720 - 4(-105.146) - (-8.16)
\]

\[
T_{\text{noon}} = 720 + 420.584 + 8.16
\]

\[
T_{\text{noon}} = 1148.744 \text{ minutes}
\]

**Step 5 — Convert into UTC**

\[
1148.744 \div 60 = 19.1457 \text{ hours}
\]

This is approximately 19 hours and 9 minutes after midnight UTC.

### Approximate UTC time

**Solar noon: approximately 19:09 UTC on 20 March 2025.**

### Relevance to S04 data

I will use this estimated solar-noon time to check whether S04's incoming solar radiation (GHI) readings peak around the expected time. A significant difference could indicate a timestamp alignment issue or another measurement problem. Any suspected anomaly should be investigated alongside the other available evidence rather than treated as a fault based on timing alone.
