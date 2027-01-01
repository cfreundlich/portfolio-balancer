# Portfolio Balancer

A fundamentals-based way to run your own portfolio, and a tool that helps you stick to it.
This is adapted from my [blog post](https://cfreundlich.github.io/portfolio-balancer/). For setup and commands, see [the technical guide](./docs/GUIDE.md).

## Why
There's no longer a need for "wealth managers" that siphon 1% of your savings every year.

For many investors, picking a target retirement date fund and not thinking about it until they approach that date is a fine strategy. I personally do not think these funds offer as broad exposure to various sectors and market caps as I would like. Investing in one and only one fund also limits your ability to exploit market fluctuations by buying low and selling high.

Most investors instead try to pick stocks. I am by no means claiming there is something inherently wrong with this, essentially gambling, as long as it is done with disposable income. I am claiming that it is not a sound strategy.

So I propose hand-crafting a diverse portfolio of low-cost ETFs, and letting software keep it balanced.

## Setting a target
Pick whatever collection of assets you want, but the general idea is to span a broad array of sectors, equity types and market capitalizations using low-cost ETFs. Diversity is a simple way to minimize the risk of any individual crisis, without stock picking. Consider leaning away from the part of the economy where you work.

For example, you may want to target a 10% allocation to each of these ten funds:
  1. FTEC - Information Technology
  1. VAW - Materials
  1. VCR - Consumer Discretionary
  1. VDC - Consumer Staples
  1. VHT - Health Care
  1. VIS - Industrials
  1. VNQ - Real Estate
  1. VOX - Communication Services
  1. VPU - Utilities
  1. VSMAX - Small-Cap Index

The list is by no means complete. Notably, it lacks exposure to emerging markets or any fixed income.

## Rebalancing toward the target
This makes trading very boring. There are three ways to do it, and each one lets you add or withdraw cash at the same time.

**Try to avoid selling.** Only buy the assets that have fallen furthest behind. This raises the floor of your portfolio, buying low incrementally, without realizing any gains. It may not get you all the way to the target. If you need cash, it sells only what is above the target, starting with whatever costs the least tax.

**Rebalance within a tax budget.** Also sell some of what has grown past its target, but only until you have used up your capital losses from earlier years. Repeat it every year, and you move toward the target with little or no tax.

**Hard rebalance.** Sell whatever is above the target and buy whatever is below it, despite the taxes.

## Margin
Interest paid on a margin loan can be tax-deductible as investment interest. This acts like a discount on the interest: the more you earn, the larger the tax break.

Leveraging what you have, and plowing it into a diverse portfolio like this one, is a multiplier for long-term returns. That is the only benefit. The cost is the risk of a margin call, and losses are multiplied too. I recommend starting very slowly, borrowing no more than 20% of your assets. You set your own limit, and the software will not suggest borrowing past it.

All of this works for unleveraged accounts as well.

## Don't time the market
Trying to time the market does not work, though I have succumbed to the urge many times. Whatever idea you had, an insider already had it. I typically rebalance once per quarter or less, and I recommend not looking at your portfolio until then, to avoid making emotional decisions.

These strategies are for the long term, meaning more than 10 years. Take advantage of retirement accounts like an IRA, 401(k) or HSA first.

## How it works
I run this through [Claude](https://claude.com/claude-code), connected to my broker, IBKR:
1. I say something like "invest $5,000" or "rebalance".
2. Claude reads my account through [IBKR's official connector](https://www.interactivebrokers.com/en/trading/ai-integrations.php).
3. This code decides the trades, and estimates the tax and interest. The rules are tested, so the same account always gets the same answer.
4. Claude drafts the orders in IBKR, and I approve each one.

Your holdings and settings stay in files that git ignores.

See [the technical guide](./docs/GUIDE.md) to set it up.

I am not a financial or tax advisor. Talk to one if you have questions.
