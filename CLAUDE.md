# Running pbal for the user
- Build `account.json` from the `ibkr` connector. Copy its replies without editing numbers. The format is at the top of `src/pbal/account.py`. Fetch it fresh for every run.
- The connector's periods are in UTC, so `YEAR_TO_DATE` can be nearly empty around New Year. Always fetch all five trade periods.
- Settings are in `settings.json`. If it is missing, copy `settings.example.json` and ask the user for their values.
- Look up the USD tiers at https://www.interactivebrokers.com/en/trading/margin-rates.php. The benchmark is the rate charged minus the "BM +" spread. Pass it with `--benchmark`. If the tiers or spreads changed, update `MARGIN_TIERS` in `src/pbal/costs.py`.
- Choose the strategy from what the user asks. To rebalance, use `-s tax_budget`, which only sells enough to use up capital losses. Use `--cash` for new money and `--borrow` for margin. Do not use `hard_rebalance` unless asked.
- Present results as estimates. The limits are listed in docs/GUIDE.md under "What the estimates leave out".

# Drafting orders
- Show the proposal first. Only draft after the user agrees to it.
- Fetch the account again, run the agreed command with `--json`, and stop if the trades changed noticeably.
- Use `create_order_instruction` for each order, in the order given. Look up a missing `contract_id_ex` with `search_contracts`. Give the user every link it returns.
- List `enter_by_hand` orders for the user to place.
- Remind the user to submit sales first, and to check the tax lot method before submitting them.
- Never submit, modify or cancel live orders.

# Philosophy
- README.md explains the investing rules this code enforces. Keep changes consistent with it.

# Privacy
- This repo is public. Never commit holdings, account numbers, tax rates or loan balances, in files, commit messages, issues or pull requests. Use made-up numbers in tests and docs.

# Tests
- `.venv/bin/python -m unittest` from the repo root.
