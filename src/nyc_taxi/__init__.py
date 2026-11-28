"""Shared code for the NYC taxi lakehouse.

Everything in this package is plain Python so it can be unit-tested on a laptop or in CI.
Databricks-only code (pipeline decorators, job entry points) lives outside it in
`src/pipeline/` and `src/jobs/` and imports from here.
"""
