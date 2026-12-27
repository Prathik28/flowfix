# Failures rebuilt from public reports

Each design is written from scratch after reading the report; no attached file
was downloaded. Run on LibreLane 3.1.1, gf180mcuD. The original reports used
older OpenLane versions and mostly sky130.

| Case | Report | Same symptom? | Note |
|---|---|---|---|
| multiple-drivers | [OpenLane#2106](https://github.com/The-OpenROAD-Project/OpenLane/issues/2106) | yes | multiple conflicting drivers |
| no-latch-inferred | [OpenLane#434](https://github.com/The-OpenROAD-Project/OpenLane/issues/434) | yes | no latch inferred |
| pdn-spacing | [OpenLane#1131](https://github.com/The-OpenROAD-Project/OpenLane/issues/1131) | yes | PDN-0108 spacing below minimum |
| internal-tristate | [OpenLane#636](https://github.com/The-OpenROAD-Project/OpenLane/issues/636) | partly | report is a hang in timing analysis; here synthesis stops on conflicting drivers |
| memory-as-flops | [OpenLane#1514](https://github.com/The-OpenROAD-Project/OpenLane/issues/1514) | no | report is a seven-hour yosys-abc run; here the die overflows |
| too-many-pins | [OpenLane#1000](https://github.com/The-OpenROAD-Project/OpenLane/issues/1000) | yes | fails as GPL-0301 at first; with the default die size it gives PPL-0024, the pin error in the report |
| placement-too-full | [OpenLane#1010](https://github.com/The-OpenROAD-Project/OpenLane/issues/1010) | no | report is DPL-0036; here setup violations |
| tiny-counter | [OpenLane#829](https://github.com/The-OpenROAD-Project/OpenLane/issues/829) | no | report is GPL-0302; here the flow passes |

## Baseline, rules unchanged (2026-12-27)
On the 3 matching cases the rules diagnosed none, and for no-latch-inferred the
summary showed only "Subprocess had a non-zero exit".

too-many-pins was later found to match, so 4 of 8 now match their report.

## After adding rules for these cases (2026-12-27)
Rules written after seeing the cases, so this is not a test on unseen failures.

| Case | Result |
|---|---|
| multiple-drivers, no-latch-inferred, internal-tristate | diagnosed, advice only (RTL) |
| pdn-spacing | not fixed: grid error gone, then setup timing fails by 1.82 ns |
| too-many-pins | not fixed: PPL-0024 remains, no rule enlarges the die |
| memory-as-flops (not a match) | fixed by removing the fixed die size, confirmed by re-run (about 30 min) |

## Unseen cases, code frozen (2026-12-27)
The rules were not changed for or during this run.

| Case | Report | Same symptom? | Note | flowfix |
|---|---|---|---|---|
| out-of-range-select | [report](https://github.com/The-OpenROAD-Project/OpenLane/issues/2094) | yes | out-of-range warnings and the flow carries on | reported "passed", warnings missed |
| undriven-clock | [report](https://github.com/The-OpenROAD-Project/OpenLane/issues/2083) | partly | report passes silently; LibreLane 3.1.1 stops in synthesis | generic "non-zero exit", no rule |
| tiny-combinational | [report](https://github.com/The-OpenROAD-Project/OpenLane/issues/2053) | partly | report is PDN-0175; here PDN-0185, same missing clock port | error shown; rule gave clock advice only, not the grid cause |
| include-dir | [report](https://github.com/librelane/librelane/issues/615) | no | include works; fails later with DPL-0038 on a tiny design | error shown, no rule |
| routing-congestion | [report](https://github.com/The-OpenROAD-Project/OpenLane/issues/2130) | no | report is GRT-0118; here ODB-0137 from the layer limit | error shown; rule offered an unrelated density change |

The rules diagnosed none of the 5. Totals over 13 rebuilds: 5 match, 3 partly, 5 do not.

## Local model: Ollama qwen2.5:3b on the 5 unseen cases (2026-12-27)
Prompt written before this run. Judged by hand, one run each; answers vary between runs.

| Case | Cause | Advice |
|---|---|---|
| out-of-range-select | wrong (blames site definitions) | wrong |
| undriven-clock | partly (names the undriven signal) | wrong |
| tiny-combinational | partly (mentions the grid width) | wrong |
| include-dir | restates the error | wrong |
| routing-congestion | partly (names the layer conflict) | wrong; proposed an invented key, rejected by the guard |

No case was fixed. The first pass could not read one reply because a string value
was unquoted; the parser now accepts that.
