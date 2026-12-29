# Cognitive radio admission and scheduling

**A Reservation Repair Approach to Joint Routing and Channel Allocation in Multihop Cognitive Radio Networks**

Md. Zaved Iqubal Ahmed, Nurzaman Ahmed and Nityananda Sarma

This archive contains synthetic data and executable analyses for the manuscript. The same files are kept in the repository https://github.com/nurzaman7/cognitive-radio-admission. All measurements come from the supplied C++ implementation. There are no field observations. The only results from earlier programs are the recorded schedules of the four fixed cases in Appendix A, which are kept apart from the study. Input frames include the complete graph, slot masks and requests. Changes in a schedule can be replayed from an empty frame using the event log.

## Figure numbering

The manuscript uses Figures 1, 2 and A.1 for the network diagram, the six-node example and the networks of the fixed cases, supplied as TikZ in the LaTeX archive. The two plot IDs below follow the filenames in this archive.

| Paper | Command | Output |
|---|---|---|
| Figure 3, admission gains | `python3 figures.py --figure 1` | Figure_1.pdf and Figure_1.png |
| Figure 4, decision time | `python3 figures.py --figure 2` | Figure_2.pdf |

## Regenerate the admission plot

From the repository root or the extracted S1 directory, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 figures.py --figure 1
```

This reads only [summary.csv](summary.csv) and writes [Figure_1.pdf](Figure_1.pdf) and a 300 dpi PNG. Use `--output-dir plots` to save a separate copy. Running `python3 figures.py` also rebuilds the timing plot from the archived event log.

![Mean admission differences and 95% paired bootstrap intervals for 14 settings](Figure_1.png)

The solid left boundary is at −0.25. The dashed line at zero indicates equal mean admissions. Each point is the mean for Joint repair minus its comparator. Horizontal bars show pointwise 95% paired bootstrap intervals across 200 frames per setting. Against Frozen the interval excludes zero in all 14 settings. Against Two orders the interval goes below zero for Always idle, Persistent activity, 6 slots and Single channel, and its lower end is zero for 60% busy.

Run `python3 -m unittest -v test_figures` to check all 28 plotted means and intervals against the CSV and to verify that the admission plot builds with only the plotting script and the summary file.

## Reproduction

Run commands from the repository root or the extracted S1 directory. The reference environment used arm64 macOS, Apple M1 Max, 64 GB, Apple Clang 21.0.0, Python 3.14.7, NumPy 2.3.5 and Matplotlib 3.10.7. A C++17 compiler with the GCC or Clang bit-count builtins is required. The default compiler is c++ and can be changed with the CXX environment variable. Keep assertions enabled. The C++ code supports the supplied input format with at most 64 nodes, 64 requests, 16 slots and three channels.

With the packages in requirements.txt available, run

```sh
python3 reproduce.py
```

This creates a new directory named reproduction. To choose a different unused directory, pass its path as the first argument. The script regenerates the inputs, compiles and runs the scheduler, repeats both sets of checks, compares all event fields except time, regenerates the statistics and figures, and runs the six-node example and the four fixed cases. It keeps the archived outputs intact. The second checker dominates the running time and uses eight worker processes by default. The whole script took about 16 minutes on the reference machine. Generator reproducibility can depend on the Python version. For a platform-independent comparison using the stored inputs, copy this directory and skip generation in that copy.

To review the archived results without compiling C++, use the following commands in a working copy. The scripts overwrite only their respective summaries, optima or plots.

```sh
python3 validate.py
python3 crosscheck.py
python3 analyze.py
python3 figures.py
```

The two checkers require only standard Python. The analysis requires NumPy. Plotting also requires Matplotlib. Timing data depend on the machine, load and compiler. The decisions and non-timing summaries were reproduced in a second complete run of the scheduler.

## Inputs and programs

- generate.py specifies all parameters, sample counts and seeds. Each replicate uses separate pseudo-random streams for geometry, traffic and availability. Seeds are strings that combine stream, node count and seed index. Each zone and channel has its own derived availability stream. Replicate r of a setting uses seed index 1000 + r. Indices below 1000 were used only for pilot runs, on which the route rule and the form of the serial passes were chosen. No pilot frame is in this archive or in the reported results.
- The same seed index deliberately shares random numbers across related settings. The 2,800 main frames therefore contain only 650 distinct node layouts, and the load settings share request prefixes. Do not treat the main frames as independent replicates of one setting. The static setting uses the same graphs and requests as base and holds the slot-1 channel map for the whole frame.
- instances.txt stores 2,960 frames. The first row of each frame is setting, replicate, node count N, channels K, slots T and request count M. Next are N lines of neighbor bit mask and coordinates x and y, then T lines of N channel masks, then M source and destination pairs. Bit j is set when neighbor or channel j is available. IDs and times in the files start at zero. Add one to file times to obtain manuscript slot numbers.
- scheduler.cpp implements all eight policies, the candidate pass and its comparator that tests each earlier reservation on its own. Compile with `c++ -std=c++17 -O3 scheduler.cpp -o scheduler` and run `./scheduler` in a working copy containing instances.txt. The program writes events.csv.
- validate.py replays every archived decision, checks feasibility and enumerates all simple temporal paths for the 160 tiny frames. It writes tiny_optima.csv. The expected terminal output is in validation.txt.
- crosscheck.py is a second checker that shares no code with the scheduler or with validate.py. It decides the one-change question for frames of any size by a layered search over the positions of two packets. It recomputes every direct-insertion answer for the five policies that plan whole routes, every candidate set by testing each earlier reservation alone, and every decision of Joint repair and of the trials on Frozen. Run `python3 crosscheck.py [workers]`. The expected output is in crosscheck.txt.
- analyze.py writes per_frame.csv and summary.csv. Its printed output is recorded as analysis.txt. It resamples whole replicate indices with replacement 10,000 times per setting with NumPy default_rng seed 20261229. Reusing the same draw indices across policy comparisons preserves pairing.
- figures.py reads summary.csv and events.csv to produce the two vector figures. The first plot shows per-frame contrasts. The second shows elapsed time distributions. The figures exclude the tiny validation setting.
- example_frame.txt is the six-node example of the manuscript in the input format, with nodes a, v, b, r, w and d as IDs 0 to 5. Copy it to instances.txt in an empty directory and run the scheduler there. example_events.csv holds the expected rows without the three time columns. New first and Two orders reject the second request, and Joint repair admits it with phase 3.
- recorded_schedules.csv holds the 236 hops recorded in the earlier study for the four fixed cases of Appendix A, one hop per row. Nodes, slots, channels and flows are numbered from one, as in the paper. ILP is the integer linear program, JRCA the distributed heuristic and STG the adapted space-time graph search.
- fixed_cases.py checks those records under the model of the paper and runs the eight policies on the same graphs and requests with every channel idle, in the recorded order and in other orders. Compile the scheduler first, then run `python3 fixed_cases.py`. The expected output is in fixed_cases.txt.
- fixed_optimum.py computes the largest number of requests that each fixed case can admit. It is the only script that needs OR-Tools, so reproduce.py leaves it out. The expected output is in fixed_optimum.txt.

## Reading events.csv

An event is indexed by case, rep, policy and i, the arriving request's zero-based index. The policy codes are free (Free pairs), iam (Degree penalty), switch (Fewest switches), early (Earliest arrival), frozen (Frozen), serial (New first), dual (Two orders) and exact (Joint repair). Each policy starts a new empty schedule per frame.

- Earliest arrival and Frozen never change a reservation. Earliest arrival takes the route that arrives first. Frozen takes a route with the fewest hops and breaks ties by earliest arrival. The three repair policies use the Frozen rule for direct insertion and inside the serial passes.
- prior is the number accepted before the decision. blocked is 1 when the initial route attempt fails. For the three greedy policies this need not mean the destination is unreachable.
- moved is the earlier ID rescheduled or -1 if none. targets is the decimal bit mask of eligible earlier IDs when a candidate test is made. Read large integers exactly, without floating-point conversion.
- phase is 0 for direct admission or final failure, 1 for new-first success, 2 for old-first success, and 3 for joint-search success. joint counts candidate pairs actually searched jointly. states counts expanded joint states.
- fresh and old encode paths as a sequence of slot.sender.receiver.channel tuples separated by vertical bars. Empty fields mean no such path. A nonempty fresh path is the new admission, and a nonempty old path replaces the entry for moved. All other paths remain unchanged.
- **Exception for frozen with blocked equal to 1.** Repair fields describe a separate trial against the fixed history of Frozen. Never apply its paths. Such an event is always a rejection for the committed Frozen policy. This exception is essential for reproducing the results.
- ns measures the committed policy's decision time in nanoseconds. filter_ns and naive_ns measure the candidate pass and its comparator on Frozen rejections. Zeros outside these trials indicate no timing measurement. The comparator first tests each earlier reservation with its own reachability search and then runs the same passes. All comparisons exclude file output.

## Tables and checks

The reference setting is base. The 13 alternatives are small, large, dense, light, heavy, clear, busy, iid, sticky, static, short, long and single. Their parameter values are in CASES in generate.py. The tiny setting is reserved for exhaustive validation. There are 94,400 main requests and 960 tiny requests per policy, which gives 762,880 events.

The eight policy columns in per_frame.csv give final counts. The blocked, phase0 through phase3, candidates, survivors, pairTests and paired timing columns concern the trials on Frozen rejections. The repairs, product, delta, later, earlier, max_delay, changed and rerouted fields concern committed Joint repair updates. Delta sums signed finish-time changes, changed sums transmission-set symmetric differences, and rerouted counts changes in the physical path. The moved_packets, moved_again and max_moves fields count the packets that Joint repair moved, those moved more than once, and the most moves of one packet. The feasible_alone field counts the requests that could meet the deadline on an empty frame. For each policy, the hops and finish fields sum the hops and the finishing slots of its final schedule.

The delivered and busy_hops fields are nonzero only for the static setting. They replay each final plan against the base frame with the same replicate index, where the channel map keeps changing after slot 1. A packet counts as delivered when every hop of its plan still finds the channel idle at both ends. The replay uses no retransmission and no new planning. Its means are printed in analysis.txt and are not columns of summary.csv.

Summary columns ending in diff, lo and hi refer to Joint repair minus the named policy and the paired percentile interval. The wins and losses columns count strict comparisons. The columns that start with rule compare Frozen with Earliest arrival.

A successful run of validate.py checks 762,880 events, 385,398 committed admissions, 36,766 committed or trial repair certificates, 4,800 exhaustive direct-insertion answers, 1,920 exhaustive one-change decisions and 1,501 candidate sets. The separate six-request offline maxima sum to 674. A successful run of crosscheck.py rechecks 476,800 direct-insertion answers, 206,247 candidate sets and 100,923 one-change decisions, of which 79,879 are rejections, and it reports no disagreement.

The reference totals for Frozen, Two orders and Joint repair are 3,382, 3,640 and 3,661 of 6,400 requests. The 12,399 repairable Frozen rejections across the main settings describe individual opportunities. They cannot be added to the final Frozen admission count.

## Scope

The study assumes a channel map that is known for the whole frame, centralized planning before the frame begins, interference defined by the neighbor graph, free buffering, no control overhead and one same-size packet per request. A successful test of the current arrival does not establish global optimality of an arrival sequence. The archive has no offline optimum for the 32-node and 64-node frames and no reimplementation of a published protocol. The timing measurements cover computational decisions, not radio delivery. OpenAI Codex assisted in developing the algorithm, implementation, synthetic experiments, analysis and documentation. Anthropic Claude assisted in reviewing them, in writing the second checker and in the revisions of 29 December 2026.
