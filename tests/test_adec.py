"""Pruebas unitarias para el motor económico y la base de datos de AdEc."""

import unittest
from adec.database import AdEcDatabase
from adec.economics import (
    calculate_savings_plan,
    distribute_income,
    evaluate_expense,
    format_money,
    get_debt_reminder_banner,
    prioritize_debts,
)


class TestEconomicsEngine(unittest.TestCase):
    def test_format_money(self):
        self.assertEqual(format_money(500), "$500")
        self.assertEqual(format_money(1500000), "$1.500.000")

    def test_evaluate_expense_blocks_leisure_with_debt(self):
        res = evaluate_expense(
            amount=50000,
            category="Ocio",
            total_debt=800000,
            monthly_fixed_total=600000,
        )
        self.assertTrue(res.is_warning)
        self.assertEqual(res.severity, "HIGH")
        self.assertIn("deudas", res.message.lower())

    def test_evaluate_expense_warns_unnecessary_without_debt(self):
        res = evaluate_expense(
            amount=500,
            category="Antojo / Innecesario",
            total_debt=0,
            monthly_fixed_total=500000,
        )
        self.assertTrue(res.is_warning)
        self.assertEqual(res.severity, "MEDIUM")

    def test_evaluate_expense_healthy_essential(self):
        res = evaluate_expense(
            amount=15000,
            category="Alimentación",
            total_debt=300000,
            monthly_fixed_total=500000,
        )
        self.assertFalse(res.is_warning)
        self.assertEqual(res.severity, "OK")

    def test_savings_plan_calculation(self):
        plan = calculate_savings_plan(
            name="Matrimonio",
            current_amount=2400000,
            target_amount=14400000,
            max_months=24,
            total_debt=0,
        )
        self.assertAlmostEqual(plan.remaining_amount, 12000000)
        self.assertAlmostEqual(plan.monthly_quota, 500000)
        self.assertAlmostEqual(plan.biweekly_quota, 250000)
        self.assertAlmostEqual(plan.progress_percent, (2400000 / 14400000) * 100)
        self.assertIn("matrimonio", plan.advice.lower())

    def test_prioritize_debts_avalanche(self):
        debts = [
            {"name": "Amigo", "remaining_amount": 200000, "interest_rate": 0.0},
            {"name": "Tarjeta", "remaining_amount": 500000, "interest_rate": 28.0},
        ]
        ordered = prioritize_debts(debts)
        self.assertEqual(ordered[0]["name"], "Tarjeta")
        banner = get_debt_reminder_banner(debts)
        self.assertIn("Tarjeta", banner)

    def test_distribute_income_with_debt_zeros_leisure(self):
        fixed = [{"name": "Arriendo", "amount": 600000, "active": 1}]
        debts = [{"name": "Tarjeta", "remaining_amount": 400000, "interest_rate": 25.0, "min_payment": 100000}]
        savings = [{"name": "Matrimonio", "current_amount": 0, "target_amount": 12000000, "max_months": 24}]

        res = distribute_income(1500000, fixed, debts, savings)
        self.assertFalse(res.has_deficit)
        self.assertEqual(res.recommended_leisure, 0.0)
        total_allocated = sum(a.amount for a in res.allocations)
        self.assertAlmostEqual(total_allocated, 1500000, delta=2.0)

    def test_distribute_income_without_debt_allows_leisure(self):
        fixed = [{"name": "Arriendo", "amount": 600000, "active": 1}]
        savings = [{"name": "Matrimonio", "current_amount": 0, "target_amount": 12000000, "max_months": 24}]

        res = distribute_income(2000000, fixed, [], savings)
        self.assertFalse(res.has_deficit)
        self.assertGreater(res.recommended_leisure, 0.0)
        total_allocated = sum(a.amount for a in res.allocations)
        self.assertAlmostEqual(total_allocated, 2000000, delta=2.0)


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.db = AdEcDatabase(":memory:")

    def tearDown(self):
        self.db.close()

    def test_crud_and_debt_payment_logs_expense(self):
        self.db.add_expense("Pasaje", "Transporte", 500)
        self.assertEqual(self.db.get_total_expenses(), 500)

        self.db.add_fixed_expense("Internet", 80000, 5)
        self.assertEqual(self.db.get_total_fixed_expenses(), 80000)

        did = self.db.add_debt("Préstamo", 300000, 12.0, 50000)
        self.assertEqual(self.db.get_total_debt(), 300000)
        rem = self.db.pay_debt(did, 100000)
        self.assertEqual(rem, 200000)
        self.assertEqual(self.db.get_total_debt(), 200000)
        # El abono también quedó en la tabla general de gastos
        self.assertEqual(self.db.get_total_expenses(), 100500)

        pid = self.db.add_savings_plan("Matrimonio", 1000000, 10000000, 24)
        new_val = self.db.add_to_savings_plan(pid, 500000)
        self.assertEqual(new_val, 1500000)

    def test_edit_and_auto_delete_paid_debt(self):
        # Editar gasto erróneo
        eid = self.db.add_expense("Café caro", "Ocio", 50000)
        self.db.update_expense(eid, "Almuerzo", "Alimentación", 15000)
        exp = self.db.get_expenses()[0]
        self.assertEqual(exp["description"], "Almuerzo")
        self.assertEqual(exp["category"], "Alimentación")
        self.assertEqual(exp["amount"], 15000)

        # Editar gasto fijo y plan de ahorro
        fid = self.db.add_fixed_expense("Internet", 80000, 5)
        self.db.update_fixed_expense(fid, "Fibra", 90000, 10)
        self.assertEqual(self.db.get_total_fixed_expenses(), 90000)

        pid = self.db.add_savings_plan("Viaje", 100000, 500000, 5)
        self.db.update_savings_plan(pid, "Matrimonio", 200000, 1000000, 24)
        plan = self.db.get_savings_plans()[0]
        self.assertEqual(plan["name"], "Matrimonio")
        self.assertEqual(plan["max_months"], 24)

        # Auto-borrado al saldar deuda completamente
        did = self.db.add_debt("Tarjeta", 100000, 20.0, 20000)
        self.db.update_debt(did, "Tarjeta Oro", 80000, 18.0, 15000)
        rem = self.db.pay_debt(did, 80000)
        self.assertEqual(rem, 0.0)
        self.assertEqual(self.db.get_debts(include_paid=True), [])
        self.assertEqual(self.db.get_total_debt(), 0.0)


if __name__ == "__main__":
    unittest.main()
