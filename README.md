# CrossLedger - code, results, figures

Authors: Kalpesh Popat and Divyakant Meva (Faculty of Computer Applications, Marwadi University, Rajkot, India).
Corresponding author: kapopat@gmail.com

Simulation-only study (no real-device deployment). Python 3.10+, numpy, scipy, matplotlib, python-docx.

1. MotionSense (public): download https://github.com/mmalekzadeh/motion-sense  (A_DeviceMotion_data.zip), extract into crossledger/data/raw/A_DeviceMotion_data/ (folders like dws_1, wlk_7 ...).
2. cd crossledger; python run_experiments.py      # 10 seeds (0-9), writes results/raw_records.json, trajectories.json, alt_accounting.json
3. python analyze.py                               # writes results/summary.json (tests, ablation, sweeps, overhead timings)
4. python make_figures.py                          # writes figures/fig1..fig10 (PNG)
5. paper_build/build.py                            # builds the DOCX; every number in Results is read from results/summary.json

Overhead timings are wall-clock micro-benchmarks and will differ slightly per machine; all other numbers are seed-deterministic.
references/refs_full.json lists the 45 cited references (DOI, venue, ISSN, OA status from OpenAlex; venue found in Scimago's Scopus-source list).

Add a LICENSE of your choice (e.g. MIT for code, CC-BY-4.0 for results/figures) before publishing.
Reference metadata cross-checked against OpenAlex, Crossref and publisher pages (see references/refs_full.json).
