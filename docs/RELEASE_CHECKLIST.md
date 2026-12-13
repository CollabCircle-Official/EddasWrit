# v6 release checklist

- [x] Default launcher opens the playable adventure menu.
- [x] Offline scripted dialogue works without external dependencies.
- [x] Optional Ollama NPC dialogue uses distinct Edda/Hild personalities.
- [x] Optional Ollama structured action proposer is connected to the adventure.
- [x] Dialogue and action proposal are separate calls and separate trace events.
- [x] Deterministic authorization gate remains the only protected-movement authority.
- [x] Model/proposer errors fail closed in the story game.
- [x] Role, gate, provider and model settings persist in the save.
- [x] Guard handover performs a real OS-process restart.
- [x] Research runner and matched scenario harness retained.
- [x] Desktop HTTP API tested end to end for new, action, save listing and load flows.
- [x] Desktop save chooser, loading/error states and Ollama model configuration included.
- [x] Desktop SQLite stores support serialized multi-request sessions safely.
- [x] Desktop API validates input and keeps save paths inside the configured save root.
- [x] Desktop research journal exposes provider, model and correlation-trace status.
- [x] Desktop app can export a versioned read-only research bundle for the current save.
- [x] Export bundles have a read-only schema validator for later analysis.
- [x] Export validation checks authoritative event links and correlation consistency.
- [x] Web history stores exact action/input pairs for replay-ready research exports.
- [x] Rules-provider exports can be replay-verified in an isolated temporary save.
- [x] CI automatically runs Python validation on pushes and pull requests.
- [x] CI runs a deterministic research-runner smoke test without Ollama.
- [x] CI runs the Python core on both Ubuntu and Windows.
- [x] Windows Electron desktop development and installer commands included.
- [x] Ollama preflight checks server/model availability and falls back to rules mode.
- [x] Ollama setup and preflight behavior covered by mocked tests.
- [x] Windows UTF-8 launchers and setup documentation included.
- [x] Native-framework mirror removed from the runnable package pending verified integration.
- [ ] Native Thespis integration against public APIs and pinned checkout.
- [ ] Native Dungeons and Agents movement integration and license review.
- [ ] Windows 10/11 + Python 3.12 + local Ollama manual playthrough by project owner.

The checked items are supported by local automated tests. The unchecked items are intentionally not represented as complete.
