# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

An agentic test automation platform for a team of UI Selenium test engineers. Python agents (LangGraph + Claude API) crawl a live web application, auto-generate Java Selenium Page Object Model classes, and produce TestNG test cases. Engineers review generated artefacts before they enter the Java/Maven test project.

**Two-layer architecture:**
- **Python agents** (`agents/`, `orchestrator/`) — crawling, code generation, self-healing, analysis
- **Java/Maven** (`selenium_project/`) — the runnable Selenium test suite with Healenium self-healing

All generated Java files land in `output/` first; engineers copy approved files into `selenium_project/src/`.

## Commands

### Setup (first time)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp config/settings.example.env .env   # fill in ANTHROPIC_API_KEY + SUT credentials
```

### Run Python tests
```bash
pytest tests/ -v                        # all 41 tests, no API key or browser needed
pytest tests/test_masker.py -v          # single test file
```

### Syntax check
```bash
python3 -c "import ast, pathlib; [ast.parse(f.read_text()) for f in pathlib.Path('.').rglob('*.py') if '.venv' not in str(f)]"
```

### Run the crawler
```bash
python -m agents.crawler --sut config/suts/veeva_crm.yaml
python -m agents.crawler --sut config/suts/saucedemo.yaml --depth 2
# Output: output/crawl_map_{sut_name}.json
#         output/evidence/{sut_name}/{timestamp}/*.png  (masked screenshots)
```

### Run the POM generator
```bash
python -m agents.pom_generator --crawl output/crawl_map_saucedemo.json
python -m agents.pom_generator --crawl output/crawl_map_saucedemo.json --package com.acme.pages
# Output: output/page_objects/*.java
#         output/pom_diff_manifest.json  (NEW / MODIFIED / UNCHANGED per class)
```

### Run the test generator
```bash
python -m agents.test_generator --pom-dirs output/page_objects
python -m agents.test_generator --story specs/user_login.md --pom-dirs output/page_objects
# Output: output/test_cases/*.java
#         output/test_generation_report.json  (READY vs NEEDS_POMS per class)
```

### Run the full orchestrated pipeline
```bash
python -m orchestrator.pipeline --sut config/suts/veeva_crm.yaml
python -m orchestrator.pipeline --sut config/suts/veeva_crm.yaml --skip-crawl --crawl-map output/crawl_map_veeva_crm.json
```

### Run the analyst (after mvn test)
```bash
python -m agents.analyst \
  --surefire selenium_project/target/surefire-reports \
  --screenshots selenium_project/target/screenshots \
  --sut veeva_crm \
  --crawl-map output/crawl_map_veeva_crm.json
# Output: output/analysis_report.json
#         output/test_report_{sut}_{timestamp}.zip  (self-contained HTML evidence report)
```

### Java/Maven (Selenium project)
```bash
cd selenium_project
mvn test                                           # run full suite
mvn test -Dtest=LoginPageTest                      # single class
mvn test -Dapp.baseUrl=https://staging.example.com # override target URL
mvn surefire-report:report                         # Surefire HTML report
mvn allure:report                                  # Allure HTML report
```

## Architecture

### Agent pipeline
```
[SUT YAML profile]
       ↓
   Crawler ──────────────────→ output/crawl_map_{sut}.json
       ↓                        output/evidence/{sut}/{ts}/*.png
  POM Generator ──────────────→ output/page_objects/*.java
       ↓                        output/pom_diff_manifest.json
  [engineer review gate]
       ↓
  Test Generator ─────────────→ output/test_cases/*.java
       ↓                        output/test_generation_report.json
  [engineer review gate]
       ↓
  selenium_project/ (mvn test)
       ↓
  Analyst ─────────────────────→ output/test_report_{sut}_{ts}.zip
```

The `orchestrator/pipeline.py` wires this via LangGraph with interactive `input()` review gates. Each agent can also be run standalone (see Commands above).

### SUT profiles (`config/suts/*.yaml`)
One YAML file per system under test. Copy `config/suts/example_sut.yaml` to add a new SUT.

Key fields:
- `auth.type`: `okta` | `basic` | `none`
- `auth.username_env` / `auth.password_env`: names of env vars (never values)
- `crawl.known_routes`: explicit route list for SPAs where `href="#"` links can't be auto-followed
- `crawl.exclude_paths`: paths to skip (logout, API endpoints, etc.)

OKTA auth uses dedicated service accounts with MFA disabled (Option B) — credentials in `.env`, never in YAML.

### Route discovery (crawler)
Three strategies tried in order per page:
1. Real `<a href>` links — fast, works on traditional apps
2. SPA click-discovery — clicks `href="#"` elements and watches for URL changes (capped at 15 probes/page); skipped automatically when `known_routes` covers unvisited destinations
3. `known_routes` from the SUT YAML — always seeded into the BFS queue

### Password masking
Applied at every layer:
- **Python logs**: `SensitiveMasker` + `MaskingFilter` on the root logger — all log output scrubbed
- **Crawler screenshots**: `page.screenshot(mask=[input[type='password']])` — Playwright blacks out fields
- **Java test screenshots**: `ScreenshotListener` blanks password field values via JS before `TakesScreenshot`
- Credentials are registered with the masker as soon as the auth handler is instantiated

### Evidence report
After `mvn test`, the analyst reads Surefire XML + `target/screenshots/` and produces a single self-contained HTML file (base64-embedded screenshots, no CDN) zipped to `output/test_report_{sut}_{ts}.zip`. Green = PASS, red = FAIL/ERROR. Click any row to expand the screenshot.

Screenshot naming: `{SimpleClassName}_{testMethod}_{PASS|FAIL}.png` — written by `ScreenshotListener.java`.

### Key conventions
- `output/` is gitignored — always stage generated Java here, never commit directly
- LLM prompt templates live in `prompts/` — tune behaviour there, not in agent code
- `// TODO: verify` on any POM locator with strategy `css` or `xpath` — lower-confidence auto-generated
- `// TODO: needs POM — ClassName.method()` in test classes where a required POM method doesn't exist yet
- Test classes read credentials from `System.getProperty("test.username")` / `test.password` — never hardcoded
- `BaseTest.java` provides the Healenium-wrapped driver; all generated test classes must extend it

### Known SUT: saucedemo.com
Public Selenium practice site. Credentials (`standard_user` / `secret_sauce`) are in `.env`. Uses `basic` auth, `known_routes` required (all product links are `href="#"`).
