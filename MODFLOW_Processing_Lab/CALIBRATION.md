# Section 5 · Sensitivity analysis and calibration

Use this section to test a conceptual model against head measurements. Start
with one parameter whose influence you can explain. Once you understand the
response, estimate several parameters within ranges you can defend.

## First study

1. Load a supported structured model in **Open model**. On desktop, use the
   project's ORIG_MODEL folder. The original model and its saved results stay
   unchanged. Prepare and successfully run the intended engine in section 3;
   new calibration and sensitivity studies use that saved run as their baseline.
2. Check observed values, time units, datum and locations. Use the original HOB
   definitions or apply the **Head observations** table in **Prepare & run**.
   Open model accepts X, Y, Z, measured_head, weight, name and optional time,
   with a downloadable example. Grid-index CSVs remain supported. Review any
   proposed nearest-layer assignments before accepting them. MF6 OBS requests describe
   simulated output. They cannot provide measured heads.
3. Choose **Sensitivity & calibration** and select a successful section-3 run.
   Its input files and saved solver controls define the baseline; unexecuted
   engine-widget edits do not change it. Review the parameter groups and
   observations. An optional switch applies the current shared measured-head
   table to a new study. Add your reasoning and run step 0. This fresh
   simulation verifies the baseline with the fixed observation set.
4. Use **Sensitivity** to check how each parameter affects the observation
   vector. Use **Manual** to change one parameter, add a comment and rerun.
   Worsening manual steps remain informative and are recorded. Invalid runs
   leave the previous result in place.
5. Under **Automatic**, choose step 0 or a saved step. Select parameters,
   check the initial values and supply bounds. The other parameters retain
   their values at that starting step. Review the search log and best fit.
   **Verify and accept best result** runs the candidate once more and adds a
   step only after verification. The local search can terminate without formal
   convergence. A best trial is eligible if it improved on its starting state.
6. In **Head fit and water budget**, select a step to inspect. For step 10,
   comparisons use steps 0, 9 and 10 even if the optimizer started at step 3.
   The history records the actual starting index. Use the head scatter plot,
   residual maps, individual residuals, parameter changes and final budget.
   The most recent calibration model is also available in section 4. Section 6
   continues to use the original and ordinary saved variants for MODPATH.

The review package includes two ready-to-load model ZIPs and worked checks
in the examples folder. The Streamlit distribution uses the same calculations.

## What changes in each model

| Input | Treatment |
|---|---|
| MODFLOW-NWT or MODFLOW-2005 with PVAL | The name file identifies the actual linked file. Verified names are matched case-insensitively to UPW, LPF, RCH, RIV, DRN or GHB parameter definitions. The original package links, zones and multipliers remain in the native copy. Only the matching numeric tokens change. Unmatched and ambiguous entries are reported and held fixed. |
| Supported declarations without PVAL | The native copy receives a new PVAL file and an unused unit number. The declared defaults define step 0. An unrelated PVAL file in the same folder is ignored. |
| Ordinary structured inputs and MODFLOW 6 | The audited common-model builder writes explicit arrays and stress-period records. The study retains the engine of the selected successful run. Native parameter definitions stay with that engine. |
| Horizontal and vertical K | In explicit mode HK changes preserve Ky/Kx. Vertical K is independent and appears on multilayer grids. In native mode the original parameter definitions control anisotropy. |
| Storage | Explicit mode includes specific storage for transient cells and specific yield for transient convertible layers. Native multipliers can have different units, including a dimensionless storage coefficient. Inspect the declaration before choosing limits. |
| Recharge and conductance | Explicit mode identifies RCH values and RIV, DRN and GHB conductance values. Reused periods contribute to counts. A negative recharge group keeps its sign or can be set to zero. A native conductance parameter may multiply record-specific factors. |

For explicit fields, each group links all eligible inputs with the same original
value, including disconnected areas, layers or periods. Groups are determined
from the original arrays on every run. Two zones that take the same value
during calibration can separate again later. Original zeros and inactive inputs
remain fixed. K in constant-head cells can influence intercell conductance.
Storage and boundary groups exclude constant-head cells. Recharge selection
uses the input routing before runtime drying.

Each field has up to ten groups. If there are more than ten values, the most
frequent repeated classes covering at least 5% each are adjustable, to a
maximum of ten. Other values stay at their originals. If no such class exists,
one dimensionless multiplier preserves the full nonzero pattern. This grouping
does not establish geological connectivity. Use native zones when units must
be independent despite coincident numeric values.

The existing structured-grid and package audits still apply. Unsupported
adapters, for example DISV/DISU, coupled models, or unsupported MF6 time
series, require a separate workflow. With an eligible MF6 source, the explicit
calibration variant uses the applied head table and saved binary heads.
Independent MF6 OBS output requests are omitted from this variant.

## Objective and interpretation

For simulated value $s_i$ and observed value $o_i$, the reported residual is
$r_i=s_i-o_i$. The objective and root mean square error are

$$
\Phi=\sum_{i=1}^{n}r_i^2,\qquad
\mathrm{RMSE}=\sqrt{\Phi/n}.
$$

Weights are one for every measurement. A densely monitored well therefore
has greater influence than a sparsely monitored well. The objective has units
of length squared. No regularization, weighting by uncertainty, flow targets
or budget penalties are applied. Native HOB output is used for 2005 and NWT.
MF6 and USG use the existing spatial and temporal interpolation of saved
heads. For ITT = 2, the first point is an absolute head. Later points use the
change from that group's first point.

The measurement set stays fixed for a study. A dry, nonfinite or missing target,
failed convergence, incomplete head coverage or missing final listing budget
invalidates a trial. Check the signed percentage discrepancy and each final
inflow and outflow rate in model volume per time. Values in the listing are
rounded. A zero printed discrepancy alone does not establish a good calibration.
Inspect section 4 for other time steps. The selected engine and output
precision can limit the smallest observable parameter response.

## Sensitivity and automatic search

Sensitivity uses a reference run and at most two perturbations per selected
parameter. The default is ±5%. The ranking is

$$
S_j=a_j\sqrt{\frac{1}{n}\sum_i
\left(\frac{\partial s_i}{\partial p_j}\right)^2},
\quad a_j=|p_j|\quad (p_j\ne0).
$$

At zero the interval width supplies the scale. A bound or a failed trial may
require a one-sided difference. Missing derivatives are flagged. The detail
table includes the effect on Φ and the budget discrepancy. Download the
sensitivity tables before changing the setup. These probes are temporary.

Automatic calibration uses bounded Gauss–Newton steps. SciPy solves the
scaled linear least-squares subproblem by BVLS. Feasible finite differences
begin at 1% of the current magnitude, capped at 10% of the interval, with the
interval as the scale at zero. The search can reduce the step by factors of
two down to 1/16. A scaled update tolerance of 10⁻⁶ is used. It also reports
rank deficiency, unresolved responses, failure to improve or exhaustion of
the evaluation allowance. The cap counts failed evaluations and the initial
simulation. Acceptance requires a separate verification run.

The initial suggested limits span one fifth to five times the starting value
for positive parameters, clipped to applicable constraints. At zero, the initial
interval is clipped from [−1, 1]. Replace these limits with independent evidence.
A large sensitivity can coexist with strong correlation. A local fit is no
proof of parameter uniqueness or predictive reliability. PEST is not required.

## Save, resume and reproduce

Each successful calibration step updates the study for the selected flow run.
Single-model projects use `VAR_<ENGINE>/CALIBRATION/<study identity>/`.
With several original models, a new MF-NWT study for `gv86.nam` uses
`VAR_MFNWT/gv86_nwt/CALIBRATION/<study identity>/`. An existing study for
the same baseline keeps its previous location. The folder contains `calibration.yaml`,
one latest accepted simulation, and `steps/step_NNNN/` folders containing the
modified replay script and listing files. Earlier steps keep no bulky model
inputs or binary outputs. The original model and the baseline flow run stay
unchanged. The comment editor can annotate an earlier step without running MODFLOW.

Sensitivity and automatic-search evaluations are retained in `analyses/`, with
an analysis YAML and one script/listing folder per evaluation. Only the most
recent analysis retains its final full evaluation. That evaluation is separate
from the accepted calibration model: an unsuccessful or unaccepted trial must
not become the model used for comparison.

- **Journal · YAML** saves the configuration, full parameter vectors, residuals,
  simulated heads, budgets, comments and accepted optimization histories. Fixed
  measured heads and their source are included. A checksum detects accidental edits.
- **Latest model + scripts** includes the latest accepted model, scripts, listings
  and analysis evidence. **Journal + scripts** omits full model directories.
  Keep the unchanged baseline flow-run folder as well as ORIG_MODEL for replay.
- The desktop app reopens the study for the selected successful run. To resume
  from YAML, select that same unchanged run before uploading the journal. New
  runs have their own identity; the app does not silently rebind an old journal.
  A fresh cloud session does not reconstruct the selected baseline from YAML
  alone. Download the project/baseline files before leaving; the CLI scripts
  can replay saved steps with the unchanged baseline folder on another machine.
- **Replay** verifies the chosen script against the journal, regenerates the
  model from the baseline and appends the regenerated state. The app never
  executes uploaded Python. Inspecting a historical step alone changes nothing.
- Save the current study before choosing **New study**. One active study is kept
  per selected baseline identity. A successful replacement takes its place.
  The YAML size limit remains 32 MiB; model evaluations run sequentially.

To reproduce a step outside Streamlit, extract its archive, install the lab
requirements and use your own paths with a new output directory:

```bash
python steps/step_0001/script.py --lab "/path/MODFLOW_Processing_Lab" --original "/path/VAR_MFNWT/RUN_baseline" --output "/path/rebuilt_step1" --exe "/path/mfnwt"
```

The `--original` argument identifies the unchanged baseline flow-run folder.
`--yaml` can identify a journal stored elsewhere. Omitting `--exe` uses normal
executable discovery. Older source-based journals retain their backend replay
support (`scripts/step_NNNN.py`, with ORIG_MODEL as `--original`); they are not
automatically converted to a new successful-run baseline. Earlier listings
cannot be recreated from YAML alone: historical scripts remain available, and
a verified resumed step creates its own new listing.

## Technical references

- [USGS MODFLOW-NWT parameter value file](https://water.usgs.gov/ogw/modflow-nwt/MODFLOW-NWT-Guide/parameter_value_file.htm)
- [MODFLOW 6 input guide](https://modflow6.readthedocs.io/en/latest/mf6io.html) and [NPF grid data](https://modflow6.readthedocs.io/en/latest/_mf6io/gwf-npf.html)
- [SciPy bounded linear least squares](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.lsq_linear.html)
