# Configuration

Every command takes `--format markdown|json` and `--fail-on error|warning|info|never` where it reports findings
(exit code 0 clean, 1 findings at or above the level, 2 usage or file error).

| Command | Options |
| --- | --- |
| `brief init` | `-o FILE` (refuses to overwrite) |
| `brief check <brief>` | `--today YYYY-MM-DD` (for stale-source checks) |
| `direction <brief>` | `--count 1-3`, `-o DIR` |
| `specimen <tokens.json>` | `-o FILE`, `--title` |
| `lint <paths…>` | `--roast`; skips `node_modules`, `.git`, `dist`, `build`, virtualenvs and minified files |
| `tokens check <file>` / `tokens export <file>` | `--to css\|tailwind`, `--prefix`, `-o FILE` |
| `contrast <fg> <bg>` | any CSS colour: hex, `rgb()`, `hsl()`, the 148 named colours |
| `palette <colour>` | `--steps N`, `--export css` |

Briefs can be TOML or JSON.
