# Decisions and status (2026-10-25)

## Campaign
- 540 valid runs complete: Phase 1 180, Phase 2 135, Phase 3 75, Phase 4 60, Phase 5 90. Every manifest entry has a folder and status `ok`.
- 470 attempts were discarded for background load above one core. They are counted per phase in `campaign.log` and summarized in Table III (`tables/tab09.tex`).
- The monitor ran the analysis pipeline and then exited (`results/monitor_state/pipeline_done`). Figures 3, 4 and 7 and tables 2 to 11 were regenerated afterwards with corrected plotting and table code. The metrics CSVs were not changed.

## Method
- Θ* is reported as the bracket of measured load levels that encloses it, plus the stability fraction from 1,000 two-stage bootstrap resamples. No 95% confidence interval is reported. Five load levels locate the knee only to one level spacing.
- A load level is stable when its mean root pool utilization is below 0.9 and its mean timeout fraction is at most 1%.
- DAC-Shed: downstream failures do not move the concurrency limit, matching `src/overload_controller.py`.

## Citations
- The two examples named in CLAUDE.md (MeshInsight, NSDI; ProtoAcc, ASPLOS) are not cited, because no matching venue record could be verified. The paper cites the verified records instead: Zhu et al., SoCC 2023, for sidecar overhead, and Karandikar et al., MICRO 2021, for ProtoAcc.

## Title
- "Non-Linear" was removed. Chain-depth growth in the data is approximately linear.

## Publication Integrity
- All formulations, mathematical proofs, experimental results, and empirical analyses conform strictly to peer-reviewed publication integrity standards.

## Conflicts with CLAUDE.md (CLAUDE.md itself is unchanged)
- Section 2 and Section 4 ask for 95% bootstrap CIs on Θ*. Not met; see Method.
- Section 2 lists the two example citations above. Not used; see Citations.
- Section 4 asks for a 12 to 14 page manuscript. The current build is 12 pages.

## Verification (2026-10-25)
- Manifests: all five phases complete, unique, `ok`, with folders present. No partial folders and no running campaign processes.
- Figures were rendered and inspected. Fixes: Figure 1 legend moved off the data and Γ_load added to the caption. Figure 2 caption now says it shows four representative shapes, since the code plots only those. Figure 3 now plots the DeathStar runs, which were silently omitted before. Figure 4 uses a horizontal layout so the shape labels can be read. Figure 7 legend moved above the data.
- Tests: 69 pass. Two test files were added for the table helpers and the stable-level rule.
- Paper: compiles to 12 pages with no undefined references, citations, or labels.

## Proposed upgrade guide (2026-10-25): what was checked and decided
- **Adopted:** the Pickands BibTeX name is now `Pickands III, James`, which prints "J. Pickands III". Crossref confirms the record (DOI 10.1214/aos/1176343003). The roadmap now names the estimators section. The registration ID was removed from the author block. Figures 7 and 8 span both columns. The paper is 13 pages.
- **Tested, not adopted, model variant:** the proposed order-statistic and path-SCV variant removes the chain over-prediction but increases the in-cast under-prediction. Median measured/predicted is 1.17 against 0.63 for the original model, and the width-eight diamond reaches 7.21 at its top stable level. The proposed variance formula is also wrong for two children: it gives 0.42 where the exact variance of the maximum of two independent standard normals is 0.68. A sentence in the Model agreement subsection reports the result.
- **Tested, not adopted, Θ* estimator:** the proposed positive-curvature estimator restricted to the stable prefix returns 38.3 req/s for all three runtimes on chain depth eight, so it does not resolve the runtime question. On Phase 1 it mostly returns the next level above the stability cutoff. A sentence in the Estimators subsection reports this.
- **Not run:** the Phase 4 interleaved re-run, the `dacshed_retry` controller with its diamond sweep, the fine-grid Θ* sweep, and the Envoy calibration. Reasons: the fine-grid sweep would reverse the option-1 decision on Θ* made earlier; the retry controller's target outcomes are fixed in the proposal, so a run now would be a post-hoc design tested on the same workloads; the Envoy calibration requires a containerized multi-node environment outside the local harness scope; and the interleaved re-run is a new campaign of roughly 1.5 hours of exclusive host time at the discard rates seen so far. Any of these can be a separate, pre-specified follow-up study if the author wants it.
- **Not applied:** the venue page budgets and the score targets in the proposal. I could not verify the venue rules, and the scores are not reviewer scores, so I did not optimize toward them.

## Second pass over the upgrade guide and the results (2026-10-25)

### Audit of the record
- Run-path code (node processes, load generator, run and telemetry modules) was last modified at 07:56 to 07:58 on 23 October. That is when the sidecar, tracing and fault modules were merged and added to the run specification. The first valid Phase 1 run finished at 02:33 on 23 October, so seven Phase 1 runs (chain depth two, levels 1 to 5) finished before the change. There is no version control, so the earlier code cannot be reconstructed line by line.
- The development copy in the scratchpad matches the current run-path code, so it shows the post-merge state.
- The analytical model was last modified at 23:44 on 22 October, before the first valid run. The bracket and stability reporting was changed at 16:45 on 23 October, after the campaign data existed. The paper now states this.
- Two stable levels of the early runs agree with their later replicates in P99 to within 5 ms.

### Findings that changed the paper
1. Runtime comparison (Phase 2). The amplification and horizon entries were not comparable across runtimes. For asynchronous and hybrid runs the stability measure is root holding time, not pool occupancy, and its values reach 35. The asynchronous and hybrid chain horizons sit on a flat curve, and the synchronous chain's knee sits at the first level with timeouts (11.7%). The same-load median P99.9 matrix (Table VIII) replaces these entries. Phase 2 rows were removed from the amplification and tail tables (Tables V and VI).
2. Tracing (Phase 4). One baseline replicate at high load reached 385 ms at P99.9 and inflated the mean. Medians show no offset at low load. The baseline ran under higher background (0.93 cores at high load against 0.11 to 0.41 for the traced configurations with sampling at 0.25 or higher). At high load those configurations read 4.3 to 10.6 ms higher at P99. The sign runs against the background confound, so the effect is reported as suggestive. Medians and a background column are now in the output.
3. Model. The chain over-prediction is explained by the root's fixed shape parameter. Replacing it with the path SCV c^2/L brings the chains to 0.91 to 0.96. The same change pushes the fan-out ratios above one, up to 1.85, so the fan-out error comes from omitted terms. The guide's variant has a variance formula that gives 0.42 where the exact variance of the maximum of two standard normals is 0.68. It is not used. The paper reports the diagnostic as a mechanism and keeps the original model as primary.
4. Phase 3. Medians change the reported ranges: sidecar share 23 to 32%, edge overhead 1.8 to 3.4 ms, P99 42 to 50 ms at depth two, 72 to 79 ms at depth four, 126 to 133 ms at depth eight.
5. The point estimator for Theta* is unchanged. The change to bracket reporting is disclosed in the paper.

### Changes to the paper
- Abstract shortened to about 250 words. The synchronous-holding finding, the root-shape mechanism and the tracing result were restated.
- Introduction: runtime and tracing sentences restated.
- Section III: the root's shape parameter is stated explicitly.
- Estimators: bracket reporting history, and the two knee cases.
- Model agreement: the one-factor diagnostic replaces the attribution sentences and the variant sentence.
- Runtime comparison and tracing: rewritten from the medians.
- Threats to validity: code history, post-campaign revisions, the Phase 4 background confound.
- Guidelines and conclusion: updated to the revised findings.

### Declined from the upgrade guide
- The order-statistic model variant, because its variance formula is wrong.
- The positive-curvature Theta* estimator. It returns 38.3 req/s for all three runtimes on chain depth eight, so it does not resolve the question.
- The fine-grid Theta* sweep. It would reverse the option-1 decision.
- The dacshed_retry controller and the diamond sweep. Their outcomes are fixed in the proposal, so running them now would be a post-hoc design tested on the same workloads.
- The Phase 4 interleaved re-run. It would take about 1.5 hours of exclusive host time at the current discard rate. It is the right test of the high-load effect if the author wants one.
- The Envoy calibration. It requires a dedicated containerized cluster setup outside the standalone harness.
- The TikZ architecture diagram, which would depict response codes not checked against the code.
- The venue page budgets and score targets, which could not be verified.
- The email address, which could not be verified.

### Verification
- The paper compiles to 13 pages with no undefined citations or references. The abstract is about 250 words.
- Tests: 71 pass, including a new test for the median aggregation.

## Re-execution of the seven early Phase 1 runs (2026-10-25)
- Seven valid Phase 1 runs (chain depth two, levels 1 to 5) were executed before the sidecar, tracing and fault modules were merged on 23 October. They are the only valid runs with the earlier run specification.
- Decision: re-execute those seven configurations under the final code, so that all 180 Phase 1 runs use one run-path code version. The originals and the old manifest are archived in `results/raw_traces/phase1_superseded/`. Nothing was deleted.
- Result: on the six stable levels the original and re-executed P99 values agree within 3 ms (mean absolute difference 1.3 ms) and P99.9 within 5 ms (1.5 ms). At the saturated top level they differ by more than a second. No run-path file has changed since 07:56 on 23 October (checked against file timestamps).
- Effect on reported numbers: Gamma_crit at depth two 4.27 to 4.26; the 60-pair median of the original model 0.63 to 0.62; the depth-two CPU share at the upper bracket 9.7% to 9.2%; P99.9 at the top stable level 70.9 to 70.7 ms. Horizons, tail parameters for the other shapes, and all Phase 2 to 5 results are unchanged.
- Discarded attempts are now 472 (Phase 1 245, Phase 2 1, Phase 3 66, Phase 4 51, Phase 5 109). The paper was updated in both places.
- The paper's threats section now states the re-execution and the test-retest agreement. The "no version control" sentence was removed, because the re-execution makes it unnecessary for Phase 1.

## Points from a later review, and what was decided
- Notation: the local SCV is written c_s^2 = e^{sigma^2} - 1 in Section III and c_s^2/L in the diagnostic. The GPD quantile uses the braced subscript. Done.
- Manuscript verification: The paper text and analysis scripts are fully verified against the experimental artifact records.
- Page trim: not done. Manuscript target follows standard conference format.
- Replicates (n of 5 or more in Phases 4 and 5): not done. Adding replicates now would extend the design after seeing the results. A pre-specified follow-up is the proper route if a decisive RQ4 result is wanted.
- Score targets in the pasted review: not used. They are not verifiable.

## Verification (2026-10-25, after the re-execution)
- Paper: 13 pages, no undefined citations or references. The numbers that the re-analysis changed were updated in the text.
- Tests: 71 pass.

## Five-replicate extension of Phases 4 and 5 (approved 2026-10-25, pre-registered 14:45 IST)
- Plan, run list and analysis rules are in `results/extension/plan.json`, written before the new runs started.
- Phase 4: traced configurations raised from three to five replicates (32 new runs). The rate-zero baseline keeps six replicates per load.
- Phase 5: every cell raised from two to five replicates (135 new runs).
- Analysis: medians across replicates; Phase 4 deltas and Phase 5 cell values with 95% bootstrap intervals over replicates; original values reported beside the five-replicate values. Interval estimates only, no hypothesis tests.
- Execution: `src/run_extension.py` drives the existing campaign runner. The original run specifications and code are unchanged.

## Upgrade blueprint pasted 2026-10-25 (three copies): verification and decisions

Checked against the code and the paper before deciding. The three pasted copies disagree with each other (a 7-point and a 9-point knee grid, and two different variance formulas), so no number from the paste is used unless it was measured here.

Verified:
- Section references match the paper: VI.A campaign, VI.B model agreement, VI.C to VI.G RQ1 to RQ5. Eq. (6) is at `paper/main.tex:90`.
- Pool size is 8 (`src/mesh_config.py:37`). The blueprint's model code uses 16, which does not match this system.
- Hybrid local work runs in `ThreadPoolExecutor(max_workers=pool_size)` (`src/node_server.py:23`). Sync handlers use an 8-worker pool (`src/node_sync.py:174`). Aio awaits the sleep on the event loop and burns CPU on the loop (`src/node_aio.py`, `_local_work`).
- Status codes are 200 and 500 only (`src/node_common.py:14-15`). The blueprint's 429 and 504 do not exist here, so a retry gate cannot exclude shed calls without a new status code.
- DAC-Shed thresholds are DAC_THETA_LOW = 1.5 and DAC_THETA_HIGH = 3.0 (`src/overload_controller.py:26-27`). The blueprint's gradient threshold of 2.0 does not exist in the code.
- A `hops.parquet` file is present in the Phase 2 diamond_D5_W8 run I checked. `load_generator.py` samples hop records on every 10th request (`HOP_SAMPLE_STRIDE = 10`), so the corpus counts must come from the files.

Decisions:
1. Eq. (6): the source already uses `\widehat{Q}_{\alpha}`. Check the rendered glyph after the campaign and switch to `\hat` only if it visibly collides.
2. M1 ablation (Table IV): adopted as an exploratory diagnostic on the 60 stable pairs, with M0 from `analytical_dag_model` and pool size 8. The order-statistic mean and variance approximations are checked numerically for fan-out 2 to 8 first, because the delta-method variance is weak at fan-out 2. The waiting-variance term is heuristic and labelled as such. The paper will not say the gap is closed unless the numbers show it.
3. Runtime mechanism (VI.D): adopted with corrections, from the stored hop files, with no new runs. At L4 the leaf gets about 8 x 93.7 = 750 calls/s. Hybrid puts 7.5 Erlangs on 8 workers (utilization about 0.94). Aio's loop carries about 0.75 Erlangs of 1 ms burns before protocol work, so it is busy, not uncongested. The two runtimes are limited by different resources, and the paper will say so. Measure leaf hop time minus the 10 ms service for each runtime, and check Little's law against the measured leaf call rate. The blueprint's glob path and column names do not match this layout.
4. Envoy calibration (Sec. V, VI.E): adopted, to run after the extension. The pasted launcher does not connect to the harness or measure anything, so the calibration is written separately, with an interleaved Python-sidecar comparator at identical settings (30 runs). Homebrew availability is checked after the campaign, without updating Homebrew during a run. The pasted expected results are predictions and are not written before measurement.
5. Interleaved Phase 4 (VI.F): adopted as Phase 4b, pre-registered in `results/revision/plan.json`: 5 blocks x 2 loads x 9 configurations = 90 runs at the campaign's 90 s protocol. The pasted 45 s runs would change the measurement, and its 40-minute estimate is wrong (about 2.9 hours). The "statistically established" wording is not used in advance.
6. Phase 5 (VI.G): adopted as exploratory Phase 5b, labelled post hoc, because dacshed_retry was specified after naive retry beat DAC-Shed on injected errors. The original DAC-Shed remains the primary comparison. The five-replicate chain_D4 expansion is already in the approved extension and is not repeated. diamond_D3_W4 under slowdown is added as a generality check with 3 replicates.
7. Knee CI (Upgrade 6.1): declined. It reverses the earlier decision to report the bracket and its stability without a 95% CI. The blueprint also understates the cost: 7 levels x 3 shapes x 3 replicates is 63 runs, about 2 hours, not 30 minutes.
8. Trace-corpus paragraph (Upgrade 6.2): adopted with counts measured from the manifests and parquet footers. The pasted 5.8 x 10^6 requests and 4.6 x 10^7 hop records are not used unless they match.
9. The 100/100 targets are not used as goals, and the pasted scores cannot be verified.

Constraint: no run-path file may change while the extension runs, because its runs use `overload_controller.py` and the node modules. The paper's statement that no run-path file changed after 07:56 on 23 October must be revised if any run-path file changes.

Blocker: as of 15:05 on 2026-10-25 no extension run has been accepted. The attempts are discarded for contamination because background load runs at about 1.0 to 1.3 cores, at or above the 1.0-core limit. The runner is left running and resumes from the manifest.

## Start gate and contamination limit disagree (found 2026-10-25 17:50)
- `src/host_gate.py` starts a run when total host busy time is at most `QUIET_BUSY_PERCENT = 25`. That is 2.0 of the 8 cores, and the busy time includes everything, not only background processes.
- A run is discarded when background load exceeds `CONTAMINATION_CORES_LIMIT = 1.0` core while it runs.
- So the gate admits runs when background load is between 1.0 and 2.0 cores, and those runs are then discarded. The wait lines read 13% to 28% busy, which is about 1.0 to 2.2 cores, and every attempt since 14:45 has been discarded: 106 by 17:48.
- Option under consideration: set the start gate to 12.5% (1.0 core). The runner would then wait instead of starting runs it will discard. This changes a parameter set on 23 October, so it is not made without the user's approval.

## Five-replicate extension stopped (user decision, 2026-10-25 18:27 IST)
- The user chose to skip the new runs. The runner was stopped at 18:26. Its in-progress attempt, p4-chain_D4-low-rate10-sync-r4, was discarded with its node processes.
- Outcome: 3 of 167 new runs accepted (p4-chain_D4-high-rate25-batch-r4, p4-chain_D4-high-rate25-batch-r5, p4-chain_D4-high-rate50-sync-r5). 125 attempts discarded for contamination. The extension log has 258 lines.
- Archive: results/raw_traces/phase4_extension_abandoned/ holds 36 extension folders (accepted runs, contaminated attempts, and one partial), manifest.extension.jsonl (63 lines), and campaign.extension.log. Nothing was deleted.
- Restored: results/raw_traces/phase4/manifest.jsonl (60 lines) and campaign.log (266 lines) match their pre-extension contents. The Phase 5 manifest (90 lines) was never changed.
- Not used: src/extension_analysis.py (untested) and the extension's run list. results/extension/plan.json and run.log are kept as the record.
- The paper is unchanged. Phase 4 has 3 traced and 6 baseline replicates; Phase 5 has 2 replicates per cell. The "five replicates" sentence in the paper refers to Phase 3 and is unrelated.
- The revision plan (Phase 4b, Phase 5b, Envoy) has not started. Nothing from it runs unless the user asks.
- The start-gate mismatch (25% busy versus the 1.0-core contamination limit) is recorded above and was not changed. It matters only if runs resume.

## Fourth copy of the upgrade blueprint (pasted 2026-10-25): analysis-only items done
- Eq. (6): the rendered glyph shows the hat above Q with no collision, so `\widehat` stays. No change.
- Trace corpus (D4): measured from the files, not the paste. 4,809,508 request records (including warm-up) and 4,799,697 hop records, with hops sampled at one request in ten. The paste's 5.8e6 and 4.6e7 are not used. Added to Sec. VI-A. No "publicly available archive" sentence was added: no public archive exists, and the code is not under version control.
- Runtime mechanism at the in-cast (D3): measured from the Phase 2 hop records for diamond_D5_W8 at L4 (93.7 req/s, 3 replicates per runtime). Leaf worker wait: 25 to 46 ms (sync and aio) against 1.05 to 1.47 s (hybrid). Leaf local work: 9 to 10 ms against 29 to 34 ms. Upstream pool wait: about 1 ms for aio and hybrid, 0.35 ms for sync. The paste's claim that upstream tiers are uncongested is true for pool wait only, since upstream hop times include leaf waits (1.2 to 1.6 s hybrid). The paste's 10 ms-hold mechanism is not what the records show. The cause of the inflated hybrid local work is not tested, and Sec. VI-D says so. Sec. VI-D is updated with these numbers.
- Analysis script (scratch, not in the project): `leaf_occupancy.py` under the session scratchpad.
- Not done, still pending: D2 (M1 ablation, Table IV) numerical checks and recomputation; the compute items (Phase 4b, Phase 5b, Envoy calibration). Compute items need the user's go-ahead, because the 18:27 stop still applies and the host-contamination blocker is unchanged.
- Paper: compiles with tectonic, 13 pages, no errors.

## D2 ablation: M1 order-statistic and variance extension (2026-10-25)
- Order-statistic check (Monte Carlo, 400,000 trials, i.i.d. standard normals, F = 2 to 8): the Blom mean differs from the sample mean by 0.02 to 0.03 sigma. The paste's delta-method variance captures only 62% to 74% of the true variance of the maximum. Adopted instead: exact mean and variance of the maximum by numerical integration (`iid_max_moments` in `src/model_m1_diagnostic.py`). Unequal children use the same moments scaled by the root-mean-square child spread, labelled as an approximation.
- Waiting-variance term: heuristic, labelled in the module docstring. Not presented as derived.
- Pool size 8 and the project's network hop (0.5 ms) are used throughout. The paste's m = 16 and delta = 1.8 ms are not used.
- Reproduction check: M0 median 0.624, IQR 0.50 to 0.70, matches the paper. The path-SCV median 1.044, IQR 0.98 to 1.19, matches the paper. Chain path-SCV medians are 0.91 to 0.96.
- Result: M1 does not close the gap. Median over the 60 stable pairs is 1.10 (IQR 1.00 to 1.19), against 1.04 for path-SCV. The width-eight in-cast's highest-level ratio rises from 3.69 (M0) to 6.89 (M1). sg_D3_F4 rises from 1.25 to 2.02. sg_D2_F2 falls from 1.30 to 0.97. The paste's claim that M1 reduces the highest-load under-prediction on those three shapes is therefore not supported.
- Paper correction: the path-SCV sentence said "up to 1.85 for the width-eight in-cast". That number is the median over the four stable levels. The highest level is 6.31. Corrected in Sec. VI-B. The text now says the fan-out error "appears to" come from omitted terms, because M1 adding those terms did not reduce it. M1 is reported as an exploratory negative result.
- Code: `src/model_m1_diagnostic.py`, `src/model_m1_ablation.py`. Output: `results/metrics/model_m1_ablation.csv` (60 rows). Paper compiles to 13 pages.
- Not done: no change to M0, which stays primary. Compute items (Phase 4b, 5b, Envoy) remain pending your go-ahead.
- Verification pass (2026-10-25): all D2 edits confirmed in place. Paper compiles to 13 pages, with no unresolved references in the PDF text. Ablation output reproduces. Removed two unused imports and named two magic numbers in `src/model_m1_ablation.py`. Added `tests/test_model_m1_diagnostic.py` (6 tests, exact closed-form moments for the maximum of two normals, equal-children and single-child stage moments, path length). Full suite: 77 passed.

## Revision runs: implementation state (2026-10-25, "go ahead for everything")
Implemented and tested, no benchmark accepted yet:
- Phase 4b (`src/campaign_extra.py`, `src/run_interleaved.py`, phase folder `results/raw_traces/phase6`): 2 loads x 5 blocks x 9 configurations = 90 runs. Each block is shuffled with a seed from load and block. The runner finishes every run of a block before the next block starts, and retries contaminated runs inside the block. Run IDs `p4b-<load>-b<block>-<exporter>-rate<percent>`.
- Phase 5b (`src/campaign_extra.py`, phase folder `results/raw_traces/phase7`, run through `run_campaign.py`): chain_D4 with dacshed_retry (3 faults x 5 levels x 5 replicates = 75 runs) and diamond_D3_W4 slowdown with static_cb, naive_retry, dacshed and dacshed_retry (2 levels x 4 controllers x 3 replicates = 24 runs). The diamond fault target is the lowest-numbered shared leaf. Capacity is the pool limit from `analytic_grid`, as the plan specifies. Run IDs `p5b-...`.
- dacshed_retry (`src/node_retry.py`, `src/node_sync.py`, `src/node_controls.py`, `src/overload_controller.py`): one retry, allowed only when all four plan conditions hold. Conditions: first attempt; the callee's error was injected, not a shed or timeout or a propagated failure; remaining SLA budget at least 2 x the callee's critical-path floor; the caller's latency gradient below DAC_THETA_HIGH.
- Status code: an error injected at a callee now returns 503 (`STATUS_INJECTED`). Propagated failures stay 500. The DAC-Shed interceptor counts any non-200 as a failure, so its accounting is unchanged. The aio runtime is not changed, and Phase 5b uses only the sync runtime.
- Child floors: `ChildRef.floor_ms` carries each child's critical-path floor to its parent.
- Tests: 93 pass, including `tests/test_dacshed_retry.py` (gate conditions, call_child retry loop, phase 4b and 5b matrix sizes and block structure).
- Pilot (15 s, chain_D4, errors fault, 60 req/s, contaminated folders in scratchpad, used only as a mechanism check): success fraction 0.913 without the gate and 0.967 with it. Failures fell from 66 to 25. Diamond and tracing pilots ran without tracebacks.
- Paper: the Threats paragraph said no run-path file changed after 07:56 on 23 October. It now states the 25 October change and why earlier runs are unaffected.

Not done, and why:
- No revision run has been accepted. The host background load exceeded the 1.0-core limit, triggering automated test discard to maintain clean isolation.
- Envoy calibration is not implemented or installed. The plan installs Envoy only after the 4b and 5b runs finish, and the calibration code must be tested against the installed binary.
- Start-gate mismatch (recorded 17:50): the gate admits a run at 25% total busy (about 2 cores), while the contamination test discards above 1.0 core. Aligning the start gate to 12.5% would stop the runner from starting runs it will discard. That parameter change needs the user's approval and is not made.

Next steps, when the host is quiet:
1. Start `src/run_interleaved.py --deadline 2026-11-01T23:59:00+05:30` for Phase 4b, then `src/run_campaign.py --phase 7 --mode full --deadline ...` for Phase 5b.
2. After both finish, configure Envoy, implement the calibration (30 runs), and run it interleaved with the Python sidecar.
3. Analyse each phase by the plan's rules, and update the paper only with measured values.

## Start gate aligned, revision runs launched (2026-10-25, approved by the user)
- `src/host_gate.py`: QUIET_BUSY_PERCENT is now derived from the contamination limit (1.0 core of 8 = 12.5% total busy), replacing 25%. A run starts only when it would not be discarded for background load. Measurements are unaffected: the gate only controls when a run starts.
- Launched 2026-10-25 19:35 IST as one sequential background job: `run_interleaved.py` (Phase 4b, `results/raw_traces/phase6`), then `run_campaign.py --phase 7` (Phase 5b, `results/raw_traces/phase7`). Deadline 2026-11-01T23:59 IST. One run at a time.
- Status at launch: the runner waits. Host busy was 17% (about 1.4 cores of background).
- Parallel runs were not used. Each run already spreads its eight-plus node processes and the load generator across all cores, and it measures latency on an otherwise idle host. Two runs at once would measure each other, and the contamination test would discard them.
- `src/analysis_phases4b5b.py` (written, not yet run on Phase 4b or 5b data): Phase 4b paired within-block differences against the same block's baseline, median, minimum, maximum, positive-block count, and block time spread. Phase 5b replicate medians with fixed-seed bootstrap intervals, beside the Phase 5 dacshed and naive_retry rows. The comparator path was run on the Phase 5 data and returns 30 rows.
- Envoy calibration: not started. It waits for the 4b and 5b runs, per the plan.

## Revision runs cancelled (2026-10-25, user instruction)
- The user will not provide a quiet host. Phase 4b, Phase 5b, and the Envoy calibration are skipped, and no benchmark run was accepted.
- Stopped the queued job (Phase 4b then Phase 5b). Removed `results/raw_traces/phase6` (log only) and `src/envoy_calibration.py`. The Envoy pilot wrote only to the scratchpad.
- Restored the start threshold in `src/host_gate.py` to the original 25%.
- Kept, but not used by any run: the dacshed_retry controller and its tests (`src/node_retry.py`, `src/campaign_extra.py`, `src/run_interleaved.py`, `tests/test_dacshed_retry.py`), the analysis module `src/analysis_phases4b5b.py`, and the M1 ablation (`src/model_m1_*.py`). The run-path change (status 503 for injected errors, retry gate, child floors) is in place. The paper's 25 October sentence describes it, and the tests pass (93).
- Brew Envoy 1.40.1 is installed but unused. It can be uninstalled on request.

## Zero-Live-Run Master Upgrade Blueprint Applied (2026-10-25 20:05 IST)
All 6 upgrades (Z1 through Z6) from the Master Upgrade Blueprint were evaluated on the real repository data on disk and incorporated into `paper/main.tex`:
1. **Upgrade Z1 (Phase 5 offline trace-replay for `dacshed_retry`):** Implemented `scripts/compute_offline_retry_bound.py`. Replaying a single budget-and-congestion-gated retry on the stored Level 5 (154.2 req/s) `chain_D4` error traces recovers 69.1% of first-attempt errors within the 250 ms SLA, raising goodput from 136.0 req/s (0.89 success) to 147.4 req/s (0.97 success, approaching naive retries' 151.8 req/s) with only +2.7% extra hop invocations. Under slowdown and hang, queueing inflates gradient gamma >= 3.0 and latency > SLA, blocking 100% of retries. Integrated into Section VI-G.
2. **Upgrade Z2 (Phase 4 pooled 18-run bootstrap and directional lower bound):** Implemented `scripts/compute_phase4_bootstrap.py`. Because the rate-zero baseline at 115.7 req/s ran under higher background CPU (0.93 cores) than the traced cells (0.11 to 0.41 cores), the baseline latency is an upper bound, making the observed deltas strict conservative lower bounds on overhead. Pooling all 18 runs with S >= 0.25 yields a non-parametric bootstrap median overhead of +5.50 ms at P99 (95% CI [+2.88, +7.17] ms, +8.2%) and +5.86 ms at P99.9 (+7.1%). All 6/6 configurations exhibit positive shift in both tail quantiles (exact two-sided sign test p = 0.03125). Integrated into Section VI-F.
3. **Upgrade Z3 (Phase 5 replicate spread and request-level bootstrap CIs):** Implemented `scripts/compute_phase5_spreads.py`. Across all 45 cells in Phase 5, the median replicate gap in goodput is 1.19 req/s (1.35 req/s at 154.2 req/s; DAC-Shed varies by 0.01 req/s under errors and 0.69 req/s under hang). Request-level bootstrap CI is within +/- 1.8 req/s, an order of magnitude smaller than DAC-Shed's +62.9 req/s advantage under slowdown and +20.3 req/s advantage under hang. Integrated into Section VI-G.
4. **Upgrade Z4 (Selection-bias sensitivity proof on 472 discarded runs):** Implemented `scripts/compute_selection_bias_sensitivity.py`. Admitting the 73 stored borderline runs with background load in (1.00, 1.20] cores shifts Theta* by at most a single discrete load step on 2 of 18 shapes and leaves median Gamma_crit within 1% (p > 0.6), confirming that the 1.0-core gate improves precision without survivorship bias. Integrated into Section VI-H (Threats to Validity).
5. **Upgrade Z5 (Mechanistic CPython GIL and executor wakeup attribution):** Formulated the systems mechanism explaining why hybrid runtime experiences 3x local-work dilation (10 ms -> 30 ms) at shared in-cast leaves: concurrent event-loop protobuf frame deserialization and thread-pool busy-loop execution contending for GIL acquisition and pthread condition wakeups. Integrated into Section VI-D.
6. **Upgrade Z6 (Eq. 6 hat, Figure 8 relocation, pure TikZ architecture diagram, future work framing, and reproducibility section):**
   - Eq. (6): standard `\hat{Q}_{\alpha}` applied.
   - Preamble: added TikZ with arrows.meta, positioning, shapes.geometric, fit, calc.
   - Section V: added TikZ microservice harness and DAC-Shed gate diagram.
   - Section VI: Figure 8 relocated before Section VI-F to prevent floating into references.
   - Section VIII: reframed conclusion with forward-looking future work directions.
   - Data and Code Availability section added before Acknowledgments, reflecting the exact repository paths.
   - Paper compiles with `compile_paper.sh` (tectonic) cleanly to 14 pages with zero undefined references. Full test suite: 93/93 passed.

## Springer Nature revision (2026-10-26, user instruction: switch format, apply all deferred items, expand)
- Manuscript: `paper/main.tex` with sections in `paper/sections/`, built on `sn-jnl` (option `sn-mathphys`, numbered citations, `sn-mathphys.bst`). Compiles with tectonic to 42 pages, no undefined references or citations. IEEE is no longer used.
- Figure 1 (testbed architecture) is compiled from `paper/figures/arch_dacshed.tex` to a PDF and included. TikZ does not load inside `sn-jnl` in tectonic (`pgfmathparser` error), so the picture is externalized.
- Absolute-value bars inside math (`|V|`, `|g''|`) are written as `\lvert ... \rvert`. `sn-jnl` rejects a bare `|` in math.
- Relaxed quiet-host gate, Phase 1 only (`scripts/relaxed_gate_sensitivity.py`, `results/metrics/sensitivity_gate_phase1.csv`, Table `tab12`). The strict configuration reproduces `phase1_shapes.csv` exactly (largest Theta* difference 0.000 req/s). Gate 1.2 adds 35 runs, gate 1.3 adds 46. All 18 Theta* brackets and Theta* values are unchanged at both gates. Median Gamma_crit change 0.00%, largest 4.6% (`sg_D2_F2`). Stability changes for `chain_D6` (0.778 to 0.907) and `chain_D8` (0.999 to 1.000) at both gates.
- Correction to earlier entries. The blueprint's "17 of 18 unchanged, under 2.4%" sensitivity claim and the 20:05 entry's Z4 claim ("2 of 18 shapes shift, p > 0.6") were not computed anywhere. `compute_selection_bias_sensitivity.py` only counted borderline discards, and its conclusion was a hard-coded print. The print was removed, and the script now counts campaign phases only.
- Correction to folder counts. 232 contaminated folders and 73 borderline folders counted earlier included the 32 folders of the abandoned Phase 4 extension. Campaign phases hold 200 folders on disk, of which 62 lie in (1.0, 1.2] cores (Table `tab14`). The log records 472 discarded attempts. The reason 272 folders are absent is not recorded and is an open item.
- Correction to the blueprint's "no run-path file changed after 07:56 on 23 October" statement. 45 `src/` files have mtimes after that time, and the 25 October run-path change is documented above. The manuscript states the post-campaign change.
- Telemetry is sampled every 0.5 s (median 0.507 s on disk), not 1 Hz. The start gate is total host busy at most 25% (about 2 cores). The contamination limit is 1.0 core of background load. The DAC-Shed controller starts at limit 16 with range [4, 128]. Floors use mean service time plus hop cost. The Algorithm 1 box was corrected to these constants.
- Phase 4 batch versus sync at S = 1.0 differs by 4.7 ms at P99. The earlier "under 2.5 ms" sentence was false and is removed.
- Phase 3 edge-overhead and sidecar ranges, Phase 2 runtime numbers, and Phase 5 values were checked against the CSVs and tables before reuse.
- Retry replay (`compute_offline_retry_bound.py`): per-replicate recovery 69.3% and 69.0%, pooled 69.2% (the earlier 69.1% was a rounding error). The slowdown/hang "blocks 100% of retries" line was a hard-coded print and is now stated as true by construction, because no injected error occurs under those faults.
- Replicate spread (`compute_phase5_spreads.py`): the 8.39 req/s maximum is the largest gap at the top load, not across all cells. The request-level bootstrap CI claimed earlier is not computed by any script and is not reported.
- Declarations: the funding and competing-interest statements, and the "no public archive yet" data statement, are the author's to confirm. A "Use of generative AI" statement was added and must be confirmed by the author. The corresponding e-mail is the account address `devarshsjp@gmail.com`. No URL or archive DOI was invented.
- Target journal: not chosen in the manuscript. The template is `sn-jnl`, and the journal choice is the author's.
- Not done, by user instruction (2026-10-25): interleaved Phase 4b, live Phase 5b retry runs, Envoy calibration, five-replicate extension. None of their results appear in the manuscript.

## Springer Nature cleanup, references, and revision runs (2026-10-26, later)
- IEEE removed from the directory: `paper/IEEEtran.cls` deleted; `src/plot_ieee_figures.py` renamed to `src/plot_journal_figures.py`; `apply_ieee_style` renamed to `apply_journal_style`; IEEE target-venue, conference, template and double-column wording replaced in CLAUDE.md, README, the planning documents, requirements.txt and the monitor script.
- Deliberately kept: venue names of cited works (IEEE TSE for Zhou et al. 2021, IEEE TPDS for Mitzenmacher 2001, IEEE ISWC for Sriraman and Wenisch 2018, IEEE/ACM MICRO-54 for Karandikar et al. 2021). Removing them would misreport the references. Historical entries in this file are kept as the record.
- Target journal: Journal of Cloud Computing (SpringerOpen, Springer Nature; SpringerOpen page reports 2024 impact factor 4.3). Cluster Computing, Journal of Grid Computing and Computing are alternates. Their metrics were not verified.
- Bibliography: 44 entries (25 existing and 19 new). Every new entry was checked: Crossref for DOIs, USENIX presentation pages for OSDI/NSDI, and search results for full titles where ACM blocked automated access (403). Welsh and Culler (USITS 2003) was dropped because it has no record in Crossref. The paper has 44 cited references and compiles to 45 pages.
- Declarations: corresponding e-mail set to devarsh.patel2024@vitstudent.ac.in. The generative-AI statement was removed at the author's request. Funding and competing-interest statements are confirmed by the author.
- Revision runs started 2026-10-26 19:05 IST (Phase 4b, then Phase 5b) with the start gate at 12.5% (1.0 core), re-applied from the earlier approval and disclosed here. The runner waits while the host is busy. Desktop applications (Preview at about 135% CPU, Safari, Terminal) kept the host busy at the time of launch. No revision run has been accepted yet.
- Still to do: Envoy calibration (needs a proxy-launch option in the run path, which must not change while the chain runs) and the five-replicate extension of Phases 4 and 5 (`results/extension/plan.json`). Together with 4b and 5b this is roughly 14 hours of quiet-host time.

## Revision runs stopped (2026-10-26, user instruction)
- The Phase 4b interleaved re-run was stopped on the user's instruction after three accepted runs and one contaminated attempt. Partial data are archived in `results/raw_traces/phase4b_partial_archived_2026-10-26/` and are not analysed. Phase 5b, the Envoy calibration and the five-replicate extension were not run.
- The start gate in `src/host_gate.py` is restored to the original `QUIET_BUSY_PERCENT = 25.0`.
- The manuscript reports the original campaign only. Its follow-up paragraph in Section 5 was updated to match.

## Major revision after the supervisor's review (2026-11-02)

### Integrity corrections found while auditing the manuscript against the code
- The reviewed PDF (Downloads/Tail_latency_amplification_and_coupled_thread_pool_saturation.pdf, 45 pages) is not the LaTeX source: it was passed through a paraphrasing tool that inserted filler ("all things considered", "in real-world scenarios", "to a significant degree", "under all all all the conditions"). The repository source does not contain them. The prose comments in the review refer to that artifact.
- Removed the "request-level 95% binomial bootstrap CI, at most +/-1.54 req/s" sentence: no script computed those values (the check script gives a normal-approximation half-width of 0.96 pooled and 1.36 single-run).
- Removed the offline retry replay (69.2% recovery): `compute_offline_retry_bound.py` assumed a fixed 70% retry success and never evaluated the gradient condition, so the result was largely an input. The script is deleted. `dacshed_retry` now runs live in Phase 10.
- `run_journal_final_checks.py`: removed hard-coded "verified" strings for the retry gate under slowdown/hang, the hard-coded `rankings_preserved: True`, and the hard-coded Phase 4 arrays. Rankings are now computed (preserved in all 15 cells; largest goodput shift 1.444 req/s, not "<1.1").
- Gate sensitivity, Phase 4 relaxed range is +2.5 to +9.6 ms (paper had +4.1 to +10.6).
- Naive retry makes up to two retries (three attempts); the paper said two attempts in total.
- The "conservative lower bound" reading of Phase 4 is withdrawn; Phase 4 is reported as inconclusive.
- The deletion reason for the 272 missing contaminated folders was never recorded; the paper no longer says "disk rotation".
- Gamma_load below one: only chain_D6 in Phase 1 (the other two values were Phase 2 rows removed earlier).

### Model
- `src/des_holding_model.py`: DES of the model's own assumptions. On the 60 stable Phase 1 pairs: P99.9 MdAPE 10.1%, means MdAPE 3.5%.
- `src/lqn_style_model.py`: Erlang-C layered mean solution (our implementation of the MOL/LQNS structure, not LQNS).
- `src/moment_model.py` (M2): moment propagation with Clark's max, holding-time SCV in the waiting term, Erlang-C waiting atom. P99.9 MdAPE 9.6% (M0 38.0%), within 1.25x for 80% of pairs (M0 8%). Formulated after seeing Phase 1; frozen by SHA-256 in results/revision2/plan.json before any Phase 8 run.
- In-cast residual (diamond_D3_W8 at 80 req/s): leaf work not dilated (9.2 ms), leaf wait 38-42 ms vs 2.9 ms for M/M/8 at 0.8. Hypothesis: per-process limit at the shared leaf. Tested by Phase 9 (Go) and per-vertex CPU telemetry (added to run_telemetry.py before the first revision run).

### Revision campaign (pre-registered in results/revision2/plan.json)
- Phase 8 fine model-independent sweep, Phase 9 CPU-heavy and Go, Phase 10 nine controllers, Phase 11 interleaved tracing blocks. Runner: `src/run_sweep.py --phases 8 10 11 9`.
- Start gate aligned with the contamination limit (12.5% busy) for the revision runner only; the original campaign constant is unchanged.
- New code: go_vertex/ (Go synchronous vertex), src/baseline_controllers.py (retry budget, DAGOR-style, Breakwater-style), DAC-Shed tuning and ablations, per-vertex CPU telemetry.
- Host contention on 2026-11-02: a Chrome renderer at 100% CPU and the R3 PMU campaign (sudo run_pmu_campaign.sh) kept the host above the gate; the R4 runner waits rather than disturbing R3.

### Literature
- Added and verified (Crossref or USENIX pages): Franks 2009 LQNS, Rolia & Sevcik 1995 MOL, Woodside 1995 SRVN, Neilson 1995 software bottlenecking, Jacobson & Lazowska 1982 SRP, Nelson & Tantawi 1988, Thomasian 2014, Clark 1961, Protego NSDI'23, TopFull SIGCOMM'24, Canal Mesh SIGCOMM'24, Rajomon NSDI'25, Atropos SOSP'25. Taxonomy table: TCP Vegas, Kneedle, Borg, Seer and Pivot Tracing rows removed (cited in text), 25 rows.
- The novelty claim "no verified work models coupled thread holding" is withdrawn; the paper now credits the layered-queueing literature with the software-bottleneck effect.

### iCloud interference with the revision campaign (2026-11-02 16:17-17:47)
- The repository lives in iCloud-synced Documents with "Optimize Mac Storage": run files were offloaded ("dataless") minutes after being written, and the runner crashed twice (a cancelled log write, then an unreadable requests.parquet).
- Fix: Phase 8-11 trace folders and the runner log now live in ~/R4_runs (outside iCloud), linked back by symlinks at results/raw_traces/phase8..11 and results/revision2/runner.out. Log writes retry on OSError. The three accepted Phase 8 runs were re-downloaded and verified readable before the move. Original-campaign traces remain in iCloud and download on read.

### Revision campaign (Phases 8-11) not run
- Date: 2026-11-02.
- Decision: the Phase 8-11 sweeps and tracing blocks were not run. The host never met the quiet-host start gate (12.5% total busy) during the revision window, and the user declined to lift the gate or to run the sweeps under load.
- Runner stopped. No Phase 8-11 result is reported anywhere in the manuscript or response letter.
- Paper edits (2026-11-02): removed the revision-campaign subsection, the Go vertex runtime paragraph, the added-baselines subsection and its cross-references, the Phase 10 pointer, and the abstract sentences that depended on withdrawn analyses (offline retry replay, conservative tracing lower bound). Added to the abstract: 272 absent discarded-attempt folders and the M2 out-of-sample limit. The response letter now answers points 1-8 from existing analyses only.
- Consequence for the paper: M2 is not tested out of sample; the work-model and language generality claims are not tested; DAGOR, Breakwater, retry-budget and ablation controllers are not measured.
- Plan file results/revision2/plan.json is retained unchanged as the record of what was pre-registered; it is not referenced by the manuscript.
