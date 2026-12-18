# Contributing to takeover-sim

Contributions are welcome—new scenarios, kernel refinements, diplomatic mechanics,
visualizations, tests, and documentation improvements.

## Local setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,web]"

# Frontend (optional, only needed when editing web/)
cd web && npm install
```

## Quality checks

Before opening a pull request, make sure all checks pass:

```bash
ruff check .
ruff format --check .
mypy
pytest
cd web && npm run build
```

If you add or modify any tunable parameter in `src/takeover_sim/config.py`,
regenerate the parameter reference:

```bash
takeover-sim params --markdown > docs/PARAMETERS.md
```

## Design principles

1. **Pure, deterministic kernel**: `dynamics.step()` must remain a pure function
   with bounded state variables and zero external runtime dependencies in the
   core package.
2. **Constrained actor boundary**: LLM and human actors affect the world only
   through named actions and treaties resolved by the kernel.
3. **Strict configuration**: Unknown keys and out-of-range values fail fast with
   clear error messages.
