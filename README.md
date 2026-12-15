# Betfair Steamers Board

[![CI](https://github.com/stephanepatteux/betfair-steamers-board/actions/workflows/ci.yml/badge.svg)](https://github.com/stephanepatteux/betfair-steamers-board/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)

A small Python page that stores Betfair **last traded prices** and, about 10 minutes later, lists runners that shortened by enough steps on the Betfair ladder.

This is the open-source version of the board hosted at **[botblog.co.uk/steamers](https://botblog.co.uk/steamers/)**. The step-by-step write-up is **[how to build this board](https://botblog.co.uk/odds-api-steamers-board/)**.

A shortened price is a description of the last trade. It is **not** an instruction to back or lay. This is not an official Betfair feed, and it does not place bets. 18+.

![Hosted Steamers board with the minimum matched box and a notice that no price from 10 minutes ago is on record yet](docs/images/hosted-board.png)

The list stays empty until a price from about 10 minutes earlier is actually stored. An empty list is the rule, not a broken install.

## Quick start

You need an [Odds API](https://odds-api.net/) key. Readers get **15% off all plans** through this link (no coupon code):

**[Get Odds API — 15% off](https://odds-api.net/r/partner-6ad984b225729f7ebd8f)**

```bash
git clone https://github.com/stephanepatteux/betfair-steamers-board.git
cd betfair-steamers-board
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
```

Mac or Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Put your key in `.env` with no spaces around the equals sign:

```text
ODDS_API_KEY=paste_your_real_key_here
```

Check the key (two credits):

```bash
python list_events.py
```

Then run the board:

```bash
python app.py
```

Open http://127.0.0.1:5056/. Refreshing that page does **not** call the API. Leaving the script running does.

## Credits

Each request costs one credit. While it runs, the script asks for two event lists and up to six order books every five minutes (`SAMPLE_SECONDS = 300` in `app.py`). Left on all month, that is more than the 50,000 credits on the Starter plan this site's key matches. Run it while you are at the computer, or change `300` to `600`. Do not set it below 300 while you are learning.

The key this site uses matches Starter: 50,000 credits a month and 60 requests a minute. In-play markets are switched on for that key. They are not included on every plan. A 401 means the key is wrong, and the script stops so it does not keep spending credits. A 403 on the in-play call means that plan cannot read in-play.

## What "steamer" means here

The script stores the last traded price. About 10 minutes later it compares that stored price with the latest one and counts Betfair ladder steps. A percent is not the comparison: one step at 2.00 is 0.01, and one step down from 20.00 is 0.50.

| Earlier price | Step down | Steps required |
| --- | --- | --- |
| Above 1.01 and below 2.00 | 0.01 | 6 |
| 2.00 up to but not including 3.00 | 0.02 | 4 |
| 3.00 up to but not including 4.00 | 0.05 | 4 |
| 4.00 up to but not including 6.00 | 0.10 | 3 |
| 6.00 up to but not including 10.00 | 0.20 | 3 |
| 10.00 up to but not including 20.00 | 0.50 | 2 |
| 20.00 up to but not including 30.00 | 1.00 once above 20.00. From 20.00 the first step down is 0.50 | 2 |
| 30.00 up to but not including 50.00 | 2.00 | 2 |
| 50.00 up to 100 | 5.00 | 2 |

Prices above 100, or at 1.01 and below, are not listed. A price that lengthens is not a steamer. The minimum-matched box starts empty, which means no floor. The figure is the market total from the feed.

`prices.json` is the memory. If you delete it, the 10 minutes start again. Do not commit `.env` or `prices.json`.

## Affiliate disclosure

The Odds API button is an affiliate link. Readers get 15% off all plans. BotBlog may earn a commission if you subscribe. There is no coupon code. The how-to steps are independent. [Full disclosure](https://botblog.co.uk/affiliate-disclaimer/).

## Disclaimer

Educational only. Not financial or betting advice. Not an official Betfair feed. BotBlog has no Betfair data licence. The figures can differ from the Betfair website. 18+.
