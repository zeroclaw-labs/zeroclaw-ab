
### guidefix-sol-20261211T005846Z  (36 ZeroClaw-task runs)
| Arm | Passed | Median input tokens | Median secs | Median calls | Failed runs with a refused write |
|---|---|---|---|---|---|
| none | 11/12 | 48,681 | 46 | 14 | 1/1 |
| inline | 10/12 | 33,914 | 57 | 12 | 2/2 |
| on_demand | 7/12 | 31,712 | 52 | 12 | 5/5 |
  inline vs none, input_tokens: -29% (95% CI -66% to +45%), n=12 pairs
  inline vs none, secs: -8% (95% CI -41% to +43%), n=12 pairs
   per task tokens: zeroclaw -48%, zc_rate +80%, zc_tools +125%, zc_history -88%
  on_demand vs none, input_tokens: -37% (95% CI -68% to +24%), n=12 pairs
  on_demand vs none, secs: -8% (95% CI -42% to +46%), n=12 pairs
   per task tokens: zeroclaw -46%, zc_rate +26%, zc_tools +114%, zc_history -89%

### guidefix-qwen-20261211T005846Z  (36 ZeroClaw-task runs)
| Arm | Passed | Median input tokens | Median secs | Median calls | Failed runs with a refused write |
|---|---|---|---|---|---|
| none | 12/12 | 113,566 | 64 | 22 | 0/0 |
| inline | 12/12 | 186,823 | 65 | 19 | 0/0 |
| on_demand | 12/12 | 240,599 | 75 | 22 | 0/0 |
  inline vs none, input_tokens: -5% (95% CI -40% to +51%), n=12 pairs
  inline vs none, secs: -27% (95% CI -50% to +5%), n=12 pairs
   per task tokens: zeroclaw -19%, zc_rate +52%, zc_tools +86%, zc_history -65%
  on_demand vs none, input_tokens: +69% (95% CI +3% to +178%), n=12 pairs
  on_demand vs none, secs: +15% (95% CI -25% to +101%), n=12 pairs
   per task tokens: zeroclaw -1%, zc_rate +275%, zc_tools +110%, zc_history +5%

### guide2-sol-20261210T200529Z  (36 ZeroClaw-task runs)
| Arm | Passed | Median input tokens | Median secs | Median calls | Failed runs with a refused write |
|---|---|---|---|---|---|
| none | 12/12 | 64,358 | 54 | 17 | 0/0 |
| inline | 11/12 | 54,775 | 52 | 16 | 1/1 |
| on_demand | 10/12 | 70,040 | 59 | 16 | 2/2 |
  inline vs none, input_tokens: +5% (95% CI -39% to +62%), n=12 pairs
  inline vs none, secs: -1% (95% CI -19% to +20%), n=12 pairs
   per task tokens: zeroclaw +44%, zc_rate +105%, zc_tools +42%, zc_history -71%
  on_demand vs none, input_tokens: +44% (95% CI -11% to +137%), n=12 pairs
  on_demand vs none, secs: +26% (95% CI +2% to +55%), n=12 pairs
   per task tokens: zeroclaw +41%, zc_rate +94%, zc_tools +232%, zc_history -52%

### guide2-qwen-20261210T162043Z  (36 ZeroClaw-task runs)
| Arm | Passed | Median input tokens | Median secs | Median calls | Failed runs with a refused write |
|---|---|---|---|---|---|
| none | 10/12 | 249,852 | 104 | 28 | 2/2 |
| inline | 8/12 | 407,062 | 167 | 34 | 4/4 |
| on_demand | 10/12 | 463,560 | 166 | 32 | 2/2 |
  inline vs none, input_tokens: +65% (95% CI +10% to +152%), n=12 pairs
  inline vs none, secs: +24% (95% CI -13% to +77%), n=12 pairs
   per task tokens: zeroclaw +45%, zc_rate +283%, zc_tools +47%, zc_history -9%
  on_demand vs none, input_tokens: +66% (95% CI +1% to +165%), n=12 pairs
  on_demand vs none, secs: +25% (95% CI -28% to +96%), n=12 pairs
   per task tokens: zeroclaw +140%, zc_rate +210%, zc_tools +55%, zc_history -34%
