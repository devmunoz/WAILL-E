# WAILL-E

```text
             .--------.       .--------.
            /  .----.  \     /  .----.  \
           |  /  (o)   |     |   (o)  \  |
           |  \        |     |        /  |
            \  `------' \___/ `------'  /
             `--------'-'   `-'---------'
                         ||
                      ___||___
                  _.-'--------'-._
                 /|  ________  |  \
          ((    / | |WAILL-E | |  |    ))
          ))   |  | |________| |  |   ((
         ((  _ |  |  _      _  |  | _  ))
          \_/ \|  | (_)    (_) |  |/ \_/
              |  |            |  /
               \  \__________/  /
                `--------------'
                  /==========\
                 /  O  O  O   \
                /______________\
```

A minimal, robust framework for fast, tracked, and low-overhead agentic development. Optimized for developers with limited time who need to pick up where they left off without losing context.

## Philosophy

1. **Tracked Checkpoints**: Preserve slice state in `.waill-e/ACTIVE_SLICE.md` at meaningful checkpoints without burning turns.
2. **Vertical Slicing**: Build small, testable slices end-to-end.
3. **Pragmatic TDD**: Follow vertical Red-Green-Refactor cycles through public interfaces.
4. **Terse Communication**: Use Caveman style in chat to minimize token overhead while keeping questions and persisted docs clear.
5. **Interactive Engagement**: Resolve ambiguities with concise, recommended choices.

## Included Skills

- [grilling](.agents/skills/grilling/SKILL.md): Stress-test plans and settle design trees in rounds.
- [tdd](.agents/skills/tdd/SKILL.md): Vertical Red-Green-Refactor loop and boundary mocking.
- [caveman](.agents/skills/caveman/SKILL.md): Direct, low-token chat style with clear prose exceptions.

## Getting Started

### Option A: Run the installer script

```bash
curl -fsSL https://raw.githubusercontent.com/devmunoz/WAILL-E/main/install.sh | sh
```

Specify a target path or pin a release tag:

```bash
curl -fsSL https://raw.githubusercontent.com/devmunoz/WAILL-E/main/install.sh | sh -s -- /path/to/your/project
WAILLE_VERSION=v0.3.0 curl -fsSL https://raw.githubusercontent.com/devmunoz/WAILL-E/main/install.sh | sh -s -- /path/to/your/project
```

The installer verifies the package `.sha256` checksum, writes `WAILL-E.md`, creates or links `AGENTS.md` (`See [WAILL-E.md](WAILL-E.md).`), and refreshes WAILL-E's skills without touching your custom skills.

### Option B: Manual setup

```bash
git clone https://github.com/devmunoz/WAILL-E.git && cd WAILL-E

cp WAILL-E.md /path/to/your/project/WAILL-E.md
cp -R .agents /path/to/your/project/
```

Then in `/path/to/your/project/AGENTS.md`, add:

```markdown
See [WAILL-E.md](WAILL-E.md).
```

Recommended: add `.waill-e/` to your project's `.gitignore` to keep active slice state untracked.

## Verification & Release Packaging (maintainers)

Run the deterministic smoke suite:

```bash
./tests/smoke.sh
```

Validate or run the Layer 2 behavioral evals against any agent CLI:

```bash
python3 evals/run.py --dry-run
python3 evals/run.py -v --cmd 'agy -p {prompt} --mode accept-edits --sandbox'
```

Build `dist/waill-e-package.tar.gz` and `dist/waill-e-package.tar.gz.sha256` locally:

```bash
./scripts/build-release-package.sh
```

The GitHub Action (`.github/workflows/release-package.yml`) runs `./tests/smoke.sh`, builds the tarball + checksum, and creates a GitHub Release when:

- Changes to `WAILL-E.md`, `.agents/**`, or `scripts/build-release-package.sh` are pushed to `main` (auto-calculating the next SemVer tag from Conventional Commits).
- A `v*` tag is pushed, or the workflow is triggered manually via `workflow_dispatch` with unreleased commits.

## Acknowledgements

Skills are adapted from [mattpocock/skills](https://github.com/mattpocock/skills) and [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman), which inspired this framework.
