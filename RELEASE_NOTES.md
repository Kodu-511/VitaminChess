# Release notes

Older v2.x.x versions, newest first. The latest version is in the [README](README.md#v2xx-latest).

## v2.1

- One search interface for every engine: random, minimax and alpha-beta
- No search globals; depth is configurable, with an optional time limit
- One shared evaluator, scored in centipawns for the side to move
- Engine selector in the app
- Engine-vs-engine runner and a CSV benchmark on fixed positions
- Tests check minimax and alpha-beta agree on every test position

## v2.0

- Fixed all six Hall of Shame bugs
- Added underpromotion and draws by repetition, fifty moves and insufficient material
- Added a FEN loader
- Move generation verified by perft
- Added tests for every rule
- Split the code into `core/`, `engines/`, `eval/` and `ui/`
