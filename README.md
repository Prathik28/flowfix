# flowfix

Says why a [LibreLane](https://github.com/librelane/librelane) run (Verilog to
chip layout) failed, proposes a fix for some config mistakes, and confirms the
fix by running the flow again.

It also catches runs that **exit successfully although timing was never
checked**: with a wrong `CLOCK_PORT`, the flow finishes with exit code 0 and
`flowfix` reports `unsafe_pass`.

This is an early, small tool. Read [Results](#results) before relying on it.

## Check a finished run

A flow can exit successfully and still be wrong. `check` reads an existing run
directory (no Docker needed) and says whether to trust it:

    python3 -m flowfix check <design_dir>/runs/<tag>

It fails a run when:
- setup or hold timing is missed at **any** corner (by default LibreLane only
  stops for setup violations at the typical corner),
- timing was never checked, registers have no clock, or a constraint names a
  port that does not exist,
- DRC or LVS errors remain, or there is no result for them,
- the run did not finish.

It warns about lint messages that usually mean a real bug (out-of-range select,
undeclared or undriven signal, multiple drivers, latch, combinational loop),
unconstrained endpoints, slew, capacitance and fanout violations, more than one
clock (crossings are not checked), and checks that were
turned off. KLayout DRC turned off is only a note when Magic DRC still ran, as
in the Tiny Tapeout default. `--strict` makes warnings fail, `--json` gives
machine output.

A pass means only that these checks found nothing. It does not replace
simulation or signoff. Tried with LibreLane 3.1.1 on tiny designs and 3.0.14 on
Tiny Tapeout builds.

### How often does a green build miss timing?

On 2026-12-28 `check` was run on 588 passed GF180 Tiny Tapeout shuttle entries
(shuttles ttgf26c to ttgf26g) whose build logs were still downloadable:

- **215 (36.6%) miss setup timing at the slow corner**, 40 of them by more than
  10 ns. All pass at the typical corner, the only one Tiny Tapeout checks.
- 3 were never timed.

"Miss" means against the clock period in each project's build config. Compared
with the clock the author claims in `info.yaml`, those 215 split into:

| | Entries |
|---|---|
| Still miss at the claimed clock | 67 |
| Would meet the claimed clock (the build config is stricter) | at most 95 |
| Claim no clock | 53 |

The 95 is an upper bound, because the estimate does not rescale pin delays
exactly. Per-entry figures, without names, are in
[study/gf180-slow-corner.csv](study/gf180-slow-corner.csv).

**Delay cells.** 90 of the 215 have delay cells (`dly*`) on the worst slow-corner
path. 20 of those were rebuilt with the cells excluded: 16 improved, 7 of them
enough to meet slow-corner timing, and 4 got slightly worse. The 20 were picked
to cover a range, not at random, and slew violations remained in all of them.

This does not mean those chips will fail: they may still work at room
temperature or with a slower clock. 348 other entries could not be checked
(expired logs, analog or custom layouts), and a few designs appear on more than
one shuttle.

### Example: a green build that was never timed

[tt-fifo](https://github.com/ShlomoAbrams/tt-fifo) is a public Tiny Tapeout
design, a dual-clock FIFO. Its
[GitHub build](https://github.com/ShlomoAbrams/tt-fifo/actions/runs/41293560224)
passed. `check` on that build's `GDS_logs` reports:

    FAIL: do not trust this run
      [fail] setup timing was never checked: no paths were timed
      [fail] hold timing was never checked: no paths were timed
      [fail] 176 unclocked register/latch pins
      [warn] 248 maximum slew violations
      [warn] 186 unconstrained endpoints
      [note] second DRC turned off, Magic DRC still ran: RUN_KLAYOUT_DRC

The FIFO is clocked from `uio_in[4]` and `uio_in[5]`, but only `clk` is declared
to the timing tool. This does not show that the design is broken, only that the
build never checked its timing.

## Install

    pip install git+https://github.com/Prathik28/flowfix
    flowfix check runs/wokwi

As a step in a Tiny Tapeout `gds` workflow, after the step that builds:

    - uses: Prathik28/flowfix@main

It reads `runs/wokwi` by default (input `run-dir`). Set `strict: true` to fail on
warnings too.

## Claimed clock and slow paths

If `info.yaml` is two folders above the run directory, as in a Tiny Tapeout
checkout, or is given with `--info`, `check` also compares timing with the
`clock_hz` claimed there. The figure is an estimate: it shifts each corner's
slack by the difference in period, which is not exact for paths to or from pins.

When setup timing is missed, `check` also describes the worst path, including
how much of it is spent in delay cells.

## Compare two runs

    python3 -m flowfix compare <old run dir> <new run dir>

## How it works

1. Reads the run directory and names the failing stage and first real error.
2. Rules propose a fix or give advice.
3. A guard allows only a few settings to change. Loosening the clock, turning
   checks off, or editing constraints or sources is rejected.
4. The change is tried on a copy of the design and the flow is re-run. It counts
   as fixed only if timing is met and checked, with no DRC or LVS errors.
5. Your `config.json` is written only with `--apply` (a backup is kept). A change
   of die size also needs `--accept-tradeoffs`.

## Setup

Needs Python 3 and Docker (on macOS, [colima](https://github.com/abiosoft/colima)
works). Tested with LibreLane 3.1.1 and the gf180mcuD PDK.

    docker pull ghcr.io/librelane/librelane:3.1.1
    docker run --rm -v flowfix-pdk:/pdk ghcr.io/librelane/librelane:3.1.1 \
      ciel enable --pdk-root /pdk --pdk-family gf180mcu \
      -l gf180mcu_fd_pr -l gf180mcu_fd_io -l gf180mcu_fd_sc_mcu7t5v0 \
      18519922fbe66f4bb44388c662ab9bb1daa19f53

## Use

    python3 -m flowfix run cases/wrong-clock-port --tag broken
    python3 -m flowfix check cases/wrong-clock-port/runs/broken
    python3 -m flowfix summarize cases/wrong-clock-port/runs/broken
    python3 -m flowfix fix cases/wrong-clock-port --tag broken
    python3 -m flowfix fix <design_dir> --tag t1 --apply

Only JSON configs, with all sources inside the design directory.

## Optional local model diagnosis

If the rules do not fix a run, `--llm` sends the log excerpts, config and
Verilog to a model running locally under [Ollama](https://ollama.com). Its
changes go through the same guard and re-run check. `--dry-run` prints exactly
what would be sent.

    python3 -m flowfix fix <design_dir> --tag t1 --dry-run
    python3 -m flowfix fix <design_dir> --tag t1 --llm --model qwen2.5:3b

The one model tried, `qwen2.5:3b`, did not fix or usefully advise on any of 5
cases.

## Results

All on tiny designs, on one PDK.

| Set | Result |
|---|---|
| 6 failures in `cases/` (1 real, 5 planted); rules written for them | 4 fixed by re-run, 2 advice only |
| 8 rebuilds of public reports, rules as they were | 0 of the 3 then matching diagnosed |
| 5 later rebuilds, code unchanged | rules diagnosed 0 |

Of 13 rebuilds, 5 show the same symptom as the report, 3 partly and 5 do not.
**The rules do not generalise to failures they were not written for.** Details:
[real/README.md](real/README.md).

## Tests

    python3 -m unittest discover -s tests -t .

The `check` and guard tests run on a fresh clone. Many others read real run directories, which are not committed, and are skipped
without them. Make them with `flowfix run` on each directory in `cases/` and
`real/` (`--tag broken`) and on `examples/mac8` (`--tag fixed`); the `--apply`
tests also need `flowfix fix` to have been run on the cases.

## Related work

Automated repair of open-source flow failures has been published:
Dong et al., [FlowFixer-EDA](https://ieeexplore.ieee.org/document/11683937),
IEEE Access, 2026. `flowfix` is not a new idea and reports no comparison with it.

## License

Apache-2.0.
