"""Motor económico y financiero de AdEc.

Contiene la lógica de negocio para:
- Evaluación de gastos y alertas de "gasto inadecuado" según deudas y presupuesto.
- Cálculo de planes de ahorro basados en capital inicial, meta y plazo máximo.
- Priorización de deudas (Avalancha / Bola de nieve) y recordatorios.
- Distribución inteligente y pedagógica de ingresos pensando en metas a corto
  y largo plazo (como estabilidad financiera y matrimonio en ~2 años).
"""

from dataclasses import dataclass
from typing import List, Dict, Optional


ESSENTIAL_CATEGORIES = {
    "Alimentación",
    "Transporte",
    "Salud",
    "Hogar",
    "Servicios",
    "Educación",
    "Deuda",
}

DISCRETIONARY_CATEGORIES = {
    "Ocio",
    "Antojo / Innecesario",
    "Entretenimiento",
    "Ropa / Lujos",
}

ALL_EXPENSE_CATEGORIES = [
    "Alimentación",
    "Transporte",
    "Hogar",
    "Servicios",
    "Salud",
    "Educación",
    "Deuda",
    "Ocio",
    "Antojo / Innecesario",
    "Otro",
]


def format_money(amount: float) -> str:
    """Formatea un valor numérico como moneda legible con separador de miles."""
    sign = "-" if amount < 0 else ""
    abs_val = abs(amount)
    if abs_val == int(abs_val):
        return f"{sign}${int(abs_val):,}".replace(",", ".")
    return f"{sign}${abs_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@dataclass
class ExpenseEvaluation:
    """Resultado de evaluar un gasto antes o al momento de registrarlo."""

    is_warning: bool
    severity: str  # "OK", "MEDIUM", "HIGH"
    title: str
    message: str
    recommended_action: str


@dataclass
class SavingsPlanCalculation:
    """Cálculo detallado de un plan de ahorro."""

    name: str
    current_amount: float
    target_amount: float
    remaining_amount: float
    max_months: int
    monthly_quota: float
    biweekly_quota: float
    weekly_quota: float
    daily_quota: float
    progress_percent: float
    advice: str


@dataclass
class AllocationItem:
    """Un rubro dentro de la distribución recomendada de un ingreso."""

    category: str
    amount: float
    percentage: float
    reason: str


@dataclass
class IncomeDistributionResult:
    """Resultado completo de la distribución de un ingreso."""

    income_amount: float
    allocations: List[AllocationItem]
    summary_lesson: str
    has_deficit: bool
    recommended_leisure: float


def evaluate_expense(
    amount: float,
    category: str,
    total_debt: float,
    monthly_fixed_total: float,
    recommended_leisure_budget: Optional[float] = None,
    spent_leisure_this_month: float = 0.0,
) -> ExpenseEvaluation:
    """Evalúa si un gasto es saludable o inadecuado según la situación financiera."""
    if amount <= 0:
        return ExpenseEvaluation(
            is_warning=True,
            severity="HIGH",
            title="Monto inválido",
            message="El monto del gasto debe ser mayor a cero.",
            recommended_action="Ingresa un valor positivo.",
        )

    is_discretionary = category in DISCRETIONARY_CATEGORIES
    is_unnecessary = category == "Antojo / Innecesario"

    # Regla 1: Si tiene deudas activas y quiere gastar en ocio o antojos -> Alerta ALTA
    if total_debt > 0 and is_discretionary:
        return ExpenseEvaluation(
            is_warning=True,
            severity="HIGH",
            title="¡Cuidado! Prioriza tus deudas primero",
            message=(
                f"Estás intentando registrar {format_money(amount)} en '{category}', "
                f"pero aún tienes deudas activas por {format_money(total_debt)}.\n\n"
                "Principio económico: Cada peso que gastas hoy en ocio o antojos es dinero "
                "que deja de pagar intereses y retrasa el día en que serás libre de deudas."
            ),
            recommended_action=(
                "Evita este gasto y destina ese dinero a abonar a tu deuda prioritaria."
            ),
        )

    # Regla 2: Gasto en "Antojo / Innecesario" incluso sin deudas
    if is_unnecessary:
        return ExpenseEvaluation(
            is_warning=True,
            severity="MEDIUM",
            title="Atención: Gasto hormiga / innecesario",
            message=(
                f"Registraste {format_money(amount)} como '{category}'.\n\n"
                "Pequeños gastos repetitivos (como $500 o más en antojos diarios) erosionan "
                "tu capacidad de ahorro a 2 años para tus metas importantes como tu matrimonio."
            ),
            recommended_action=(
                "Pregúntate si realmente lo necesitas hoy o si prefieres sumarlo a tu ahorro."
            ),
        )

    # Regla 3: Excede presupuesto de ocio calculado en el último ingreso
    if (
        category == "Ocio"
        and recommended_leisure_budget is not None
        and (spent_leisure_this_month + amount) > recommended_leisure_budget
    ):
        exceso = (spent_leisure_this_month + amount) - recommended_leisure_budget
        return ExpenseEvaluation(
            is_warning=True,
            severity="MEDIUM",
            title="Presupuesto de ocio excedido",
            message=(
                f"Con este gasto de {format_money(amount)}, tu ocio del periodo suma "
                f"{format_money(spent_leisure_this_month + amount)}, superando tu límite "
                f"saludable de {format_money(recommended_leisure_budget)} por {format_money(exceso)}.\n\n"
                "Cuidar este tope protege tus gastos fijos y tu plan de ahorro."
            ),
            recommended_action=(
                "Pospón este gasto para el próximo ingreso o compénsalo reduciendo otros variables."
            ),
        )

    # Regla 4: Gasto alto comparado con gastos fijos cuando hay deuda
    if total_debt > 0 and category == "Otro" and amount >= max(50000.0, monthly_fixed_total * 0.15):
        return ExpenseEvaluation(
            is_warning=True,
            severity="MEDIUM",
            title="Revisa este gasto mientras tengas deudas",
            message=(
                f"Vas a registrar {format_money(amount)} en 'Otro' teniendo deudas por "
                f"{format_money(total_debt)}. Asegúrate de que sea un gasto estrictamente necesario."
            ),
            recommended_action="Verifica que no comprometa tus obligaciones fijas ni tus cuotas.",
        )

    return ExpenseEvaluation(
        is_warning=False,
        severity="OK",
        title="Gasto saludable",
        message=f"Gasto en '{category}' por {format_money(amount)} dentro de parámetros normales.",
        recommended_action="Registro aprobado.",
    )


def calculate_savings_plan(
    name: str,
    current_amount: float,
    target_amount: float,
    max_months: int,
    total_debt: float = 0.0,
) -> SavingsPlanCalculation:
    """Calcula un plan de ahorro detallado según capital actual, meta y tiempo máximo."""
    if max_months <= 0:
        raise ValueError("El tiempo máximo en meses debe ser mayor a 0.")
    if target_amount <= 0:
        raise ValueError("La meta de ahorro debe ser mayor a 0.")
    if current_amount < 0:
        raise ValueError("El dinero actual no puede ser negativo.")

    remaining = max(0.0, target_amount - current_amount)
    monthly = remaining / max_months
    biweekly = remaining / (max_months * 2)
    weekly = remaining / (max_months * 4.33)
    daily = remaining / (max_months * 30)
    progress = min(100.0, (current_amount / target_amount) * 100.0)

    if remaining == 0:
        advice = (
            "¡Felicidades! Ya alcanzaste el 100% de esta meta. "
            "Mantén este capital en una cuenta separada o de bajo riesgo para no gastarlo."
        )
    elif total_debt > 0:
        advice = (
            f"Consejo del Economista: Para lograr '{name}' en {max_months} meses necesitas "
            f"apartar {format_money(monthly)}/mes ({format_money(daily)}/día). "
            f"Sin embargo, tienes deudas por {format_money(total_debt)}: mantén un pequeño "
            "colchón de emergencia, pero prioriza liquidar las deudas con mayor interés antes "
            "de acelerar ahorros no urgentes."
        )
    elif max_months >= 18:
        advice = (
            f"Horizonte de mediano/largo plazo ({max_months} meses): ideal para metas como tu "
            f"matrimonio o patrimonio. Necesitas {format_money(monthly)} al mes "
            f"({format_money(biweekly)} quincenales). Automatiza este apartado apenas recibas "
            "tu pago para que no dependa de lo que 'sobre' a fin de mes."
        )
    else:
        advice = (
            f"Meta de corto plazo ({max_months} meses): requiere disciplina semanal de "
            f"{format_money(weekly)}. Evita gastos hormiga diarios para cumplir la cuota de "
            f"{format_money(daily)}/día."
        )

    return SavingsPlanCalculation(
        name=name,
        current_amount=current_amount,
        target_amount=target_amount,
        remaining_amount=remaining,
        max_months=max_months,
        monthly_quota=monthly,
        biweekly_quota=biweekly,
        weekly_quota=weekly,
        daily_quota=daily,
        progress_percent=progress,
        advice=advice,
    )


def prioritize_debts(debts: List[Dict]) -> List[Dict]:
    """Ordena deudas activas usando método Avalancha (mayor tasa) y Bola de Nieve como desempate."""
    active = [d for d in debts if d.get("remaining_amount", 0) > 0]
    return sorted(
        active,
        key=lambda d: (-float(d.get("interest_rate", 0.0)), float(d.get("remaining_amount", 0.0))),
    )


def get_debt_reminder_banner(debts: List[Dict]) -> str:
    """Genera el mensaje recordatorio constante de deudas activas."""
    ordered = prioritize_debts(debts)
    if not ordered:
        return (
            "✅ Estás libre de deudas. ¡Excelente trabajo! Ahora puedes acelerar tu ahorro "
            "para tus metas (como tu matrimonio) y disfrutar ocio responsable."
        )
    total = sum(float(d["remaining_amount"]) for d in ordered)
    top = ordered[0]
    return (
        f"🚨 RECORDATORIO: Tienes {len(ordered)} deuda(s) por {format_money(total)}. "
        f"Sal de TODAS antes de gastar en ocio. Prioridad #1: '{top['name']}' "
        f"({format_money(float(top['remaining_amount']))})."
    )


def distribute_income(
    income_amount: float,
    fixed_expenses: List[Dict],
    debts: List[Dict],
    savings_plans: List[Dict],
) -> IncomeDistributionResult:
    """Distribuye un ingreso recién recibido y explica pedagógicamente cada decisión.

    Prioridad económica aplicada:
    1. Supervivencia y obligaciones fijas (Gastos Fijos).
    2. Servicio de deuda (mínimos obligatorios + abono acelerado si hay deudas).
    3. Ahorro programado (metas activas / fondo de emergencia / meta matrimonio ~2 años).
    4. Gastos variables esenciales (alimentación diaria, transporte variable).
    5. Ocio responsable (0% o muy restringido si hay deudas; saludable si no hay deudas).
    """
    if income_amount <= 0:
        raise ValueError("El ingreso debe ser mayor a cero.")

    total_fixed = sum(float(f.get("amount", 0.0)) for f in fixed_expenses if f.get("active", 1))
    ordered_debts = prioritize_debts(debts)
    total_debt = sum(float(d["remaining_amount"]) for d in ordered_debts)
    total_min_debt = sum(
        min(float(d.get("min_payment", 0.0)), float(d["remaining_amount"]))
        for d in ordered_debts
    )

    # Cuota mensual requerida de planes de ahorro activos
    total_savings_quota = 0.0
    for s in savings_plans:
        rem = max(0.0, float(s.get("target_amount", 0.0)) - float(s.get("current_amount", 0.0)))
        months = max(1, int(s.get("max_months", 1)))
        if rem > 0:
            total_savings_quota += rem / months

    remaining = income_amount
    allocations: List[AllocationItem] = []

    def add_alloc(cat: str, amt: float, reason: str) -> None:
        pct = (amt / income_amount) * 100.0 if income_amount > 0 else 0.0
        allocations.append(
            AllocationItem(category=cat, amount=round(amt, 2), percentage=round(pct, 1), reason=reason)
        )

    # 1. Gastos Fijos
    if total_fixed > 0:
        fixed_alloc = min(remaining, total_fixed)
        remaining -= fixed_alloc
        if fixed_alloc < total_fixed:
            deficit = total_fixed - fixed_alloc
            add_alloc(
                "Gastos Fijos Necesarios",
                fixed_alloc,
                f"Tus gastos fijos suman {format_money(total_fixed)}, pero este ingreso solo cubre "
                f"{format_money(fixed_alloc)} (faltan {format_money(deficit)}). Prioriza vivienda, "
                "servicios y comida básica; elimina cualquier gasto no esencial.",
            )
            add_alloc(
                "Ocio / Libre Disposición",
                0.0,
                "Se asigna $0 a ocio porque tus ingresos actuales no alcanzan a cubrir tus gastos fijos.",
            )
            return IncomeDistributionResult(
                income_amount=income_amount,
                allocations=allocations,
                summary_lesson=(
                    "Lección económica: Estás en déficit operativo frente a tus gastos fijos. "
                    "Antes de ahorrar o gastar en ocio, necesitas cubrir tus necesidades básicas "
                    "y revisar qué gasto fijo puedes reducir o renegociar."
                ),
                has_deficit=True,
                recommended_leisure=0.0,
            )
        else:
            add_alloc(
                "Gastos Fijos Necesarios",
                fixed_alloc,
                f"Cubre el 100% de tus {len([f for f in fixed_expenses if f.get('active', 1)])} gastos "
                "fijos registrados. Asegurar primero los costos fijos evita moras y estrés financiero.",
            )

    # 2. Deudas
    if total_debt > 0:
        # Cubrir mínimos + 45% del excedente para acelerar salida de deudas
        min_alloc = min(remaining, total_min_debt)
        remaining -= min_alloc
        extra_debt = min(remaining * 0.45, max(0.0, total_debt - min_alloc))
        remaining -= extra_debt
        debt_alloc = min_alloc + extra_debt
        top_debt_name = ordered_debts[0]["name"]
        add_alloc(
            "Pago y Abono a Deudas",
            debt_alloc,
            f"Tienes {format_money(total_debt)} en deudas. Se destinan {format_money(min_alloc)} "
            f"a cuotas mínimas y {format_money(extra_debt)} de abono extra a '{top_debt_name}' "
            "(tu deuda prioritaria). Salir de deudas rápido equivale a ganar su tasa de interés.",
        )

    # 3. Ahorro (Corto y Largo Plazo / Matrimonio)
    if remaining > 0:
        if total_savings_quota > 0:
            # Si hay deudas, no descapitalizar todo en ahorro pero sí mantener hábito (máx 25% del restante)
            cap = remaining * (0.25 if total_debt > 0 else 0.45)
            savings_alloc = min(total_savings_quota, cap)
            savings_reason = (
                f"Apartado para tus planes de ahorro activos (cuota objetivo total: "
                f"{format_money(total_savings_quota)}/mes). "
                + (
                    "Se modera temporalmente mientras terminas de pagar tus deudas."
                    if total_debt > 0
                    else "Págate a ti mismo primero: asegurar este ahorro protege tu meta a 2 años."
                )
            )
        else:
            # Regla pedagógica: 15% si sin deudas, 5% fondo emergencia mínimo si hay deudas
            rate = 0.05 if total_debt > 0 else 0.18
            savings_alloc = remaining * rate
            savings_reason = (
                "Fondo de emergencia base (5%) para evitar volver a endeudarte ante un imprevisto."
                if total_debt > 0
                else "Regla de oro (18%): al no tener deudas, construyes tu fondo de estabilidad y "
                "tu capital futuro (ideal para tu proyecto de matrimonio en ~2 años)."
            )
        remaining -= savings_alloc
        add_alloc("Ahorro y Metas Futuras", savings_alloc, savings_reason)

    # 4. Gastos Variables Esenciales vs 5. Ocio
    recommended_leisure = 0.0
    if remaining > 0:
        if total_debt > 0:
            # Con deudas, casi todo el sobrante va a variables esenciales; ocio = 0% (o máx 3% simbólico si sobra mucho)
            leisure_alloc = 0.0
            essential_var = remaining
            add_alloc(
                "Gastos Variables Esenciales",
                essential_var,
                "Dinero para alimentación diaria, transporte y salud del periodo. Si te sobra al final "
                "del mes, úsalo como abono extra a tus deudas.",
            )
            add_alloc(
                "Ocio / Entretenimiento",
                leisure_alloc,
                "Se asigna $0 a ocio porque tienes deudas activas. Es un sacrificio temporal: "
                "cada peso que no gastes en ocio hoy te acerca más rápido a vivir sin deudas.",
            )
        else:
            # Sin deudas: 70% del restante para variables esenciales / imprevistos, 30% (tope ~12-15% del ingreso) para ocio sano
            leisure_alloc = min(remaining * 0.30, income_amount * 0.15)
            essential_var = remaining - leisure_alloc
            recommended_leisure = leisure_alloc
            add_alloc(
                "Gastos Variables Esenciales",
                essential_var,
                "Cubre alimentación, transporte y gastos cotidianos necesarios con margen de seguridad.",
            )
            add_alloc(
                "Ocio Responsable",
                leisure_alloc,
                f"Al estar libre de deudas y con tu ahorro cubierto, puedes disfrutar hasta "
                f"{format_money(leisure_alloc)} sin culpa. Si gastas menos, ¡súmalo a tu meta de matrimonio!",
            )

    if total_debt > 0:
        summary_lesson = (
            "Principio clave de hoy: 'Primero las obligaciones y la libertad de deudas'. "
            "Mientras existan deudas, tu presupuesto entra en modo disciplinado (ocio en $0) "
            "para salir de ellas lo antes posible y luego poder ahorrar fuerte para tu matrimonio."
        )
    else:
        summary_lesson = (
            "Principio clave de hoy: 'Págate a ti mismo primero'. "
            "Sin deudas, tu ingreso cubre: 1) Gastos Fijos, 2) Ahorro para tus metas a 2 años, "
            "3) Variables necesarios y 4) Ocio sano con tope definido."
        )

    return IncomeDistributionResult(
        income_amount=income_amount,
        allocations=allocations,
        summary_lesson=summary_lesson,
        has_deficit=False,
        recommended_leisure=round(recommended_leisure, 2),
    )
