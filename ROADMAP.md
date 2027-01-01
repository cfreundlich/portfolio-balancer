# Roadmap

## Goal
`pbal` stops being a report reader and becomes the rulebook behind a conversation: Claude reads the account from IBKR, `pbal` decides the trades, Claude turns them into draft orders, and the account owner approves each one in IBKR.

`pbal` stays in charge of the arithmetic, so the same inputs always give the same trades and the rules stay tested.

## The rules `pbal` should enforce
These come from the [blog post](https://cfreundlich.github.io/portfolio-balancer/), updated where the thinking has changed.
1. **Equal value** in every fund on a chosen list.
2. **Raise the floor:** new money goes to the lowest holdings first.
3. **Avoid taxes:** when selling, only sell what is above target, least tax per dollar first.
4. **Use leverage with a limit:** margin is a long-term multiplier, up to a set share of assets.
5. **No market timing:** rebalance about once a quarter.

## Steps
Steps 1 and 2 are done. Related steps share an issue and a pull request: 1 and 2, 3 and 4, 5 to 7.

### 1. Private settings file
Today the targets are whatever is in the account, so a new fund cannot enter at $0 and a fund that is sold off disappears.
- Add a settings file, ignored by git, plus a committed example with made-up numbers.
- It holds the fund list and target weights, borrowing limit, tax rates, IBKR plan, and capital losses carried over.
- Make tax rates required, replacing the 24% and 15% defaults.
- Do not trade holdings that are not on the list. Report them instead.

### 2. Read the account through IBKR's connector
- Read positions, the loan and trades from IBKR's [official MCP server](https://www.interactivebrokers.com/en/trading/ai-integrations.php).
- The connector gives one unrealized gain per position. The short-term part is worked out from purchases in the past year. This matched a Flex Query export exactly, so the CSV loader is gone.

### 3. Capital loss carryover
- Take the losses still available this tax year, and gains already realized this year in **every** account, including those `pbal` cannot see.
- Apply losses to gains before calculating tax, and show how much carryover a proposal uses and leaves.
- Count each sale in the tax year of its trade date.

### 4. Move toward the target within a tax budget
This sits between the two current strategies: `try_avoid_sell` never sells to rebalance, and `hard_rebalance` ignores the tax bill.
- Add a strategy that sells the overweight funds with the least gain per dollar and buys the most underweight ones, until a limit on realized gains is reached.
- The usual limit is the remaining carryover, so a small holding can grow to a full share over time with little or no tax.
- Show the plan by tax year when one year is not enough.

### 5. Margin rules
- Enforce the borrowing limit, measured as loan divided by total position value after the proposed trades.
- Use after-tax interest, with the deductible share as a setting. Deductibility depends on itemizing, on what the borrowed money buys, and on net investment income.
- Replace the "repay within N months" message, which assumes a short-term loan, with the yearly after-tax cost and the room left under the limit.
- Offer three ways to fund a purchase: new cash, sales, or margin.
- Show how far the portfolio could fall before a margin call, using IBKR's own maintenance figures.

### 6. Draft orders
- Turn an agreed proposal into draft orders. Never submit them.
- Use limit orders by default.
- Check for existing drafts and open orders first, so a second run does not double the trades.
- Mark sales to submit before the purchases they pay for.
- List anything the connector cannot draft, such as mutual funds, to enter by hand.
- Choose tax lots if the connector allows it. Otherwise say that IBKR's default method applies.

### 7. Clean up
- Delete the old Client Portal notebook and its README section.
- Shrink the command line to what is still used.
- Update the README and blog post: withdrawals now go by tax first, and the borrowing limit has changed.

## Open questions
- Should holdings outside the fund list count toward total assets for the borrowing limit?

## Privacy
This repo is public. Holdings, balances, tax details and personal settings never go in commits, issues or pull requests.
