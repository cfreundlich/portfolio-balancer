# Running pbal for the user
- Input is `current_holdings.csv` in the repo root, exported from the user's "Portfolio Balancer" IBKR Flex Query. Check its date and mention it if it is old.
- Pass the user's own `--short-term-tax` and `--long-term-tax`. If you do not know them, ask, or say which defaults you used.
- Present results as estimates. The limits are listed in README.md under "Taxes".

# Privacy
- This repo is public. Never commit holdings, account numbers or tax rates. Use made-up numbers and account `U0000000` in tests and docs.

# Tests
- `.venv/bin/python -m unittest` from the repo root.
