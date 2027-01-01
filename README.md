# portfolio-balance
The basic idea of these portfolio balancing strategies is that you set a target and periodically (no more than once a quarter) trade in order to get closer to these targets.

Portfolio Balancer's currently supported strategies are predicated on the assumption that the investor wants equal distribution of value across all assets in their portfolio. Investors can pick whatever collection of assets they want, but the general idea is that they span a broad array of sectors and market capitalizations using low cost ETFs, for example, one may want to target 10% allocation to each of these ten ETFs:
  1. FTEC
  1. VAW
  1. VCR
  1. VDC
  1. VHT
  1. VIS
  1. VNQ
  1. VOX
  1. VPU
  1. VSMAX

This makes trading very boring, but it minimizes variance without sacrificing expected value.  It also gives you some flexibility to buy low and sell high.
Check out my [companion blog post](https://cfreundlich.github.io/portfolio-balancer/) for more motivation and explanation of this strategy and how it is executed in this library.

# Usage
## Connect to your account
This code was written with an IBKR margin account in mind, and it is meant to be run by Claude.
Connect Claude to [IBKR's official connector](https://www.interactivebrokers.com/en/trading/ai-integrations.php), and it can read your positions, loan and recent trades without any exports:
```bash
claude mcp add --transport http ibkr https://api.ibkr.com/v1/api/mcp-public
```
Claude saves the connector's replies in `account.json`. The format is described in [account.py](./src/pbal/account.py). If you do not use IBKR, you can write that file yourself.

## Choose your targets
Copy `settings.example.json` to `settings.json`, then fill in your funds, tax rates, IBKR plan (`pro` or `lite`) and borrowing limit. Rates are in percent.
The numbers next to the funds are weights, so equal numbers mean equal shares.
Anything you hold that is not on the list is left alone.

Git ignores both files, so your finances stay out of your commits.

## Install and run the cli
```bash
cd /wherever/you/keep/your/code
git clone git@github.com:cfreundlich/portfolio-balancer.git
cd portfolio-balancer
pip install .
```
Now, you are all set to run the `pbal` command to suggest some trades you can make to push your portfolio allocations toward the target.

## Example
Suppose you hold the ten ETFs above, in the amounts shown under `InitialValue` below.

Suppose you just pawned a $4000 diamond watch you "found" in a parking lot, and you decide you want to take an additional $1000 in margin from your broker, and that you want to plow it all into your brokerage account.  You also don't want to bother with trades less than $100, so you use the following command and output:
```
❯ pbal -i 2 -c 5000
Symbol      InitialValue    MarkPrice    BuyVal    BuyShares
--------  --------------  -----------  --------  -----------
FTEC              15,000          129         0            0
VAW               10,000          181         0            0
VCR                6,798          280     2,800           10
VDC                8,000          193     1,500            8
VHT               12,000          243         0            0
VIS                9,000          204       600            3
VNQ                9,500           83       100            1
VOX                9,500          105         0            0
VPU               13,001          141         0            0
VSMAX             20,100           95         0            0
```
The second-to-last column, `BuyVal` specifies the amount you want to allocate to the given asset.

The last column tells you what to do.  In the example above, all you need to do now is buy 10 shares of VCR, 8 shares of VDC, 3 shares of VIS, and 1 share of VNQ.
Everything is shown in whole dollars and rounded to the nearest share, so the total can be slightly over or under the cash given.
If the difference is $100 or more, a line under the table tells you.

## Taxes and margin interest
Buying never triggers taxes, but freeing up cash with a negative `-c` can.
In that case, the default strategy only sells what is above the target, starting with the least tax per dollar sold.
Short and long-term gains are taxed at the rates in your settings.

Losses offset gains first. In your settings, `losses_carried_over` holds capital losses from earlier years, as positive numbers, and `gains_elsewhere` holds what you realized this year outside this account, with losses as negative numbers. Both are for `tax_year`, so update them every January.

To rebalance without a large tax bill, use `-s tax_budget`.
It moves money from funds above the target to those furthest below it, and stops when the gains use up the losses you have left.
You can set another limit with `--gain-limit`. Running it once a year moves you toward the target over time.

### Borrowing
Use `--borrow` to buy on margin, and `--cash` for new money. They add up, so `-c -2000 --borrow 2000` withdraws $2,000 without selling anything.
```
❯ pbal --borrow 2000 --benchmark 4.14
```
The benchmark is IBKR's USD overnight rate, from their [margin rates page](https://www.interactivebrokers.com/en/trading/margin-rates.php).
Under the table, you will see your loan, the room left to borrow, the yearly interest before and after deductions, and how far prices could fall before a margin call.

`max_loan_percent` is the most you want to borrow, as a share of your positions. Borrowing to buy more does not raise that limit. `pbal` refuses proposals that borrow past it.
`interest_deduction_percent` is the share of interest you get back at tax time. It is only applied to money that goes into investments.

These are estimates, not tax advice:
- Shares bought in the past year count as short-term. A sale is assumed to take an even slice of an asset's gains. IBKR sells the oldest shares first by default, which can realize more, so check your tax lot method.
- Wash sales, and changes in rates or prices, are ignored.
- Whether you can deduct interest depends on your tax return.
- The margin call estimate assumes IBKR keeps asking for the same share of your portfolio's value, but it can ask for more at any time.

To explore more features, use the `--help` flag.

# Draft orders
`pbal --json` prints the same proposal as orders, which Claude can turn into drafts in IBKR. You review and submit each one yourself.
Sales come first, and every draft is a limit order within 0.5% of the last price.
Mutual funds are marked `enter_by_hand`, because the connector cannot draft them.
If orders or drafts are already waiting in IBKR, `pbal` refuses, so that running it twice does not double your trades.
