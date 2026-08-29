from dataclasses import dataclass
import os
from pathlib import Path


def _load_local_env() -> None:
    env_file = Path(".env")
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_local_env()


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class BotConfig:
    base_url: str = os.getenv("OKEX_BASE_URL", "https://api.ok-ex.io")
    api_key: str = os.getenv("OKEX_API_KEY", "")
    api_secret: str = os.getenv("OKEX_API_SECRET", "")
    symbol: str = os.getenv("OKEX_SYMBOL", "BTC-USDT")
    paper: bool = not _bool("UAI_ENABLE_LIVE_ORDERS")
    live_confirmation: str = os.getenv("UAI_LIVE_CONFIRMATION", "")
    max_leverage: int = int(os.getenv("UAI_MAX_LEVERAGE", "5"))
    account_risk_pct: float = float(os.getenv("UAI_RISK_PER_TRADE_PCT", "0.5"))
    max_risk_pct: float = float(os.getenv("UAI_HARD_MAX_RISK_PCT", "0.75"))
    box_lookback_weeks: int = int(os.getenv("UAI_BOX_LOOKBACK_WEEKS", "12"))
    target_r: float = float(os.getenv("UAI_TARGET_R", "4"))
    assumed_equity_usdt: float = float(os.getenv("UAI_ASSUMED_EQUITY_USDT", "20"))

    def assert_safe(self) -> None:
        if self.max_leverage < 1 or self.max_leverage > 5:
            raise ValueError("UAI_MAX_LEVERAGE must be between 1 and 5 for this bot.")
        if self.account_risk_pct <= 0 or self.account_risk_pct > self.max_risk_pct:
            raise ValueError("Risk per trade must be positive and <= hard max risk.")
        if not self.paper and self.live_confirmation != "I_UNDERSTAND_LIVE_RISK":
            raise RuntimeError(
                "Live orders are locked. Set UAI_LIVE_CONFIRMATION="
                "I_UNDERSTAND_LIVE_RISK only after paper validation."
            )
