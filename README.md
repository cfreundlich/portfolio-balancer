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
Copy `settings.example.json` to `settings.json`, then list your funds, tax rates in percent, and IBKR plan (`pro` or `lite`).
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

It can also compare selling with borrowing. For that, pass IBKR's USD benchmark rate from their [margin rates page](https://www.interactivebrokers.com/en/trading/margin-rates.php):
```
❯ pbal -c -2000 --benchmark 4.14
```
Under the table, you will see the tax on the sale, the yearly interest on borrowing the same amount, and how soon you would have to repay the loan for borrowing to be cheaper.

These are estimates, not tax advice:
- Shares bought in the past year count as short-term. A sale is assumed to take an even slice of an asset's short and long-term gains, although IBKR sells the oldest shares first by default.
- Wash sales, tax deductions for losses or interest, and changes in rates or prices are ignored.
- Borrowing only delays the tax if you sell later to repay the loan.
- Nothing checks your margin requirements or the risk of a margin call.

To explore more features, use the `--help` flag.

# To Do: Use the IBKR Client Portal to automate trade execution
This would be the last step to making this process extremely mindless and thus ideal for me.
However, it is a work-in-progress.

## Steps I have successfully completed
Follow the [IBKR Client Portal Quickstart Guide](https://interactivebrokers.github.io/cpwebapi/quickstart).
- I put my installation in `~/bin`, so if you put your binaries somewhere else, modify accordingly.
- For MacOS Ventura users, port 5000 is used by the system, so you will need to change that in order to run.
- Do not forget to generate your own cert (see [the guide](https://interactivebrokers.github.io/cpwebapi/use-cases#invalid-ssl-certificate))
Starting the server:
```bash
cd ~/bin/clientportal/
bin/run.sh root/conf.yaml
```
I have personally not made their auth system work.  See [my notebook](./notebooks/main.ipynb) for details.
