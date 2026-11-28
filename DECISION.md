# DECISIONS.md

## 1. Technician visit

The technician should prioritise three stations:

- **S04 Foothills Community Garden:** Inspect and service the rain gauge. The blocked funnel caused a prolonged period of under-recording, followed by a 33.4 mm burst when it was cleaned.
- **S07 Riverbend Farm:** Inspect the replacement anemometer. Wind speed dropped to approximately 31% of the network reference after the equipment change, while wind direction remained consistent.
- **S02 North Mesa School:** Check and calibrate the pressure sensor following the documented board replacement. The pressure readings developed an approximately +7.3 hPa offset.

S05's GPS configuration should also be investigated. Its recorded latitude appears to have been copied from S04, but the correct position cannot be established from the available evidence.

## 2. Least-certain call

The S04 daytime temperature step of approximately +1.4°C after the 15 March fence repaint is uncertain. Although the timing suggests a possible effect from the newly painted white fence, the available evidence does not establish sensor error.

I chose to retain the temperature observations and report the change rather than apply an unsupported correction.

## 3. AI was wrong

During the initial analysis strategy, the AI reported several long sensor flatlines, including S04 wind, S07 humidity, S05 wind and S02 solar radiation.

A subsequent check against the original calibration outputs showed that these runs did not exist. The reported figures could not be reproduced. The AI also incorrectly described a +2.3°C temperature offset at S04.

The analysis was revised using reproducible results. The actual S04 temperature difference was approximately +0.37°C across the full period, with a daytime step of approximately +1.4°C after the fence repaint.

This reinforced the importance of checking AI-generated findings against the underlying data before using them to make scientific decisions.

## 4. Next-year improvement

The monitoring network should introduce a maintenance and calibration record whenever a sensor, logger board or measuring instrument is replaced.

In particular:
- Verify logger clocks against GPS time after battery replacement.
- Calibrate pressure sensors after board replacement.
- Record anemometer model and calibration details after replacement.
- Inspect and clean rain-gauge funnels regularly.
- Verify GPS coordinates against station metadata during installation and maintenance.

These steps would make future data-quality investigations more reliable and reduce the need to infer faults retrospectively.

## 5. By-hand solar calculation for S04 on 20 March 2025

To be completed using S04's coordinates, the specified observation time, solar geometry and the recorded GHI value. The calculation will be shown step by step and compared with the checker’s solar-consistency result.