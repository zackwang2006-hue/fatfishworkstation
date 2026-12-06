# H14 fixture manufacturing review

Start with `../../requirements/h14-manufacturing.md` (from project root: `requirements/h14-manufacturing.md`). The six H13 nominal CAD assemblies are referenced by SHA, never copied as a modified design.

- `dimensions.json`: six actual coordinate/part maps, datums and explicitly proposed tolerance limits.
- `drawings/`: eight review SVGs. Not manufacturing release drawings by themselves.
- `procurement.json`: official catalog MPN/dimensions vs separate incoming engineering limits.
- `material-and-process-candidates.json`: material references, blank-form gaps and unqualified process choices.
- `correction-and-selection-plan.json`: explicit conditional failures and next-step acceptance.
- `first-article-blank.json` and `.md`: 168 blank measurement rows over six fixtures.
- `build_package.py`: regenerates documentation/calculation files only in H14 paths and verifies unchanged frozen sources. Do not rerun after package freeze; use a new revision.

Calculation and source checks passing do not close the manufacturing gates. No ordering, machining, physical clamping or actual tool test has occurred.
