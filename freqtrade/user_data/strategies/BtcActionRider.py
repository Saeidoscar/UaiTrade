"""First-pass long-only Freqtrade implementation.

The weekly box is represented by a 4h proxy here so the strategy remains
readable and runnable. A production adapter should merge confirmed weekly
boundaries before enabling this for paper backtests.
"""

from pandas import DataFrame
import talib.abstract as ta
from freqtrade.strategy import IStrategy


class BtcActionRider(IStrategy):
    INTERFACE_VERSION = 3
    can_short = False
    timeframe = "4h"
    startup_candle_count = 240

    minimal_roi = {"0": 0.12}
    stoploss = -0.03
    trailing_stop = False

    order_types = {
        "entry": "limit",
        "exit": "limit",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    def informative_pairs(self):
        return [("BTC/USDT:USDT", "1w")]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema20"] = ta.EMA(dataframe, timeperiod=20)
        dataframe["ema50"] = ta.EMA(dataframe, timeperiod=50)
        dataframe["ema200"] = ta.EMA(dataframe, timeperiod=200)
        dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)
        dataframe["adx"] = ta.ADX(dataframe, timeperiod=14)
        dataframe["volume_mean20"] = dataframe["volume"].rolling(20).mean()

        # 42 x 4h candles is a seven-day proxy, not a final weekly-box model.
        dataframe["box_high"] = dataframe["high"].rolling(42).max().shift(1)
        dataframe["box_low"] = dataframe["low"].rolling(42).min().shift(1)
        dataframe["box_width_pct"] = (
            (dataframe["box_high"] - dataframe["box_low"])
            / dataframe["box_low"]
            * 100
        )
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        valid_box = dataframe["box_width_pct"].between(10.0, 45.0)
        breakout_volume = dataframe["volume"] > dataframe["volume_mean20"] * 1.1
        long_breakout = dataframe["close"] > (
            dataframe["box_high"] + dataframe["atr"] * 0.15
        )

        dataframe.loc[
            valid_box
            & breakout_volume
            & long_breakout
            & (dataframe["close"] > dataframe["ema200"])
            & (dataframe["ema50"] > dataframe["ema200"])
            & (dataframe["adx"] > 18),
            ["enter_long", "enter_tag"],
        ] = (1, "weekly_box_breakout_long")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (dataframe["close"] < dataframe["ema50"])
            & (dataframe["close"] < dataframe["ema20"]),
            ["exit_long", "exit_tag"],
        ] = (1, "bullish_trend_invalidated")
        return dataframe
