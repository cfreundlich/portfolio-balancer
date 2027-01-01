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
## Download Up-to-date portfolio data
This code was written with the IBKR margin trading account in mind.
The CSV comes from a [Flex Query](https://portal.interactivebrokers.com/AccountManagement/AmAuthentication?action=RM_FLEX_QUERIES) that I call "Portfolio Balancer".
To make your own, create an Activity Flex Query with CSV output, column headers on, and these two sections:

| Section | Columns |
| --- | --- |
| Realized and unrealized performance summary | `ClientAccountID`, `Symbol`, `UnrealizedSTProfit`, `UnrealizedSTLoss`, `UnrealizedLTProfit`, `UnrealizedLTLoss` |
| Open positions | `ClientAccountID`, `Symbol`, `PositionValue`, `MarkPrice` |

The CSV has both sections in one file, each with its own header row, as in the example below and in the [tests](./tests/data).
`ClientAccountID` is not used, and the order of the sections and columns does not matter.

Save the file as `current_holdings.csv` in the root of this repo. Git ignores every CSV outside `tests/data`, so your holdings stay out of your commits. Never put a real export in `tests/data`.

If you do not use IBKR, then creating the CSV is up-to-you, but it should not be very difficult.

## Install and run the cli
```bash
cd /wherever/you/keep/your/code
git clone git@github.com:cfreundlich/portfolio-balancer.git
cd portfolio-balancer
pip install .
```
Now, you are all set to run the `pbal` command to suggest some trades you can make to push your portfolio allocations toward the target.

## Example
Suppose you have a portfolio with the following positions in the CSV format this software is expecting:
```
"ClientAccountID","Symbol","UnrealizedSTProfit","UnrealizedSTLoss","UnrealizedLTProfit","UnrealizedLTLoss"
"U0000000","FTEC","0","0","3343.9673","0"
"U0000000","VAW","0","0","893.3955","0"
"U0000000","VCR","0","0","1700.9984","0"
"U0000000","VDC","0","0","0","-1192.065125"
"U0000000","VHT","0","0","18.5908","0"
"U0000000","VIS","0","0","0","-2382.175"
"U0000000","VNQ","0","0","0","-1745.915301"
"U0000000","VOX","0","0","0","-2075.3452"
"U0000000","VPU","0","0","4933.423","0"
"U0000000","VSMAX","0","0","802.809999","0"
"U0000000","","0","0","11693.184999","-7395.500626"
"ClientAccountID","Symbol","PositionValue","MarkPrice"
"U0000000","FTEC","15000.00","128.62"
"U0000000","VAW","10000.00","180.51"
"U0000000","VCR","6798.48","279.68"
"U0000000","VDC","8000","192.75"
"U0000000","VHT","12000.43","242.65"
"U0000000","VIS","9000","203.87"
"U0000000","VNQ","9500","83.1"
"U0000000","VOX","9500.14","105.39"
"U0000000","VPU","13000.99","140.63"
"U0000000","VSMAX","20100.44","94.73"
```
Let's assume this file is saved as `current_holdings.csv` in the directory you are in.  Note that this is the default location the software will look for the CSV, but I will show the full command in the example below.

Suppose you just pawned a $4000 diamond watch you "found" in a parking lot, and you decide you want to take an additional $1000 in margin from your broker, and that you want to plow it all into your brokerage account.  You also don't want to bother with trades less than $100, so you use the following command and output:
```
❯ pbal current_holdings.csv -i 2 -c 5000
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
In that case, `pbal` only sells what is above the target, starting with the least tax per dollar sold.
Short and long-term gains are taxed at the rates you give with `--short-term-tax` and `--long-term-tax`.

The code assumes a margin account, so it can also compare selling with borrowing.
For that, pass IBKR's USD benchmark rate from their [margin rates page](https://www.interactivebrokers.com/en/trading/margin-rates.php), and your current loan if you have one:
```
❯ pbal -c -2000 --short-term-tax 35 --long-term-tax 15 --benchmark 4.14 --margin-loan 5000
```
Under the table, you will see the tax on the sale, the yearly interest on borrowing the same amount, and how soon you would have to repay the loan for borrowing to be cheaper.

These are estimates, not tax advice:
- The CSV has no tax lots, so a sale is assumed to take an even slice of an asset's short and long-term gains.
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
