# ADR 0006: TOML is the only configuration and data format

**Status:** accepted (2026-12).

**Context.** GeoPulse read two formats: a YAML pipeline spec and a YAML harmonic table. With the layered
parameters (ADR 0005) already TOML, a third file kind in another format would mean two parsers, two sets of
error messages, and a dependency (`pyyaml`) only for configuration. TOML reads from the standard library
since Python 3.11 (ADR 0004).

**Decision.** Everything GeoPulse reads for configuration or data is TOML, read with `tomllib`:
parameters, the pipeline spec, and data tables such as the harmonic table. `pyyaml` leaves the core
dependencies, which are now `numpy`, `scipy`, `matplotlib` and `h5py`. A `.yaml` or `.yml` pipeline spec is
rejected with a hint to convert it. Output that a machine reads (run manifests, `geopulse params --format
json`) stays JSON or Markdown; GeoPulse never *writes* TOML, so no writer dependency is needed.

The YAML files that remain in the repository (`environment*.yml`, `.pre-commit-config.yaml`,
`.readthedocs.yaml`, `.github/*`) are formats mandated by conda, pre-commit, Read the Docs and GitHub; they
are tooling, not GeoPulse configuration.

**Consequences.** A relative `parameters = "..."` path in a pipeline spec resolves against the spec file's
directory, not the current directory, so a spec works from anywhere. The harmonic table gained validation and
can be replaced through `devices.harmonic_table_path` instead of by editing a file in `site-packages`.

**Rejected.** Keeping YAML for the pipeline spec only (two formats for one user); JSON for configuration
(no comments, which is where provenance lives); a TOML writer dependency (nothing needs to write TOML).
