# Development

## Running the example

Three fictional briefs live in `examples/briefs/`, their generated directions in `examples/directions/`:

```bash
designmaniac brief check examples/briefs/field-inspections.toml
designmaniac direction examples/briefs/field-inspections.toml -o /tmp/field && open /tmp/field/index.html
designmaniac lint examples/before --roast      # a deliberately sloppy page
designmaniac lint examples/after               # the same page on a generated direction: clean
```

## Testing

```bash
uv venv .venv && uv pip install -p .venv -e ".[dev]"
.venv/bin/pytest --cov
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy
```

The tests check the contrast maths against known WCAG pairs, the token validator against the 2025.10 rules, that
every generated direction validates, meets its users' contrast floor, lints clean as a specimen and names a reason
for every decision, and that the example output regenerates byte for byte.
