# Technical guide

## Install
```bash
git clone git@github.com:cfreundlich/portfolio-balancer.git
cd portfolio-balancer
pip install .
```

## Connect to your account
Connect Claude Code to [IBKR's official connector](https://www.interactivebrokers.com/en/trading/ai-integrations.php), then sign in with `/mcp`:
```bash
claude mcp add --transport http ibkr https://api.ibkr.com/v1/api/mcp-public
```
The connector can also submit, change and cancel live orders in some accounts. This project only needs drafts, so block those tools in `.claude/settings.local.json`:
```json
{
  "permissions": {
    "deny": [
      "mcp__ibkr__submit_order",
      "mcp__ibkr__modify_order",
      "mcp__ibkr__cancel_order",
      "mcp__ibkr__answer_order_question"
    ]
  }
}
```
Claude saves the connector's replies in `account.json`. The format is described in [account.py](../src/pbal/account.py). If you do not use IBKR, you can write that file yourself.

## Settings
Copy `settings.example.json` to `settings.json` and fill it in. Git ignores `settings.json` and `account.json`.

| Setting | Meaning |
| --- | --- |
| `targets` | The funds you want, with weights. Equal numbers mean equal shares. Anything else you hold is left alone. |
| `short_term_tax`, `long_term_tax` | Your tax rates in percent, including state tax |
| `plan` | Your IBKR plan, `pro` or `lite` |
| `tax_year` | The year the next two settings are for. Update all three every January. |
| `losses_carried_over` | Capital losses from earlier years, as positive numbers |
| `gains_elsewhere` | Gains realized this year outside this account, with losses as negative numbers |
| `max_loan_percent` | The most you want to borrow, as a share of your positions. Borrowing to buy more does not raise this limit. |
| `interest_deduction_percent` | The share of margin interest you get back at tax time. Only applied to money that goes into investments. |

## Commands
| Command | What it does |
| --- | --- |
| `pbal -c 5000` | Invests $5,000 of new cash without selling |
| `pbal -c -2000` | Frees up $2,000 by selling what is above target, least tax first |
| `pbal --borrow 5000 -b 4.14` | Invests $5,000 on margin. `-b` is IBKR's USD benchmark rate from its [margin rates page](https://www.interactivebrokers.com/en/trading/margin-rates.php). |
| `pbal -s tax_budget` | Rebalances until your capital losses are used up, or up to `--gain-limit` |
| `pbal -s hard_rebalance` | Rebalances fully, whatever the tax |
| `pbal --json` | Prints the trades as orders to draft |

`--cash` and `--borrow` add up, so `-c -2000 --borrow 2000` withdraws $2,000 without selling anything.
See `pbal --help` for everything else.

### Example
Suppose you just pawned a $4000 diamond watch you "found" in a parking lot, you decide to take an additional $1000 in margin, and you want to plow it all into your account. You don't want to bother with trades less than $100, so you use `-i 2`:
```
❯ pbal -i 2 -c 4000 --borrow 1000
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
The last column tells you what to do: buy 10 shares of VCR, 8 of VDC, 3 of VIS and 1 of VNQ.
Everything is rounded to whole dollars and shares, so the total can be slightly over or under. A line under the table tells you if the difference is $100 or more, followed by notes on tax and margin.

## Draft orders
Claude turns the output of `pbal --json` into drafts. You review and submit each one yourself.
- Sales come first. Every draft is a limit order within 0.5% of the last price.
- Mutual funds are marked `enter_by_hand`, because the connector cannot draft them.
- If orders or drafts are already waiting in IBKR, `pbal` refuses, so that running it twice does not double your trades.

## What the estimates leave out
- **Tax lots:** the connector only gives an average cost, so a sale is assumed to take an even slice of an asset's gains. IBKR sells the oldest shares first by default, which can realize more. Check your tax lot method before you sell.
- **Short-term gains** are worked out from your purchases in the past year.
- **Wash sales**, and changes in rates or prices, are ignored.
- **Interest deductions** depend on your tax return.
- **Margin calls:** the estimate assumes IBKR keeps asking for the same share of your portfolio's value, but it can ask for more at any time.

## The math
We want to change the value of each asset by trading. Let *x<sub>i</sub>* be the amount we change the *i*-th of *n* assets, *p<sub>i</sub>* its initial value, *v* the total value of the portfolio, and *c* the cash to add, or withdraw if negative. Then *x<sub>1</sub> + ... + x<sub>n</sub> = c*, and with equal weights we want

*x<sub>i</sub> = (v+c)/n - p<sub>i</sub>*.

A hard rebalance does exactly this, up to rounding. If we only allow purchases, every *x<sub>i</sub>* must be nonnegative, and the target cannot be met when *(v+c)/n < p<sub>i</sub>*. So we solve a convex optimization problem instead:

*min<sub>x≥0</sub> |x-b|* such that *x<sub>1</sub> + ... + x<sub>n</sub> = c*,

where *b<sub>i</sub> = (v+c)/n - p<sub>i</sub>*. The code does this with a flood fill on a min-heap, always adding to the lowest asset.

Withdrawals have many equally good answers if you measure the distance by adding up the dollars each asset is off target, because selling a dollar of any asset above its target helps the same amount. The code picks the one with the least tax.

## Development
Run the tests from the repo root with `python -m unittest`.
