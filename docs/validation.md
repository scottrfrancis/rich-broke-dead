# Validation against engaging-data's calculator

Read 2026-12-20 from the calculator's page and its script.

## The reference figure

The calculator opens on a 40-year-old man with $1,000,000, spending $40,000 a year for 50
years, at 80% stocks, 18% bonds and 2% cash, with 0.3% fees and no tax. Its chart title reads 78%
success. Its script holds 103 cycles and 23 failures, which is 77.7%.

## Our mechanics on their data

The calculator's annual series (stock price change plus January dividend yield, the January
ten-year Treasury yield for bonds, CPI for inflation, 1871 to 2023) were run through our method
in the browser. Withdrawing first, then growing at the year's real return, gives 79.8% over 104
cycles.

Adding their spending rule reproduces their failure count in every one of the 51 years of the
chart. That rule raises each year's spending by that same year's inflation before the year's
returns are earned, and it drops the last possible cycle. Their figure comes out at 77.7%.

## The gap to our 81.6%

| Step | Success | Change |
|---|---:|---:|
| Their calculator | 77.7% | |
| Their data, our spending timing, their 103 cycles | 79.6% | +1.9 |
| Their data, all 104 cycles | 79.8% | +0.2 |
| Our data (Shiller real total returns, 1871 to 2022), 103 cycles | 81.6% | +1.8 |

Our spending keeps its real value each year. Their rule makes spending run one year of inflation
ahead, which costs 1.9 points here. Our bonds are Shiller's total bond return, price changes
included, and our stocks are his real total return index with dividends reinvested monthly. Their
bonds earn only the January yield. Our history ends a year earlier, which with their cycle rule
gives the same 103 cycles.

`tests/test_simulate.py::test_the_engaging_data_default_reads_81_6_percent_on_our_data` holds
our figure in place. It is a regression pin measured on this date, with this document as the
external check. It runs once the data is fetched ([data.md](data.md)).

## The SSA table

`tests/test_mortality.py` checks life expectancy computed from the table's death rates against
the expectancies SSA publishes beside them, at four ages. They agree to within 0.01 years.
