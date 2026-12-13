# v6 automated test results

The full test suite was run under CPython 3.12 on Windows. Ollama HTTP is mocked; no local Ollama server was used.

| Test module | Result |
|---|---:|
| `tests.test_adventure` | 5 passed |
| `tests.test_game` | 5 passed |
| `tests.test_testbed` | 7 passed |
| `tests.test_dialogue` | 3 passed |
| `tests.test_ollama_proposer` | 4 passed |
| `tests.test_ollama_setup` | 3 passed |
| `tests.test_trace_coverage` | 1 passed |
| `tests.test_web` | 6 passed |
| **Total** | **34 passed** |

Coverage includes safe/unsafe gate behavior, forged writ rejection, role routes and endings, save persistence across process restart, NPC dialogue personalities, Ollama structured output validation and preflight behavior, unknown belief-ID rejection, fail-closed behavior when Ollama is unavailable, research scenario scoring, trace-chain reconstruction, browser HTTP endpoint coverage for static assets, health, new journey, action, save listing, load and research export, invalid-input/path-boundary rejection, replay-ready action/input history, deterministic rules replay, export contract validation, and semantic event/trace-link validation.

Not covered by this environment run: a real Windows 10/11 manual playthrough, a live Ollama model call, or native Thespis/Dungeons and Agents integration. These remain explicit release checklist items.
