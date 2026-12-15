"""Capa de persistencia local en SQLite para AdEc."""

import sqlite3
from datetime import datetime
from typing import List, Dict, Optional


class AdEcDatabase:
    """Gestiona la base de datos SQLite local de gastos, fijos, deudas, ahorros e ingresos."""

    def __init__(self, db_path: str = "adec_data.db") -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                was_warned INTEGER DEFAULT 0
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS fixed_expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                amount REAL NOT NULL,
                due_day INTEGER DEFAULT 1,
                active INTEGER DEFAULT 1
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS debts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                total_amount REAL NOT NULL,
                remaining_amount REAL NOT NULL,
                interest_rate REAL DEFAULT 0.0,
                min_payment REAL DEFAULT 0.0,
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS savings_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                current_amount REAL NOT NULL,
                target_amount REAL NOT NULL,
                max_months INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS income_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                recommended_leisure REAL DEFAULT 0.0,
                lesson TEXT NOT NULL
            )
            """
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # --- GASTOS GENERALES ---
    def add_expense(
        self, description: str, category: str, amount: float, was_warned: bool = False
    ) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO expenses (date, description, category, amount, was_warned) VALUES (?, ?, ?, ?, ?)",
            (now, description.strip() or category, category, float(amount), 1 if was_warned else 0),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_expenses(self, limit: int = 100) -> List[Dict]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM expenses ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in cur.fetchall()]

    def update_expense(self, expense_id: int, description: str, category: str, amount: float) -> None:
        self.conn.execute(
            "UPDATE expenses SET description = ?, category = ?, amount = ? WHERE id = ?",
            (description.strip() or category, category, float(amount), expense_id),
        )
        self.conn.commit()

    def delete_expense(self, expense_id: int) -> None:
        self.conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        self.conn.commit()

    def get_total_expenses(self) -> float:
        cur = self.conn.cursor()
        cur.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM expenses")
        return float(cur.fetchone()["total"])

    def get_leisure_spent_current_month(self) -> float:
        month_prefix = datetime.now().strftime("%Y-%m")
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE date LIKE ? AND category IN ('Ocio', 'Antojo / Innecesario', 'Entretenimiento', 'Ropa / Lujos')
            """,
            (f"{month_prefix}%",),
        )
        return float(cur.fetchone()["total"])

    # --- GASTOS FIJOS ---
    def add_fixed_expense(self, name: str, amount: float, due_day: int = 1) -> int:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO fixed_expenses (name, amount, due_day, active) VALUES (?, ?, ?, 1)",
            (name.strip(), float(amount), int(due_day)),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_fixed_expenses(self) -> List[Dict]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM fixed_expenses ORDER BY due_day ASC, id DESC")
        return [dict(r) for r in cur.fetchall()]

    def update_fixed_expense(self, fixed_id: int, name: str, amount: float, due_day: int = 1) -> None:
        self.conn.execute(
            "UPDATE fixed_expenses SET name = ?, amount = ?, due_day = ? WHERE id = ?",
            (name.strip(), float(amount), int(due_day), fixed_id),
        )
        self.conn.commit()

    def delete_fixed_expense(self, fixed_id: int) -> None:
        self.conn.execute("DELETE FROM fixed_expenses WHERE id = ?", (fixed_id,))
        self.conn.commit()

    def get_total_fixed_expenses(self) -> float:
        cur = self.conn.cursor()
        cur.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM fixed_expenses WHERE active = 1")
        return float(cur.fetchone()["total"])

    # --- DEUDAS ---
    def add_debt(
        self, name: str, total_amount: float, interest_rate: float = 0.0, min_payment: float = 0.0
    ) -> int:
        now = datetime.now().strftime("%Y-%m-%d")
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO debts (name, total_amount, remaining_amount, interest_rate, min_payment, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                name.strip(),
                float(total_amount),
                float(total_amount),
                float(interest_rate),
                float(min_payment),
                now,
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_debts(self, include_paid: bool = True) -> List[Dict]:
        cur = self.conn.cursor()
        if include_paid:
            cur.execute("SELECT * FROM debts ORDER BY remaining_amount DESC, interest_rate DESC")
        else:
            cur.execute(
                "SELECT * FROM debts WHERE remaining_amount > 0 ORDER BY interest_rate DESC, remaining_amount ASC"
            )
        return [dict(r) for r in cur.fetchall()]

    def pay_debt(self, debt_id: int, payment_amount: float) -> float:
        cur = self.conn.cursor()
        cur.execute("SELECT remaining_amount, name FROM debts WHERE id = ?", (debt_id,))
        row = cur.fetchone()
        if not row:
            return 0.0
        new_rem = max(0.0, float(row["remaining_amount"]) - float(payment_amount))
        # También lo registramos como gasto en Deuda para trazabilidad en tabla general
        if payment_amount > 0:
            self.add_expense(f"Abono deuda: {row['name']}", "Deuda", float(payment_amount), False)
        if new_rem <= 0:
            # Si se salda completamente, se borra automáticamente
            cur.execute("DELETE FROM debts WHERE id = ?", (debt_id,))
        else:
            cur.execute("UPDATE debts SET remaining_amount = ? WHERE id = ?", (new_rem, debt_id))
        self.conn.commit()
        return new_rem

    def update_debt(
        self,
        debt_id: int,
        name: str,
        remaining_amount: float,
        interest_rate: float = 0.0,
        min_payment: float = 0.0,
    ) -> None:
        if remaining_amount <= 0:
            self.delete_debt(debt_id)
            return
        self.conn.execute(
            """
            UPDATE debts
            SET name = ?, remaining_amount = ?, interest_rate = ?, min_payment = ?
            WHERE id = ?
            """,
            (name.strip(), float(remaining_amount), float(interest_rate), float(min_payment), debt_id),
        )
        self.conn.commit()

    def delete_debt(self, debt_id: int) -> None:
        self.conn.execute("DELETE FROM debts WHERE id = ?", (debt_id,))
        self.conn.commit()

    def get_total_debt(self) -> float:
        cur = self.conn.cursor()
        cur.execute("SELECT COALESCE(SUM(remaining_amount), 0) AS total FROM debts")
        return float(cur.fetchone()["total"])

    # --- PLANES DE AHORRO ---
    def add_savings_plan(
        self, name: str, current_amount: float, target_amount: float, max_months: int
    ) -> int:
        now = datetime.now().strftime("%Y-%m-%d")
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO savings_plans (name, current_amount, target_amount, max_months, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name.strip(), float(current_amount), float(target_amount), int(max_months), now),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_savings_plans(self) -> List[Dict]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM savings_plans ORDER BY id DESC")
        return [dict(r) for r in cur.fetchall()]

    def add_to_savings_plan(self, plan_id: int, amount: float) -> float:
        cur = self.conn.cursor()
        cur.execute("SELECT current_amount FROM savings_plans WHERE id = ?", (plan_id,))
        row = cur.fetchone()
        if not row:
            return 0.0
        new_val = float(row["current_amount"]) + float(amount)
        cur.execute("UPDATE savings_plans SET current_amount = ? WHERE id = ?", (new_val, plan_id))
        self.conn.commit()
        return new_val

    def update_savings_plan(
        self, plan_id: int, name: str, current_amount: float, target_amount: float, max_months: int
    ) -> None:
        self.conn.execute(
            """
            UPDATE savings_plans
            SET name = ?, current_amount = ?, target_amount = ?, max_months = ?
            WHERE id = ?
            """,
            (name.strip(), float(current_amount), float(target_amount), int(max_months), plan_id),
        )
        self.conn.commit()

    def delete_savings_plan(self, plan_id: int) -> None:
        self.conn.execute("DELETE FROM savings_plans WHERE id = ?", (plan_id,))
        self.conn.commit()

    # --- INGRESOS ---
    def log_income(self, amount: float, recommended_leisure: float, lesson: str) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO income_logs (date, amount, recommended_leisure, lesson) VALUES (?, ?, ?, ?)",
            (now, float(amount), float(recommended_leisure), lesson),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_latest_recommended_leisure(self) -> Optional[float]:
        cur = self.conn.cursor()
        cur.execute("SELECT recommended_leisure FROM income_logs ORDER BY id DESC LIMIT 1")
        row = cur.fetchone()
        return float(row["recommended_leisure"]) if row else None

    def get_income_logs(self, limit: int = 20) -> List[Dict]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM income_logs ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in cur.fetchall()]

    def delete_income_log(self, log_id: int) -> None:
        self.conn.execute("DELETE FROM income_logs WHERE id = ?", (log_id,))
        self.conn.commit()
