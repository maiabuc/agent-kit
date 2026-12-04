---
name: iot
description: Embedded and IoT work - microcontroller or single-board computer projects, sensors, wiring, firmware, on-device AI. Use when hardware, pins, power, sensors, firmware flashing or edge inference is involved.
---
1. Hardware not fixed yet: compare 2–3 boards in a table (board | pros | cons | recommendation) on the criteria that matter for the task (power, connectivity, I/O, compute for on-device AI, cost, ecosystem).
2. State assumptions explicitly: board and revision, pin numbers, logic level (3.3 V vs 5 V), power source and budget, sensor part numbers.
3. Wiring as a table (component pin | board pin | note), with pull-ups, level shifting and common ground called out.
4. Safety first: never exceed pin current or voltage limits; mains voltage → say so and recommend a certified module.
5. Firmware: smallest program that proves the hardware works (blink / read one sensor) before features; give the flash command and the expected serial output.
6. On-device AI: name the model size, quantization and expected latency/memory; mark estimates as unverified until measured.
