const capacity = [
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 0,
    "checks": 0,
    "hits": 0,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 1,
    "checks": 18849,
    "hits": 11312,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 2,
    "checks": 37686,
    "hits": 21269,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 3,
    "checks": 56521,
    "hits": 30428,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 4,
    "checks": 75351,
    "hits": 38772,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 5,
    "checks": 94164,
    "hits": 46500,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 6,
    "checks": 112934,
    "hits": 53842,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 7,
    "checks": 131657,
    "hits": 60565,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 8,
    "checks": 150306,
    "hits": 67035,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 9,
    "checks": 168882,
    "hits": 73246,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "lightgbm",
    "cap": 10,
    "checks": 187367,
    "hits": 78926,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 0,
    "checks": 0,
    "hits": 0,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 1,
    "checks": 18849,
    "hits": 9000,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 2,
    "checks": 37686,
    "hits": 16943,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 3,
    "checks": 56521,
    "hits": 24105,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 4,
    "checks": 75351,
    "hits": 30712,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 5,
    "checks": 94164,
    "hits": 36680,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 6,
    "checks": 112934,
    "hits": 42195,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 7,
    "checks": 131657,
    "hits": 47486,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 8,
    "checks": 150306,
    "hits": 52551,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 9,
    "checks": 168882,
    "hits": 57485,
    "events": 206019
  },
  {
    "period": "development",
    "policy": "history",
    "cap": 10,
    "checks": 187367,
    "hits": 62075,
    "events": 206019
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 0,
    "checks": 0,
    "hits": 0,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 1,
    "checks": 6283,
    "hits": 3378,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 2,
    "checks": 12561,
    "hits": 6403,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 3,
    "checks": 18839,
    "hits": 9182,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 4,
    "checks": 25116,
    "hits": 11745,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 5,
    "checks": 31382,
    "hits": 14187,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 6,
    "checks": 37637,
    "hits": 16359,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 7,
    "checks": 43877,
    "hits": 18399,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 8,
    "checks": 50097,
    "hits": 20281,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 9,
    "checks": 56290,
    "hits": 22129,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "lightgbm",
    "cap": 10,
    "checks": 62444,
    "hits": 23928,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 0,
    "checks": 0,
    "hits": 0,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 1,
    "checks": 6283,
    "hits": 2584,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 2,
    "checks": 12561,
    "hits": 4930,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 3,
    "checks": 18839,
    "hits": 7063,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 4,
    "checks": 25116,
    "hits": 9038,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 5,
    "checks": 31382,
    "hits": 10760,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 6,
    "checks": 37637,
    "hits": 12402,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 7,
    "checks": 43877,
    "hits": 13912,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 8,
    "checks": 50097,
    "hits": 15405,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 9,
    "checks": 56290,
    "hits": 16844,
    "events": 63376
  },
  {
    "period": "holdout",
    "policy": "history",
    "cap": 10,
    "checks": 62444,
    "hits": 18288,
    "events": 63376
  }
];
