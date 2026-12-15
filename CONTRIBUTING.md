# Contributing to Sponsor Scout

Thanks for helping. Sponsor Scout lists live UK jobs at licensed visa sponsors.

## Run it locally
1. Clone the repo and open the folder.
2. Install pytest: `python3 -m pip install pytest`
3. Run the tests: `python3 -m pytest -q tests` (needs Python 3.10+).
4. Preview the site: `cd site && python3 -m http.server 8000`, then open http://localhost:8000

## Suggest a company we're missing
Add it to ⁠ data/seed_boards.json ⁠: the sponsor's name as it appears on the
Home Office register, and its careers page or job board. Every hint is checked
automatically on the next refresh, so a wrong one does no harm.

## Open a pull request
1.⁠ ⁠Fork the repo and create a branch with a short, clear name.
2.⁠ ⁠Keep each pull request to one change, and make sure the tests pass.
3.⁠ ⁠Explain what you changed and why in the description.

## Ground rules
•⁠  ⁠Every claim about an employer must link to a public source.
•⁠  ⁠No personal data is collected; keep it that way.
