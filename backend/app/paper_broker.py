from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


class PaperBroker:
    """Small persistent long-only paper broker for the UaiTrade MVP.

    This broker fills a confirmed proposal at its proposed entry price. It
    tracks cash, positions, orders, and audit events. It deliberately does not
    contact an exchange or support live execution.
    """

    def __init__(self, db_path: str | Path = "data/uaitrade-paper.db", initial_balance: float = 20.0):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initial_balance = float(initial_balance)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_db(self) -> None:
        with closing(self._connect()) as db:
            with db:
                db.executescript(
                """
                CREATE TABLE IF NOT EXISTS account (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    initial_balance REAL NOT NULL,
                    cash_balance REAL NOT NULL,
                    realized_pnl REAL NOT NULL DEFAULT 0,
                    fees_paid REAL NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY,
                    proposal_id TEXT NOT NULL UNIQUE,
                    pair TEXT NOT NULL,
                    side TEXT NOT NULL,
                    order_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    stop_price REAL NOT NULL,
                    target_price REAL NOT NULL,
                    notional REAL NOT NULL,
                    leverage REAL NOT NULL,
                    fee REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    filled_at TEXT
                );
                CREATE TABLE IF NOT EXISTS positions (
                    id TEXT PRIMARY KEY,
                    order_id TEXT NOT NULL UNIQUE,
                    pair TEXT NOT NULL,
                    side TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    mark_price REAL NOT NULL,
                    stop_price REAL NOT NULL,
                    target_price REAL NOT NULL,
                    leverage REAL NOT NULL,
                    unrealized_pnl REAL NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    opened_at TEXT NOT NULL,
                    closed_at TEXT,
                    close_price REAL,
                    realized_pnl REAL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    entity_id TEXT,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
                existing = db.execute("SELECT id FROM account WHERE id = 1").fetchone()
                if not existing:
                    now = self._now()
                    db.execute(
                    """
                    INSERT INTO account
                    (id, initial_balance, cash_balance, created_at, updated_at)
                    VALUES (1, ?, ?, ?, ?)
                    """,
                    (self.initial_balance, self.initial_balance, now, now),
                )
                    self._event(db, "account_created", "1", {"balance": self.initial_balance})

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _event(db: sqlite3.Connection, event_type: str, entity_id: str | None, payload: dict[str, Any]) -> None:
        db.execute(
            "INSERT INTO events (event_type, entity_id, payload, created_at) VALUES (?, ?, ?, ?)",
            (event_type, entity_id, json.dumps(payload), PaperBroker._now()),
        )

    def account(self) -> dict[str, Any]:
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM account WHERE id = 1").fetchone()
            positions = db.execute(
                "SELECT * FROM positions WHERE status = 'OPEN' ORDER BY opened_at DESC"
            ).fetchall()
        unrealized = sum(float(item["unrealized_pnl"]) for item in positions)
        return {
            "mode": "paper",
            "initial_balance": row["initial_balance"],
            "cash_balance": row["cash_balance"],
            "realized_pnl": row["realized_pnl"],
            "unrealized_pnl": unrealized,
            "equity": row["cash_balance"] + unrealized,
            "fees_paid": row["fees_paid"],
            "open_positions": len(positions),
            "updated_at": row["updated_at"],
        }

    def positions(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT * FROM positions WHERE status = 'OPEN' ORDER BY opened_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def orders(self, limit: int = 50) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT * FROM orders ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def events(self, limit: int = 100) -> list[dict[str, Any]]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def execute_confirmed_proposal(self, proposal: dict[str, Any]) -> dict[str, Any]:
        if proposal.get("status") != "confirmed_for_paper_only":
            raise ValueError("Only confirmed paper proposals may be executed.")
        if proposal.get("side", "BUY") != "BUY":
            raise ValueError("Paper broker only supports long entries.")
        pair = str(proposal["pair"])
        entry = float(proposal["entry"])
        stop = float(proposal["stop"])
        target = float(proposal["target"])
        if not stop < entry < target:
            raise ValueError("Invalid long trade geometry.")
        with closing(self._connect()) as db:
            existing = db.execute(
                "SELECT id FROM orders WHERE proposal_id = ?", (proposal["id"],)
            ).fetchone()
            if existing:
                raise ValueError("This proposal has already been executed.")
            open_position = db.execute(
                "SELECT id FROM positions WHERE status = 'OPEN' AND pair = ?", (pair,)
            ).fetchone()
            if open_position:
                raise ValueError("A paper position for this pair is already open.")

            account = db.execute("SELECT * FROM account WHERE id = 1").fetchone()
            risk_cash = float(account["initial_balance"]) * 0.005
            stop_distance = entry - stop
            quantity = risk_cash / stop_distance
            # Keep the tiny-account MVP realistic and compatible with the
            # documented 0.001 BTC minimum quantity.
            quantity = max(quantity, 0.001)
            notional = quantity * entry
            fee = notional * 0.0006
            if fee >= float(account["cash_balance"]):
                raise ValueError("Insufficient paper cash for estimated entry fee.")
            now = self._now()
            order_id = uuid4().hex
            db.execute(
                """
                INSERT INTO orders
                (id, proposal_id, pair, side, order_type, status, quantity,
                 entry_price, stop_price, target_price, notional, leverage,
                 fee, created_at, filled_at)
                VALUES (?, ?, ?, 'BUY', 'PAPER_MARKET', 'FILLED', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id, proposal["id"], pair, quantity, entry, stop,
                    target, notional, float(proposal.get("leverage", 1)), fee, now, now,
                ),
            )
            position_id = uuid4().hex
            db.execute(
                """
                INSERT INTO positions
                (id, order_id, pair, side, quantity, entry_price, mark_price,
                 stop_price, target_price, leverage, status, opened_at)
                VALUES (?, ?, ?, 'LONG', ?, ?, ?, ?, ?, ?, 'OPEN', ?)
                """,
                (
                    position_id, order_id, pair, quantity, entry, entry, stop,
                    target, float(proposal.get("leverage", 1)), now,
                ),
            )
            db.execute(
                "UPDATE account SET cash_balance = cash_balance - ?, fees_paid = fees_paid + ?, updated_at = ? WHERE id = 1",
                (fee, fee, now),
            )
            self._event(
                db, "paper_order_filled", order_id,
                {"proposal_id": proposal["id"], "position_id": position_id, "quantity": quantity, "fee": fee},
            )
            db.commit()
        return {"order_id": order_id, "position_id": position_id, "status": "paper_order_filled", "fee": fee}

    def mark_price(self, pair: str, price: float) -> list[dict[str, Any]]:
        closed: list[dict[str, Any]] = []
        with closing(self._connect()) as db:
            positions = db.execute(
                "SELECT * FROM positions WHERE status = 'OPEN' AND pair = ?", (pair,)
            ).fetchall()
            now = self._now()
            for position in positions:
                entry = float(position["entry_price"])
                stop = float(position["stop_price"])
                target = float(position["target_price"])
                quantity = float(position["quantity"])
                unrealized = (price - entry) * quantity
                reason = None
                close_price = None
                if price <= stop:
                    reason, close_price = "stop_loss", stop
                elif price >= target:
                    reason, close_price = "take_profit", target
                db.execute(
                    "UPDATE positions SET mark_price = ?, unrealized_pnl = ? WHERE id = ?",
                    (price, unrealized, position["id"]),
                )
                if reason:
                    realized = (close_price - entry) * quantity
                    db.execute(
                        """
                        UPDATE positions SET status = 'CLOSED', closed_at = ?,
                        close_price = ?, realized_pnl = ?, unrealized_pnl = 0
                        WHERE id = ?
                        """,
                        (now, close_price, realized, position["id"]),
                    )
                    db.execute(
                        "UPDATE account SET cash_balance = cash_balance + ?, realized_pnl = realized_pnl + ?, updated_at = ? WHERE id = 1",
                        (realized, realized, now),
                    )
                    self._event(
                        db, "paper_position_closed", position["id"],
                        {"pair": pair, "reason": reason, "close_price": close_price, "realized_pnl": realized},
                    )
                    closed.append({"position_id": position["id"], "reason": reason, "realized_pnl": realized})
            db.commit()
        return closed
