# Roadmap

## Goal
`pbal` is the rulebook behind a conversation: Claude reads the account from IBKR, `pbal` decides the trades, Claude turns them into draft orders, and the account owner approves each one in IBKR.

`pbal` stays in charge of the arithmetic, so the same inputs always give the same trades and the rules stay tested.

## The rules `pbal` enforces
These come from the [blog post](https://cfreundlich.github.io/portfolio-balancer/), updated where the thinking has changed.
1. **Equal value** in every fund on a chosen list, unless you set other weights.
2. **Raise the floor:** new money goes to the lowest holdings first.
3. **Avoid taxes:** only sell what is above target, least tax per dollar first. To rebalance, sell just enough to use up capital losses, and fund the rest with new cash or margin.
4. **Use leverage with a limit:** margin is a long-term multiplier, up to a set share of assets.
5. **No market timing:** rebalance about once a quarter. This one is up to you.

## Done
1. Private settings file
2. Reading the account through IBKR's connector
3. Capital loss carryover
4. Rebalancing within a tax budget
5. Margin rules
6. Draft orders
7. Removing the CSV loader and the old Client Portal notebook

## Next
- Update the blog post: withdrawals go by tax first, there is a third strategy, and the CSV export is gone.
- Estimate gains by tax lot. The connector only gives an average cost per position, so this needs another source.
- Remember the last rebalance, and say so if it was less than a quarter ago.

## Privacy
This repo is public. Holdings, balances, tax details and personal settings never go in commits, issues or pull requests.
