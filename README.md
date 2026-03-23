# Agentic Test Automation Platform

Crawls a web app, auto-generates Java Selenium Page Object Models, and produces TestNG/JUnit test cases — replacing manual authoring with an AI-assisted pipeline.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp config/settings.example.env .env   # fill in APP_BASE_URL, credentials, ANTHROPIC_API_KEY
```

## How it works

| Agent | Input | Output |
|---|---|---|
| **Crawler** | App URL + auth | `output/crawl_map.json` |
| **POM Generator** | `crawl_map.json` | `output/page_objects/*.java` |
| **Test Generator** | POMs + specs | `output/test_cases/*.java` |
| **Healer** | Broken test results | Updated locators (PR) |
| **Analyst** | Surefire/Allure XML | Coverage + flakiness report |

Engineers review `output/` before anything merges into `selenium_project/`.

## See also

- `CLAUDE.md` — full architecture and conventions
- `config/settings.example.env` — all configurable values
