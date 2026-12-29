"""Regression checks for the signed admission differences in Figure 1."""
import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import figures
import numpy as np


class AdmissionPlotTests(unittest.TestCase):
    def test_signed_intervals(self):
        summary = figures.ROOT / "summary.csv"
        with summary.open(newline="") as stream:
            data = {r["case"]: r for r in csv.DictReader(stream)}
        with figures.plt.rc_context(figures.STYLE):
            fig = figures.plot_admissions(summary)
        self.addCleanup(figures.plt.close, fig)
        ax = fig.axes[0]
        left, right = ax.get_xlim()
        self.assertLess(left, 0)
        self.assertTrue(ax.spines["left"].get_visible())
        self.assertTrue(any(line.is_dashed() and np.all(np.array(line.get_xdata()) == 0)
                            for line in ax.lines))
        self.assertEqual(len(ax.containers), 2)
        for key, bars in zip(("frozen", "dual"), ax.containers):
            points, _, ranges = bars.lines
            segments = ranges[0].get_segments()
            self.assertEqual(len(segments), len(figures.CASES))
            for i, case in enumerate(figures.CASES):
                row = data[case]
                ends = segments[i][:, 0]
                self.assertAlmostEqual(points.get_xdata()[i], float(row[key + "_diff"]))
                np.testing.assert_allclose(ends, [float(row[key + "_lo"]), float(row[key + "_hi"])],
                                           atol=1e-12, rtol=0)
                self.assertLess(left, ends[0])
                self.assertGreater(right, ends[1])

    def test_standalone(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("figures.py", "summary.csv"):
                shutil.copy2(figures.ROOT / name, directory)
            subprocess.run([sys.executable, "figures.py", "--figure", "1",
                            "--output-dir", "plots"], cwd=directory, check=True)
            outputs = {p.name for p in (directory / "plots").iterdir() if p.stat().st_size}
            self.assertEqual(outputs, {"Figure_1.pdf", "Figure_1.png"})


if __name__ == "__main__":
    unittest.main()
