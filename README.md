# Cognitive radio admission and scheduling

**Exact admission with one reservation change in multihop cognitive radio networks**

Md. Zaved Iqubal Ahmed, Nurzaman Ahmed and Nityananda Sarma

This archive contains synthetic data and executable analyses for the manuscript. All measurements come from the supplied C++ implementation. There are no field observations or legacy CPLEX results. Input frames include the complete graph, slot masks and requests. Changes in a schedule can be replayed from an empty frame using the event log.

## Regenerate Figure 1

From the repository root or the extracted S1 directory, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 figures.py --figure 1
```

This reads only [summary.csv](summary.csv) and writes [Figure_1.pdf](Figure_1.pdf) and a 300 dpi PNG. Use `--output-dir plots` to save a separate copy. Running `python3 figures.py` also rebuilds the timing plot from the archived event log.

![Mean admission differences and 95% paired bootstrap intervals for 13 settings](Figure_1.png)

The solid left boundary is at −0.25. The dashed line at zero indicates equal mean admissions. Each point is the mean for joint repair minus its comparator. Horizontal bars show pointwise 95% paired bootstrap intervals across 60 frames per setting. The two-order intervals cross zero for 16 requests, 60% busy and single channel, and touch zero for 16 nodes. The plot preserves the original signed limits.

Run `python3 -m unittest -v test_figures` to check all 26 plotted means and intervals against the CSV and verify that Figure 1 builds with only the plotting script and summary file.

## Reproduction

Run commands from the repository root or the extracted S1 directory. The reference environment used arm64 macOS, Apple M1 Max, 64 GB, Apple Clang 21.0.0, Python 3.14.7, NumPy 2.3.5 and Matplotlib 3.10.7. A C++17 compiler with the GCC or Clang bit-count builtins is required. The default compiler is c++ and can be changed with the CXX environment variable. Keep assertions enabled. The C++ code supports the supplied input format with at most 64 nodes, 64 requests, 16 slots and three channels.

With the packages in requirements.txt available, run

```sh
python3 reproduce.py
```

This creates a new directory named reproduction. To choose a different unused directory, pass its path as the first argument. The script regenerates inputs, compiles and runs the scheduler, repeats the exhaustive and path checks, compares all event fields except time, and regenerates the statistics and figures. It keeps the archived outputs intact. Generator reproducibility can depend on Python version. For a platform-independent comparison using the stored inputs, copy this directory and skip generation in that copy.

To review the archived results without compiling C++, use the following commands in a working copy. The scripts overwrite only their respective summaries, optima or plots.

```sh
python3 validate.py
python3 analyze.py
python3 figures.py
```

The validator requires only standard Python. The analysis requires NumPy. Plotting also requires Matplotlib. Timing data depend on the machine, load and compiler. The exact decisions and non-timing summaries were reproduced in a separate clean run.

## Inputs and programs

- generate.py specifies all parameters, sample counts and seeds. Each replicate uses independent pseudo-random streams for geometry, traffic and availability. Seeds are strings combining stream, node count and replicate. Each zone and channel has its own derived availability stream. The same replicate index deliberately shares random numbers across related scenarios. Do not treat the 780 main frames as independent replicates of one setting.
- instances.txt stores 940 frames. The first row of each frame is setting, replicate, node count N, channels K, slots T and request count M. Next are N lines of neighbor bit mask and coordinates x and y, then T lines of N channel masks, then M source and destination pairs. Bit j is set when neighbor or channel j is available. IDs and times in the files start at zero. Add one to file times to obtain manuscript slot numbers.
- scheduler.cpp implements all seven policies, the candidate filter and its individual-test comparator. Compile with `c++ -std=c++17 -O3 scheduler.cpp -o scheduler` and run `./scheduler` in a working copy containing instances.txt. The program writes events.csv.
- validate.py replays every archived decision, checks feasibility and independently enumerates all simple temporal path alternatives for the 160 tiny frames. It writes tiny_optima.csv. The expected terminal output is in validation.txt.
- analyze.py writes per_frame.csv and summary.csv. Its printed output is recorded as analysis.txt. It resamples whole replicate indices with replacement 10,000 times per setting with NumPy default_rng seed 20261229. Reusing the same draw indices across policy comparisons preserves pairing.
- figures.py reads summary.csv and events.csv to produce the two vector figures. Figure 1 shows per-frame contrasts. Figure 2 shows elapsed time distributions. The figures exclude the tiny validation setting.

## Reading events.csv

An event is indexed by case, rep, policy and i, the arriving request's zero-based index. The policy codes are free (free pairs), iam (degree penalty), switch (fewest channel switches), frozen (fixed reservations), serial (new first), dual (two orders) and exact (joint repair). Each policy starts a new empty schedule per frame.

- prior is the number accepted before the decision. blocked is 1 when the initial route attempt fails. For greedy policies this need not mean the destination is unreachable.
- moved is the earlier ID rescheduled or -1 if none. targets is the decimal bit mask of eligible earlier IDs when a candidate test is made. Read large integers exactly, without floating-point conversion.
- phase is 0 for direct admission or final failure, 1 for new-first success, 2 for old-first success, and 3 for joint-search success. joint counts candidate pairs actually searched jointly. states counts expanded joint states.
- fresh and old encode paths as a sequence of slot.sender.receiver.channel tuples separated by vertical bars. Empty fields mean no such path. A nonempty fresh path is the new admission, and a nonempty old path replaces the entry for moved. All other paths remain unchanged.
- **Exception for frozen with blocked equal to 1.** Repair fields describe an independent hypothetical trial. Never apply its paths. Such an event is always a rejection for the committed Frozen policy. This exception is essential for reproducing the results.
- ns measures the committed policy's decision time in nanoseconds. filter_ns and naive_ns measure the two hypothetical algorithms on Frozen rejections. Zeros outside these trials indicate no timing measurement. The unfiltered comparator tests individual removals and can return on its first successful serial placement. All comparisons exclude file output.

## Tables and checks

The reference setting is base. The 12 alternatives are small, large, dense, light, heavy, clear, busy, iid, sticky, short, long and single. Their parameter values are in CASES in generate.py. The tiny setting is reserved for exhaustive validation. There are 26,400 main requests and 960 tiny requests per policy.

The seven policy columns in per_frame.csv give final counts. The blocked, phase0 through phase3, candidates, survivors, pairTests and paired timing columns concern hypothetical Frozen trials. The repairs, product, delta, later, changed and rerouted fields concern committed Joint repair updates. Delta sums signed finish-time changes, changed sums transmission-set symmetric differences, and rerouted counts changes in the physical path. Summary columns ending in diff, lo and hi refer to Joint repair minus the named policy and the paired percentile interval. The wins and losses columns count strict comparisons.

A successful validation checks 191,520 decisions, 95,916 committed admissions, 11,608 committed or hypothetical repair certificates, 1,920 exhaustive direct or one-change decisions and 1,554 candidate sets. The separate six-request offline maxima sum to 689. The reference totals for Frozen, Two orders and Joint repair are 971, 1,062 and 1,071 respectively. The 3,899 recoverable Frozen rejections across the main settings describe individual opportunities. They cannot be added to the final Frozen admission count.

## Scope

The study assumes a known future availability matrix, centralized planning before the frame begins, interference defined by the neighbor graph, free buffering, no control overhead and one same-size packet per request. A successful test of the current arrival does not establish global optimality of an arrival sequence. The timing measurements cover computational decisions, not radio delivery. OpenAI Codex assisted in developing the algorithm, implementation, synthetic experiments, analysis and documentation.
