# R707 raw capture notes

One 5 MP sample from 2.00.24 contained APP7 segments beginning with ASTARTOFBOX002. Concatenate their payloads and skip the 14-byte identifier. The resulting little-endian TIFF contains an uncompressed strip at byte 85,876 in this example. The last 1,968 segments each contain 5,216 payload bytes. The converter reads the TIFF tags and checks both layouts agree.

| Measurement | Result |
| --- | --- |
| Sensor array | 2608 × 1968, one 16-bit word per site |
| Original strip | 10,265,088 bytes |
| Observed codes | 1263–4095 |
| Inferred CFA | RGGB, green correlation 0.9895 |
| JPEG comparison crop | 2592 × 1952 starting at x=4, y=4 |
| Estimated black | 38 after linearization, recorded code 1791 |
| Working white | 4095 after linearization |
| Reference RGB gains | 1.587, 1, 1.188 |

The working inverse response was estimated from the mapping found in 2.00.24. Each repeated output code maps to the rounded middle of the input interval, with interpolation between observed levels. This cannot recover quantization losses or prove the sensor ADC bit depth.

The matrix maps linearized camera triplets to linear sRGB using row vectors. Calibration compared 16 × 16 blocks of the same scene, reserving every fifth block for diagnostics. The effective black point was selected using dark regions of that scene. D65 is the reference white, not a measured illuminant. White balance, exposure and color may differ in other lighting. True dark frames at each ISO and a color target under two controlled illuminants are needed for a general camera profile.

The DNG holds the linearized mosaic. The application uses LibRaw AHD demosaicing before applying the fitted transform. Color and crop may differ between viewers. No claim is made that the original samples are free of camera-side corrections.
