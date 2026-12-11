
### guidefix-sol-20261211T005846Z: until the first attempt to write the right answer
| Arm | Runs that got there | Median model calls | Median input tokens |
|---|---|---|---|
| none | 11/12 | 7 | 8,387 |
| inline | 12/12 | 3 | 5,029 |
| on_demand | 12/12 | 4 | 6,558 |
  inline vs none, tokens to the answer: -52% (95% CI -73% to -17%), n=11; per task: zeroclaw -68%, zc_rate +0%, zc_tools -19%, zc_history -86%
  on_demand vs none, tokens to the answer: -44% (95% CI -69% to -5%), n=11; per task: zeroclaw -64%, zc_rate +31%, zc_tools -2%, zc_history -87%

### guidefix-qwen-20261211T005846Z: until the first attempt to write the right answer
| Arm | Runs that got there | Median model calls | Median input tokens |
|---|---|---|---|
| none | 12/12 | 12 | 38,947 |
| inline | 12/12 | 4 | 20,426 |
| on_demand | 12/12 | 6 | 38,517 |
  inline vs none, tokens to the answer: -50% (95% CI -65% to -27%), n=12; per task: zeroclaw -43%, zc_rate -29%, zc_tools -43%, zc_history -73%
  on_demand vs none, tokens to the answer: +14% (95% CI -37% to +94%), n=12; per task: zeroclaw -0%, zc_rate +3%, zc_tools +67%, zc_history -1%

### guide2-sol-20261210T200529Z: until the first attempt to write the right answer
| Arm | Runs that got there | Median model calls | Median input tokens |
|---|---|---|---|
| none | 12/12 | 8 | 14,750 |
| inline | 12/12 | 6 | 15,577 |
| on_demand | 11/12 | 8 | 24,810 |
  inline vs none, tokens to the answer: -10% (95% CI -50% to +55%), n=12; per task: zeroclaw -38%, zc_rate +121%, zc_tools +81%, zc_history -73%
  on_demand vs none, tokens to the answer: +62% (95% CI -15% to +208%), n=11; per task: zeroclaw +28%, zc_rate +208%, zc_tools +240%, zc_history -71%

### guide2-qwen-20261210T162043Z: until the first attempt to write the right answer
| Arm | Runs that got there | Median model calls | Median input tokens |
|---|---|---|---|
| none | 11/12 | 13 | 49,177 |
| inline | 9/12 | 9 | 70,783 |
| on_demand | 12/12 | 16 | 122,332 |
  inline vs none, tokens to the answer: +21% (95% CI -56% to +259%), n=9; per task: zeroclaw -47%, zc_tools +354%, zc_history -25%
  on_demand vs none, tokens to the answer: +193% (95% CI +8% to +534%), n=11; per task: zeroclaw +33%, zc_rate +771%, zc_tools +708%, zc_history +13%
