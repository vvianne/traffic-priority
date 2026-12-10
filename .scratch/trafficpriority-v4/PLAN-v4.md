# TrafficPriority v4: QoS-aware multipath routing and application QoE

## Goal

v3 proves that the controller can change queue allocations on **one** bottleneck. v4 makes the controller take **routing** decisions and measures success in terms an application user would notice.

Target headline, to be filled only from verified evidence:

> Under congestion, adaptive QoS + rerouting raises median VoIP MOS from **X** (static QoS) to **Y** (95% CI [a, b], n ≥ 10, Mann–Whitney p < 0.05) while best-effort traffic keeps at least its configured minimum rate in ≥ 95% of one-second intervals.

A neutral or negative result is published as faithfully as a positive one.

## Entry criteria (v3 must be closed first)

v4 builds on v3 telemetry, the adaptive decision component, and CI. Do not start v4 issues 05–10 until these v3 issues are resolved with privileged evidence:

- v3 02–07: verified in a privileged Docker run, with a v3 dataset committed.
- v3 08–10: telemetry, adaptive decisions, and runtime queue changes working.
- v3 11: baseline vs static vs adaptive comparison published.
- v3 13: non-privileged CI running on every push.

v4 issues 01–04 and 09 depend only on v3 13 and can start in parallel with the end of v3.

## Scope

In scope:

- Supported controller stack (`os-ken`, Python 3.10+).
- DSCP-based classification, with the port rule kept as a fallback.
- Timestamped VoIP-like and video-like UDP streams with one-way delay, jitter, and loss.
- VoIP MOS from the ITU-T G.107 E-model; deadline-based metrics for video.
- Two-path topology with loop-safe forwarding.
- Telemetry-driven rerouting of best-effort flows, make-before-break, with rollback.
- n ≥ 10 per condition, bootstrap confidence intervals, Mann–Whitney U with Holm correction, Cliff's delta.

Out of scope (candidates for v5 or later):

- ML-based flow classification (planned v5).
- Link-failure recovery and fast failover groups.
- More than two paths, or automatic topology discovery via LLDP.
- Standardized video MOS (ITU-T P.1203 or similar). v4 reports video proxy metrics only and labels them as such.
- Real codecs or RTP stacks. Streams emulate packet size and timing only.

## Design notes

- **Clock.** Mininet hosts are network namespaces on one kernel and share one clock. A sender timestamp in the payload therefore gives true one-way delay without clock synchronization. Document this as a testbed property. It does not hold on real hardware.
- **Measurement floor.** The traffic generator runs in Python, so scheduling noise adds jitter. Every dataset includes an idle-network calibration run, and analysis reports that floor next to measured jitter.
- **Loops.** The current controller learns MAC addresses and floods unknowns. That breaks on a topology with a cycle. v4 uses static ARP on hosts and installs paths proactively from a path table in the YAML configuration. Broadcast, if still needed, is limited to the primary path only.
- **What moves.** Only best-effort flows are rerouted. High-priority, VoIP, and video classes stay on the lower-delay primary path. This keeps the reorder cost on bulk TCP, where it hurts least, and the analysis measures that cost (retransmissions, throughput dip after a move).
- **Statistics without new heavy dependencies.** Bootstrap, Mann–Whitney U (normal approximation with tie correction), Holm correction, and Cliff's delta are each a few dozen lines in the standard library. Unit tests check them against published reference values. Add `scipy` only if this turns out wrong.

## Topology (target)

```
            primary: 5 Mbps, 2 ms
   h1 ─┐   ┌──── s2 ────┐   ┌─ h5 (receiver)
   h2 ─┼─ s1            s4 ─┼─ h6 (receiver)
   h3 ─┤   └──── s3 ────┘   └─ h7 (receiver)
   h4 ─┘   secondary: 3 Mbps, 15 ms
```

Senders: bulk high-priority TCP, bulk best-effort TCP, VoIP stream, video stream. Exact rates, delays, and host roles live in the YAML configuration, not in code.

## Suggested order and estimate (3–4 weeks)

| Week | Issues | Notes |
|---|---|---|
| 1 | 01, 02, 03, 04, 09 | Independent of each other; can run in parallel. |
| 2 | 05, 06 | Topology and multipath telemetry. |
| 3 | 07, 08 | Reroute decisions and runtime application. The hardest part. |
| 4 | 10, 11 | Full matrix run, analysis, publication. |

Dependency graph:

```
QoE track:      v3-13 ─► 01 ─► 02 ─► 03 ─► 04 ─────────────┐
Routing track:  01 + v3-11 ─► 05 ─► 06 (+ v3-08) ─► 07 ─► 08 ─┼─► 10 ─► 11
Stats track:    v3-07 ─► 09 ───────────────────────────────┘
```

---

# 01: Run the controller on a supported stack

**What to build:** The controller, topology, and experiment workflow run on `os-ken` and Python 3.10+ on a supported Ubuntu LTS image, with behavior unchanged from v3.

**Blocked by:** None. Pulled forward on 2026-12-10, ahead of v3 13, because iperf 2.0.13 on Ubuntu 20.04 over-reports receiver bytes and blocks v3 issue 02.

**Status:** in-progress (stack migrated and smoke-tested; regression check pending)

Progress on 2026-12-10:
- Ubuntu 24.04 (pinned by digest), Python 3.12.3, os-ken 5.0.0, Mininet 2.3.0 from apt, OVS 3.3.9, iperf 2.1.9, iproute2 6.1.0. All 69 unit tests pass during the build.
- `osken_manager.py` launches the controller; `run_all.sh` and the experiment runner use it, and CSVs record `controller_version`.
- TCP clients use `-l 8K` because iperf 2.1 rejects `-b` with the 128 KiB default write at 1 Mbps.
- iperf 2.1.9 keeps TCP connections open until the queue drains (13–16 s summaries for `-t 10`), so sender and receiver throughput now sum the per-second (`-i 1`) reports over a fixed `[0, duration]` window.
- Privileged smoke runs (n=1, 10 s, seed 42), TCP and UDP: all 12 runs per protocol are valid for sender and receiver; HTB verified; the analyzer accepts the TCP dataset. Static QoS splits congested TCP 3.83/1.75 Mbps (HP/BE) against 2.41/2.40 without QoS.
- Open: (1) occasional one-second iperf reports carrying about two seconds of data (2 of 60 seconds, up to ~6% over the egress counter); (2) with static QoS under UDP congestion, RTT reaches ~3.6 s and loss stays 0% within the window, which points to very deep queues in the HTB classes.
- Remaining: v3 regression comparison on n ≥ 3.

- [x] The controller imports from `os_ken` and subclasses `app_manager.OSKenApp`; no `ryu` package remains in `requirements.txt` or the Dockerfile.
- [x] A repository-owned launcher replaces `ryu-manager` in `run_all.sh` and `scripts/run_experiments.py`, because os-ken ships no `osken-manager` command: it parses `--ofp-tcp-listen-port` into `os_ken.cfg.CONF` and calls `AppManager.run_apps`. The recorded stack version in results reads `os_ken.__version__` or package metadata instead of `ryu-manager --version`.
- [x] The Docker base image is a supported Ubuntu LTS with Python 3.10 or newer, Mininet, Open vSwitch, and iperf available; Python packages go into a virtual environment with system site packages (Ubuntu 24.04 refuses system-wide `pip install`), and `pip check` and all unit tests pass during the build.
- [ ] Any background loop (v3 telemetry and adaptive control) uses a stop flag and a lock around state shared with event handlers, because os-ken 5 runs on native threads: `hub.kill()` no longer stops a thread and handlers are no longer protected by cooperative scheduling.
- [ ] A short privileged v3 static-QoS run on the new image matches the committed v3 results within their reported variability, or the difference is documented with its cause.
- [ ] README, Dockerfile, CI, and run scripts name the new stack consistently, and the migration is noted in the changelog section of the docs.

# 02: Classify traffic by DSCP with a port fallback

**What to build:** Traffic classes can be matched by DSCP value, as real networks mark them, while the existing TCP/UDP port rules remain available and the default configuration still reproduces v3 behavior.

**Blocked by:** 01: Run the controller on a supported stack.

**Status:** ready-for-agent

- [ ] A traffic class in the YAML can match on `dscp`, on transport port, or on both, and validation rejects invalid DSCP values (outside 0–63), duplicate matches, and ambiguous overlaps.
- [ ] The controller installs OpenFlow 1.3 matches on `ip_dscp` with the correct `eth_type` prerequisite and selects the configured queue.
- [ ] Ingress ports are marked trusted or untrusted in the configuration; DSCP from an untrusted port is ignored and that traffic falls back to port rules or best effort.
- [ ] Default VoIP (EF, 46) and video (AF41, 34) classes are defined, and unit tests cover DSCP matching, fallback order, trust boundaries, and unmarked traffic.

# 03: Generate timestamped VoIP and video streams

**What to build:** A user can start VoIP-like and video-like UDP streams between Mininet hosts and get per-packet one-way delay, jitter, loss, and reordering from saved receiver logs.

**Blocked by:** 02: Classify traffic by DSCP with a port fallback.

**Status:** ready-for-agent

- [ ] One sender/receiver tool carries sequence number, send timestamp, and frame identifier in each payload, and sets DSCP on its socket.
- [ ] A VoIP profile emulates G.711 at 20 ms packetization (172-byte UDP payload, 50 packets per second); a video profile emulates a configurable bitrate and frame rate with frames split into MTU-sized packets.
- [ ] The receiver writes per-packet records and a run summary with packets sent, received, lost, reordered, duplicate, and one-way delay and RFC 3550 interarrival jitter.
- [ ] An idle-network calibration mode records the generator's own timing noise, and unit tests cover sequence gaps, reordering, duplicates, wraparound, truncated logs, and zero-packet runs.

# 04: Compute VoIP MOS and video deadline metrics

**What to build:** Saved stream measurements are turned into an E-model R-factor and MOS for VoIP and deadline-based quality metrics for video, through pure and tested functions.

**Blocked by:** 03: Generate timestamped VoIP and video streams.

**Status:** ready-for-agent

- [ ] VoIP R-factor follows the simplified ITU-T G.107 E-model: delay impairment from effective latency (one-way delay plus jitter-buffer and codec delay) and equipment impairment from packet loss with documented `Ie` and `Bpl` for G.711.
- [ ] R is converted to MOS with the standard G.107 mapping and clamped to the 1.0–4.5 range; the jitter-buffer size and every constant are configurable and recorded with results.
- [ ] Video metrics report the fraction of frames lost or arriving after a configurable playout deadline, and the fraction of one-second windows meeting the target bitrate. They are labeled as proxies, not MOS.
- [ ] Unit tests check R and MOS against reference values (for example R = 93.2 gives MOS ≈ 4.41), the 177.3 ms delay knee, loss impairment curves, and invalid inputs.

# 05: Build a two-path topology with loop-safe forwarding

**What to build:** The testbed offers a primary and a secondary path between sender and receiver switches, and traffic reaches every receiver without broadcast storms or MAC-learning loops.

**Blocked by:** 01: Run the controller on a supported stack; v3 11: Compare baseline, static, and adaptive QoS.

**Status:** ready-for-agent

- [ ] Switches, links, capacities, delays, and named paths are defined in the YAML configuration and validated (unknown nodes, disconnected paths, and paths that do not join ingress to egress are rejected).
- [ ] The controller installs per-class paths proactively from the path table; hosts use static ARP, and any remaining flooding is limited to the primary path.
- [ ] OVS HTB queues are applied on the egress of both paths with their own parent rates, using the v3 QoS lifecycle.
- [ ] A privileged smoke test sends traffic over each path and confirms through port counters that it took the intended path; the single-path v3 topology remains available as a mode.

# 06: Capture telemetry for every path

**What to build:** The v3 runtime monitor reports utilization, queue counters, and per-flow rates for each path, so the controller can see where congestion is and how much room the other path has.

**Blocked by:** 05: Build a two-path topology with loop-safe forwarding; v3 08: Capture live bottleneck and traffic-class telemetry.

**Status:** ready-for-agent

- [ ] Each sample identifies the path, the egress port, utilization against that path's configured capacity, queue counters, and active flows with their current rates.
- [ ] Per-flow rates come from flow-entry byte counters with the same delta, reset, and missing-data handling as v3.
- [ ] Samples are logged with experiment, run, and path identity, and the v3 single-path output format still works.
- [ ] Unit tests cover two-path aggregation, a path with no flows, flows that appear or expire between samples, and a missing secondary path.

# 07: Decide stable reroutes

**What to build:** A pure decision component reads multipath telemetry and recommends which best-effort flows to move between paths, without oscillation and without overloading the destination path.

**Blocked by:** 06: Capture telemetry for every path.

**Status:** ready-for-agent

- [ ] Decisions use EWMA-smoothed utilization with entry and exit thresholds, hysteresis, and a minimum dwell time per flow, reusing the v3 smoothing and timing settings where they apply.
- [ ] Only classes marked reroutable in the configuration are moved; high-priority, VoIP, and video classes stay on their preferred path.
- [ ] A move is suppressed if it would push the destination path above its entry threshold, and the number of moves per interval is capped.
- [ ] Every decision and every suppressed move records inputs, state, reason, and time; unit tests cover threshold boundaries, flapping input, both paths congested, a single flow larger than the spare capacity, and dwell expiry.

# 08: Apply reroutes safely at runtime

**What to build:** The controller carries out reroute decisions without dropping the flow, verifies the switches accepted the change, and returns to a known-good state on failure.

**Blocked by:** 07: Decide stable reroutes.

**Status:** ready-for-agent

- [ ] Moves are make-before-break: rules on downstream switches of the new path are installed and confirmed with an OpenFlow barrier before the ingress rule changes.
- [ ] Old-path rules are removed only after the new path carries the flow, and a failed step rolls back to the previous path and logs the error.
- [ ] Rerouting can be switched off in the configuration, in which case v4 behaves as v3 adaptive QoS on the primary path.
- [ ] Logs and flow-table inspection in a privileged run show each move, its timing, and the flow's throughput and TCP retransmissions before and after the move.

# 09: Add statistical comparison to the analysis

**What to build:** The analysis reports confidence intervals, significance tests, and effect sizes, so claims such as "mode A is better than mode B" carry a measured level of evidence.

**Blocked by:** v3 07: Analyze and plot the extended experiment matrix.

**Status:** ready-for-agent

- [ ] Each metric per condition reports n, median, mean, and a bootstrap 95% confidence interval with a fixed, recorded seed.
- [ ] Pairwise mode comparisons report Mann–Whitney U, a Holm-corrected p-value across the comparison family, and Cliff's delta.
- [ ] Conditions with fewer than the configured minimum runs (default 10) are flagged as underpowered and never reported as significant.
- [ ] Unit tests check every statistic against published reference values, including ties, identical samples, and n = 1.

# 10: Compare all modes under mixed application traffic

**What to build:** A user can run the full v4 matrix with VoIP, video, and bulk traffic together, and decide from saved evidence whether adaptive QoS and rerouting improve application quality without starving best effort.

**Blocked by:** 04: Compute VoIP MOS and video deadline metrics; 08: Apply reroutes safely at runtime; 09: Add statistical comparison to the analysis.

**Status:** ready-for-agent

- [ ] Modes are baseline, static QoS, adaptive QoS, reroute only, and adaptive QoS with rerouting, under the same traffic mix, load levels, windows, and counterbalanced run order, with n ≥ 10 per condition.
- [ ] Results include VoIP MOS, one-way delay, jitter, and loss; video deadline metrics; per-class receiver throughput; path utilization; reroute count; and policy transitions.
- [ ] Best-effort starvation is measured as the fraction of one-second intervals where best effort received less than its configured minimum rate, and is reported for every mode.
- [ ] The headline sentence is generated from the analysis output with its CI, n, and p-value, or replaced by the measured neutral or negative result; runs without privileged evidence are reported as unverified.

# 11: Publish the verified TrafficPriority v4 package

**What to build:** Readers see the v4 result, the architecture, and how to reproduce it at the top of the README, with detail moved to `docs/` and v1–v3 evidence kept intact.

**Blocked by:** 10: Compare all modes under mixed application traffic.

**Status:** ready-for-agent

- [ ] The first screen of the README shows the headline result, one results figure, the architecture diagram, and a one-command reproduction; the rest moves to `docs/`.
- [ ] Documentation separates implemented, unit-validated, privileged-validated, and unverified behavior, and lists testbed limits (shared clock, Python generator noise, emulated codecs, two fixed paths).
- [ ] A final report lists implemented behavior, tests and experiments actually run, verified results, open limitations, and the v5 classification plan.
- [ ] The package verifier checks v4 artifacts and traceability from the headline back to raw run files, and fails on missing, stale, or unverified evidence.

---

## Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Docker Desktop / WSL2 kernel lacks HTB or privileged features | No verified run; v3 already hit an unavailable daemon | Check `sch_htb` and OVS in the first hour of issue 01; fall back to a Linux VM if missing. |
| Python generator timing noise | Inflated jitter, lower MOS | Calibration run (issue 03); report the measurement floor. |
| TCP reorder after a reroute | Throughput dip on moved flows | Move only bulk best effort; measure retransmissions (issue 08). |
| Secondary path too slow to help | Rerouting shows no gain | Choose capacities in config so spare capacity exists at high load; report honestly if not. |
| n ≥ 10 × 5 modes × load levels takes too long | Matrix not finished | Estimate run time before issue 10; cut load levels before cutting n. |
| `os-ken` API differences from Ryu | Controller regressions | Do issue 01 first, behind CI, with a v3 regression run. Checked on 2026-12-10: os-ken 5.0.0 (Python ≥ 3.10) runs the current controller after renaming the imports and `RyuApp` to `OSKenApp`; a fake OpenFlow 1.3 switch got the table-miss rule and a TCP/5001 flow at priority 100 with `SET_QUEUE 1`. There is no `osken-manager` command, and eventlet has been replaced by native threads. Not yet tested with Mininet/OVS. |
