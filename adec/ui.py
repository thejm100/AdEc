"""Interfaz gráfica móvil de AdEc construida con Kivy."""

import os
from typing import Optional
from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from adec.database import AdEcDatabase
from adec.economics import (
    ALL_EXPENSE_CATEGORIES,
    calculate_savings_plan,
    distribute_income,
    evaluate_expense,
    format_money,
    get_debt_reminder_banner,
    prioritize_debts,
)

# Paleta moderna Fintech Oscura
BG_DARK = (0.07, 0.09, 0.12, 1)
CARD_BG = (0.12, 0.15, 0.20, 1)
CARD_ALT = (0.15, 0.19, 0.25, 1)
PRIMARY = (0.08, 0.68, 0.45, 1)       # Verde esmeralda
ACCENT_BLUE = (0.20, 0.52, 0.88, 1)
WARN_AMBER = (0.85, 0.58, 0.10, 1)
DANGER_RED = (0.82, 0.24, 0.24, 1)
TEXT_MAIN = (0.95, 0.97, 0.99, 1)
TEXT_MUTED = (0.68, 0.74, 0.82, 1)
NAV_BG = (0.05, 0.06, 0.09, 1)


def _set_bg(widget, color, radius=0):
    """Dibuja un fondo sólido o redondeado sobre un widget Kivy."""
    with widget.canvas.before:
        Color(*color)
        if radius > 0:
            rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(radius)])
        else:
            rect = Rectangle(pos=widget.pos, size=widget.size)

    def _update(instance, _value):
        rect.pos = instance.pos
        rect.size = instance.size

    widget.bind(pos=_update, size=_update)
    return rect


def _wrapped_label(text="", font_size=14, color=TEXT_MAIN, bold=False, halign="left"):
    """Crea un Label que ajusta automáticamente su altura al texto envuelto."""
    lbl = Label(
        text=text,
        font_size=dp(font_size),
        color=color,
        bold=bold,
        halign=halign,
        valign="top",
        size_hint_y=None,
    )

    def _sync_size(instance, _val):
        instance.text_size = (max(dp(40), instance.width), None)
        instance.texture_update()
        instance.height = max(dp(20), instance.texture_size[1] + dp(4))

    lbl.bind(width=_sync_size, text=_sync_size)
    return lbl


def _styled_input(hint, input_filter=None):
    return TextInput(
        hint_text=hint,
        multiline=False,
        input_filter=input_filter,
        size_hint_y=None,
        height=dp(42),
        background_color=(0.18, 0.22, 0.28, 1),
        foreground_color=TEXT_MAIN,
        hint_text_color=TEXT_MUTED,
        cursor_color=PRIMARY,
        padding=[dp(10), dp(10)],
        font_size=dp(14),
    )


def _styled_btn(text, bg_color=PRIMARY, height=42, font_size=14):
    btn = Button(
        text=text,
        size_hint_y=None,
        height=dp(height),
        background_normal="",
        background_color=bg_color,
        color=TEXT_MAIN,
        bold=True,
        font_size=dp(font_size),
    )
    return btn


def _parse_number(value_str: str, default=None):
    """Parsea números aceptando separadores o decimales simples."""
    raw = (value_str or "").strip().replace(" ", "")
    if not raw:
        return default
    # Si tiene coma y punto, o solo coma, normalizar
    if "," in raw and "." not in raw:
        raw = raw.replace(",", ".")
    elif "," in raw and "." in raw:
        raw = raw.replace(",", "")
    try:
        return float(raw)
    except ValueError:
        return default


def _make_hamburger_button(on_release_cb):
    """Crea un botón estilo menú hamburguesa con 3 líneas dibujadas en canvas."""
    btn = Button(
        text="",
        size_hint=(None, None),
        size=(dp(40), dp(36)),
        background_normal="",
        background_color=CARD_BG,
    )

    def _draw_bars(instance, _val):
        instance.canvas.after.clear()
        with instance.canvas.after:
            Color(*TEXT_MAIN)
            bar_w = dp(20)
            bar_h = dp(2.6)
            x = instance.x + (instance.width - bar_w) / 2.0
            cy = instance.center_y
            for offset in (dp(6), 0, -dp(6)):
                RoundedRectangle(
                    pos=(x, cy + offset - bar_h / 2.0),
                    size=(bar_w, bar_h),
                    radius=[dp(1.5)],
                )

    btn.bind(pos=_draw_bars, size=_draw_bars, on_release=on_release_cb)
    return btn


class AdEcApp(App):
    """Aplicación principal AdEc (Administración Económica)."""

    TAB_TITLES = {
        "general": "General (Gastos)",
        "income": "Ingresos y Distribución",
        "fixed": "Gastos Fijos",
        "debts": "Deudas",
        "savings": "Planes de Ahorro",
    }

    def __init__(self, db_path: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        self._custom_db_path = db_path
        self.db: AdEcDatabase = None  # type: ignore
        self.current_tab = "general"
        self.menu_modal: Optional[ModalView] = None

    def build(self):
        self.title = "AdEc - Administración Económica"
        Window.clearcolor = BG_DARK
        # Tamaño móvil cómodo al probar en PC (en Android ocupa pantalla completa)
        if Window.width > 600:
            Window.size = (420, 780)

        if self._custom_db_path:
            db_file = self._custom_db_path
        else:
            os.makedirs(self.user_data_dir, exist_ok=True)
            db_file = os.path.join(self.user_data_dir, "adec_data.db")
        self.db = AdEcDatabase(db_file)

        root = BoxLayout(orientation="vertical")
        _set_bg(root, BG_DARK)

        # --- HEADER CON MENÚ HAMBURGUESA ---
        header = BoxLayout(orientation="vertical", size_hint_y=None, padding=[dp(12), dp(8)], spacing=dp(6))
        header.bind(minimum_height=header.setter("height"))
        _set_bg(header, NAV_BG)

        title_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(10))
        menu_btn = _make_hamburger_button(self._open_hamburger_menu)
        self.header_title_lbl = Label(
            text="AdEc  •  General (Gastos)",
            font_size=dp(16),
            bold=True,
            color=PRIMARY,
            halign="left",
            valign="middle",
        )
        self.header_title_lbl.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))
        title_row.add_widget(menu_btn)
        title_row.add_widget(self.header_title_lbl)
        header.add_widget(title_row)

        self.banner_lbl = _wrapped_label("", font_size=12, color=TEXT_MAIN, bold=True)
        self.banner_box = BoxLayout(size_hint_y=None, padding=[dp(8), dp(6)])
        self.banner_box.bind(minimum_height=self.banner_box.setter("height"))
        self.banner_box.add_widget(self.banner_lbl)
        header.add_widget(self.banner_box)
        root.add_widget(header)

        # --- CONTENEDOR PRINCIPAL ---
        self.content_area = BoxLayout(orientation="vertical", padding=[dp(10), dp(8)])
        root.add_widget(self.content_area)

        self.refresh_banner()
        self.switch_tab("general")
        return root

    def _open_hamburger_menu(self, _instance):
        """Abre el menú lateral estilo hamburguesa con todas las secciones."""
        drawer = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(8))
        _set_bg(drawer, NAV_BG)

        drawer.add_widget(_wrapped_label("AdEc", font_size=22, bold=True, color=PRIMARY))
        drawer.add_widget(
            _wrapped_label("Administración Económica", font_size=12, color=TEXT_MUTED)
        )
        drawer.add_widget(Widget(size_hint_y=None, height=dp(8)))

        active_debts = len(self.db.get_debts(include_paid=False))
        debt_label = f"Deudas ({active_debts})" if active_debts > 0 else "Deudas (0)"

        items = [
            ("general", "General  —  Registro y Tabla"),
            ("income", "Ingresos  —  Cómo distribuir"),
            ("fixed", "Gastos Fijos  —  Mensuales"),
            ("debts", debt_label),
            ("savings", "Ahorros  —  Planes y Metas"),
        ]

        modal = ModalView(
            size_hint=(0.76, 1.0),
            pos_hint={"x": 0, "y": 0},
            background_color=(0, 0, 0, 0.55),
        )

        for key, label in items:
            is_active = self.current_tab == key
            btn = _styled_btn(
                label,
                bg_color=PRIMARY if is_active else CARD_BG,
                height=46,
                font_size=14,
            )
            btn.halign = "left"

            def _select(_b, k=key):
                modal.dismiss()
                self.switch_tab(k)

            btn.bind(on_release=_select)
            drawer.add_widget(btn)

        drawer.add_widget(Widget())
        close_btn = _styled_btn("Cerrar menú", bg_color=CARD_ALT, height=40, font_size=13)
        close_btn.bind(on_release=modal.dismiss)
        drawer.add_widget(close_btn)

        modal.add_widget(drawer)
        modal.open()

    def on_stop(self):
        if self.db:
            self.db.close()

    def refresh_banner(self):
        debts = self.db.get_debts(include_paid=False)
        msg = get_debt_reminder_banner(debts)
        self.banner_lbl.text = msg
        self.banner_box.canvas.before.clear()
        bg = (0.45, 0.14, 0.14, 1) if debts else (0.08, 0.30, 0.22, 1)
        _set_bg(self.banner_box, bg, radius=6)

    def switch_tab(self, tab_key: str):
        self.current_tab = tab_key
        if hasattr(self, "header_title_lbl"):
            self.header_title_lbl.text = f"AdEc  •  {self.TAB_TITLES.get(tab_key, tab_key)}"

        self.content_area.clear_widgets()
        if tab_key == "general":
            self._build_general_tab()
        elif tab_key == "income":
            self._build_income_tab()
        elif tab_key == "fixed":
            self._build_fixed_tab()
        elif tab_key == "debts":
            self._build_debts_tab()
        elif tab_key == "savings":
            self._build_savings_tab()

    def _show_message_popup(self, title: str, message: str, color=PRIMARY):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        lbl = _wrapped_label(message, font_size=14, color=TEXT_MAIN)
        scroll = ScrollView(size_hint_y=1)
        scroll.add_widget(lbl)
        box.add_widget(scroll)
        btn = _styled_btn("Entendido", bg_color=color)
        box.add_widget(btn)
        popup = Popup(title=title, content=box, size_hint=(0.9, 0.52))
        btn.bind(on_release=popup.dismiss)
        popup.open()

    # =========================================================================
    # 1. SECCIÓN GENERAL (Registro rápido + Tabla de gastos)
    # =========================================================================
    def _build_general_tab(self):
        layout = BoxLayout(orientation="vertical", spacing=dp(8))

        # Tarjeta de registro rápido
        form = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(6))
        form.bind(minimum_height=form.setter("height"))
        _set_bg(form, CARD_BG, radius=8)

        form.add_widget(_wrapped_label("Registro Rápido de Gasto", font_size=15, bold=True, color=PRIMARY))

        row1 = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.exp_amount = _styled_input("Monto (ej: 500)", input_filter="float")
        self.exp_amount.size_hint_x = 0.42
        self.exp_cat = Spinner(
            text="Alimentación",
            values=ALL_EXPENSE_CATEGORIES,
            size_hint_y=None,
            height=dp(42),
            size_hint_x=0.58,
            background_normal="",
            background_color=(0.20, 0.25, 0.33, 1),
            color=TEXT_MAIN,
            font_size=dp(13),
        )
        row1.add_widget(self.exp_amount)
        row1.add_widget(self.exp_cat)
        form.add_widget(row1)

        self.exp_desc = _styled_input("Descripción corta (ej: Café, Bus, Almuerzo)")
        form.add_widget(self.exp_desc)

        add_btn = _styled_btn("+ Guardar en Tabla", bg_color=PRIMARY)
        add_btn.bind(on_release=self._on_add_expense)
        form.add_widget(add_btn)
        layout.add_widget(form)

        # Resumen + Cabecera de Tabla
        total_spent = self.db.get_total_expenses()
        summary = _wrapped_label(
            f"Tabla General de Gastos  |  Total acumulado: {format_money(total_spent)}",
            font_size=13,
            bold=True,
            color=TEXT_MUTED,
        )
        layout.add_widget(summary)

        header_row = GridLayout(cols=4, size_hint_y=None, height=dp(30), padding=[dp(6), 0])
        _set_bg(header_row, CARD_ALT, radius=4)
        for col_name, sx in [("Fecha", 0.22), ("Concepto", 0.34), ("Monto", 0.22), ("Acciones", 0.22)]:
            l = Label(text=col_name, font_size=dp(12), bold=True, color=PRIMARY, size_hint_x=sx)
            header_row.add_widget(l)
        layout.add_widget(header_row)

        # Tabla scrollable
        scroll = ScrollView()
        table_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        table_box.bind(minimum_height=table_box.setter("height"))

        expenses = self.db.get_expenses(limit=150)
        if not expenses:
            table_box.add_widget(
                _wrapped_label("Aún no tienes gastos registrados. ¡Añade tu primer gasto arriba!", color=TEXT_MUTED)
            )
        else:
            for idx, exp in enumerate(expenses):
                row = BoxLayout(size_hint_y=None, height=dp(44), padding=[dp(6), dp(4)], spacing=dp(4))
                row_color = CARD_BG if idx % 2 == 0 else CARD_ALT
                _set_bg(row, row_color, radius=4)

                date_short = exp["date"][5:16]  # MM-DD HH:MM
                lbl_date = Label(text=date_short, font_size=dp(10), color=TEXT_MUTED, size_hint_x=0.22)
                lbl_desc = Label(
                    text=f"{exp['description']}\n[{exp['category']}]",
                    font_size=dp(11),
                    color=WARN_AMBER if exp["was_warned"] else TEXT_MAIN,
                    size_hint_x=0.34,
                    halign="left",
                    valign="middle",
                )
                lbl_desc.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))

                lbl_amt = Label(
                    text=format_money(exp["amount"]),
                    font_size=dp(11),
                    bold=True,
                    color=TEXT_MAIN,
                    size_hint_x=0.22,
                )

                actions = BoxLayout(size_hint_x=0.22, spacing=dp(3))
                edit_btn = Button(
                    text="Ed",
                    background_normal="",
                    background_color=ACCENT_BLUE,
                    font_size=dp(11),
                    bold=True,
                )
                edit_btn.bind(on_release=lambda _b, item=exp: self._open_edit_expense_popup(item))
                del_btn = Button(
                    text="X",
                    background_normal="",
                    background_color=DANGER_RED,
                    font_size=dp(11),
                    bold=True,
                )
                del_btn.bind(on_release=lambda _b, eid=exp["id"]: self._delete_expense(eid))
                actions.add_widget(edit_btn)
                actions.add_widget(del_btn)

                row.add_widget(lbl_date)
                row.add_widget(lbl_desc)
                row.add_widget(lbl_amt)
                row.add_widget(actions)
                table_box.add_widget(row)

        scroll.add_widget(table_box)
        layout.add_widget(scroll)
        self.content_area.add_widget(layout)

    def _on_add_expense(self, _instance):
        amount = _parse_number(self.exp_amount.text)
        if amount is None or amount <= 0:
            self._show_message_popup("Dato inválido", "Ingresa un monto válido mayor a 0.", color=WARN_AMBER)
            return

        category = self.exp_cat.text
        desc = self.exp_desc.text.strip() or category
        total_debt = self.db.get_total_debt()
        total_fixed = self.db.get_total_fixed_expenses()
        leisure_limit = self.db.get_latest_recommended_leisure()
        leisure_spent = self.db.get_leisure_spent_current_month()

        eval_res = evaluate_expense(
            amount=amount,
            category=category,
            total_debt=total_debt,
            monthly_fixed_total=total_fixed,
            recommended_leisure_budget=leisure_limit,
            spent_leisure_this_month=leisure_spent,
        )

        if not eval_res.is_warning:
            self.db.add_expense(desc, category, amount, was_warned=False)
            self.switch_tab("general")
            return

        # Mostrar alerta del Economista con opción de cancelar o confirmar
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        msg_lbl = _wrapped_label(
            f"{eval_res.message}\n\nConsejo: {eval_res.recommended_action}",
            font_size=14,
            color=TEXT_MAIN,
        )
        scroll = ScrollView()
        scroll.add_widget(msg_lbl)
        box.add_widget(scroll)

        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        cancel_btn = _styled_btn("No gastar (Cuidarme)", bg_color=PRIMARY)
        force_btn = _styled_btn("Registrar igual", bg_color=DANGER_RED)
        btns.add_widget(cancel_btn)
        btns.add_widget(force_btn)
        box.add_widget(btns)

        popup = Popup(title=eval_res.title, content=box, size_hint=(0.92, 0.62))
        cancel_btn.bind(on_release=popup.dismiss)

        def _force_save(_b):
            self.db.add_expense(desc, category, amount, was_warned=True)
            popup.dismiss()
            self.switch_tab("general")

        force_btn.bind(on_release=_force_save)
        popup.open()

    def _open_edit_expense_popup(self, exp: dict):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        desc_in = _styled_input("Descripción")
        desc_in.text = str(exp["description"])
        amt_in = _styled_input("Monto", input_filter="float")
        amt_in.text = str(int(exp["amount"]) if exp["amount"] == int(exp["amount"]) else exp["amount"])
        cat_spin = Spinner(
            text=exp["category"] if exp["category"] in ALL_EXPENSE_CATEGORIES else "Otro",
            values=ALL_EXPENSE_CATEGORIES,
            size_hint_y=None,
            height=dp(42),
            background_normal="",
            background_color=(0.20, 0.25, 0.33, 1),
            color=TEXT_MAIN,
            font_size=dp(13),
        )
        box.add_widget(desc_in)
        box.add_widget(amt_in)
        box.add_widget(cat_spin)

        btns = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        cancel_btn = _styled_btn("Cancelar", bg_color=CARD_ALT)
        save_btn = _styled_btn("Guardar Cambios", bg_color=PRIMARY)
        btns.add_widget(cancel_btn)
        btns.add_widget(save_btn)
        box.add_widget(btns)

        popup = Popup(title="Editar Gasto", content=box, size_hint=(0.9, 0.52))
        cancel_btn.bind(on_release=popup.dismiss)

        def _save(_b):
            val = _parse_number(amt_in.text)
            if val is None or val <= 0:
                return
            self.db.update_expense(exp["id"], desc_in.text, cat_spin.text, val)
            popup.dismiss()
            self.switch_tab("general")

        save_btn.bind(on_release=_save)
        popup.open()

    def _delete_expense(self, expense_id: int):
        self.db.delete_expense(expense_id)
        self.switch_tab("general")

    # =========================================================================
    # 2. SECCIÓN INGRESOS (Distribución Inteligente + Pedagogía Económica)
    # =========================================================================
    def _build_income_tab(self):
        layout = BoxLayout(orientation="vertical", spacing=dp(8))

        form = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(6))
        form.bind(minimum_height=form.setter("height"))
        _set_bg(form, CARD_BG, radius=8)

        form.add_widget(
            _wrapped_label("¿Te pagaron o recibiste un ingreso?", font_size=15, bold=True, color=PRIMARY)
        )
        form.add_widget(
            _wrapped_label(
                "Ingresa el monto y AdEc calculará cómo distribuirlo según tus gastos fijos, "
                "deudas y metas (ej. tu matrimonio en ~2 años), explicándote el porqué.",
                font_size=12,
                color=TEXT_MUTED,
            )
        )
        self.inc_amount = _styled_input("Monto del ingreso (ej: 2000000)", input_filter="float")
        form.add_widget(self.inc_amount)

        calc_btn = _styled_btn("Evaluar y Distribuir Ingreso", bg_color=ACCENT_BLUE)
        form.add_widget(calc_btn)
        layout.add_widget(form)

        scroll = ScrollView()
        self.income_results_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        self.income_results_box.bind(minimum_height=self.income_results_box.setter("height"))

        # Mostrar último historial si existe
        logs = self.db.get_income_logs(limit=3)
        if logs:
            self.income_results_box.add_widget(
                _wrapped_label("Últimos ingresos evaluados:", font_size=13, bold=True, color=TEXT_MUTED)
            )
            for lg in logs:
                card = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(8), spacing=dp(4))
                card.bind(minimum_height=card.setter("height"))
                _set_bg(card, CARD_ALT, radius=6)
                card.add_widget(
                    _wrapped_label(
                        f"{lg['date']}  |  Ingreso: {format_money(lg['amount'])}  |  Ocio máx: {format_money(lg['recommended_leisure'])}",
                        font_size=12,
                        bold=True,
                        color=PRIMARY,
                    )
                )
                card.add_widget(_wrapped_label(lg["lesson"], font_size=12, color=TEXT_MAIN))
                del_log_btn = _styled_btn("Eliminar registro", bg_color=DANGER_RED, height=30, font_size=11)
                del_log_btn.bind(on_release=lambda _b, lid=lg["id"]: self._delete_income_log(lid))
                card.add_widget(del_log_btn)
                self.income_results_box.add_widget(card)

        scroll.add_widget(self.income_results_box)
        layout.add_widget(scroll)

        calc_btn.bind(on_release=self._on_distribute_income)
        self.content_area.add_widget(layout)

    def _delete_income_log(self, log_id: int):
        self.db.delete_income_log(log_id)
        self.switch_tab("income")

    def _on_distribute_income(self, _instance):
        amount = _parse_number(self.inc_amount.text)
        if amount is None or amount <= 0:
            self._show_message_popup("Dato inválido", "Ingresa un monto de ingreso mayor a 0.", color=WARN_AMBER)
            return

        fixed = self.db.get_fixed_expenses()
        debts = self.db.get_debts(include_paid=False)
        savings = self.db.get_savings_plans()

        res = distribute_income(amount, fixed, debts, savings)
        self.db.log_income(amount, res.recommended_leisure, res.summary_lesson)

        self.income_results_box.clear_widgets()

        lesson_card = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(4))
        lesson_card.bind(minimum_height=lesson_card.setter("height"))
        _set_bg(lesson_card, (0.10, 0.25, 0.35, 1) if not res.has_deficit else (0.45, 0.14, 0.14, 1), radius=8)
        lesson_card.add_widget(
            _wrapped_label(
                f"Distribución para {format_money(res.income_amount)}",
                font_size=15,
                bold=True,
                color=TEXT_MAIN,
            )
        )
        lesson_card.add_widget(_wrapped_label(res.summary_lesson, font_size=13, color=TEXT_MAIN))
        self.income_results_box.add_widget(lesson_card)

        for item in res.allocations:
            card = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(4))
            card.bind(minimum_height=card.setter("height"))
            _set_bg(card, CARD_BG, radius=8)
            card.add_widget(
                _wrapped_label(
                    f"{item.category}: {format_money(item.amount)} ({item.percentage}%)",
                    font_size=14,
                    bold=True,
                    color=PRIMARY if item.amount > 0 else WARN_AMBER,
                )
            )
            card.add_widget(_wrapped_label(f"¿Por qué? {item.reason}", font_size=12, color=TEXT_MUTED))
            self.income_results_box.add_widget(card)

    # =========================================================================
    # 3. SECCIÓN GASTOS FIJOS
    # =========================================================================
    def _build_fixed_tab(self):
        layout = BoxLayout(orientation="vertical", spacing=dp(8))

        form = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(6))
        form.bind(minimum_height=form.setter("height"))
        _set_bg(form, CARD_BG, radius=8)

        form.add_widget(_wrapped_label("Nuevo Gasto Fijo Mensual", font_size=15, bold=True, color=PRIMARY))
        self.fix_name = _styled_input("Nombre (ej: Arriendo, Internet, Celular)")
        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.fix_amount = _styled_input("Monto mensual", input_filter="float")
        self.fix_day = _styled_input("Día pago (1-31)", input_filter="int")
        self.fix_day.size_hint_x = 0.4
        row.add_widget(self.fix_amount)
        row.add_widget(self.fix_day)
        form.add_widget(self.fix_name)
        form.add_widget(row)

        add_btn = _styled_btn("+ Agregar Gasto Fijo", bg_color=PRIMARY)
        add_btn.bind(on_release=self._on_add_fixed)
        form.add_widget(add_btn)
        layout.add_widget(form)

        total_fixed = self.db.get_total_fixed_expenses()
        layout.add_widget(
            _wrapped_label(
                f"Total Gastos Fijos Mensuales: {format_money(total_fixed)}",
                font_size=14,
                bold=True,
                color=TEXT_MAIN,
            )
        )

        scroll = ScrollView()
        list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        list_box.bind(minimum_height=list_box.setter("height"))

        items = self.db.get_fixed_expenses()
        if not items:
            list_box.add_widget(_wrapped_label("No hay gastos fijos registrados todavía.", color=TEXT_MUTED))
        else:
            for it in items:
                card = BoxLayout(size_hint_y=None, height=dp(52), padding=dp(8), spacing=dp(6))
                _set_bg(card, CARD_ALT, radius=6)
                info = _wrapped_label(
                    f"{it['name']}  (Día {it['due_day']})  —  {format_money(it['amount'])}",
                    font_size=13,
                    bold=True,
                )
                edit_btn = _styled_btn("Editar", bg_color=ACCENT_BLUE, height=34, font_size=11)
                edit_btn.size_hint_x = 0.22
                edit_btn.bind(on_release=lambda _b, item=it: self._open_edit_fixed_popup(item))
                del_btn = _styled_btn("Eliminar", bg_color=DANGER_RED, height=34, font_size=11)
                del_btn.size_hint_x = 0.24
                del_btn.bind(on_release=lambda _b, fid=it["id"]: self._delete_fixed(fid))
                card.add_widget(info)
                card.add_widget(edit_btn)
                card.add_widget(del_btn)
                list_box.add_widget(card)

        scroll.add_widget(list_box)
        layout.add_widget(scroll)
        self.content_area.add_widget(layout)

    def _on_add_fixed(self, _instance):
        name = self.fix_name.text.strip()
        amount = _parse_number(self.fix_amount.text)
        day = int(_parse_number(self.fix_day.text, 1) or 1)
        day = max(1, min(31, day))
        if not name or amount is None or amount <= 0:
            self._show_message_popup("Datos incompletos", "Ingresa nombre y monto válido.", color=WARN_AMBER)
            return
        self.db.add_fixed_expense(name, amount, day)
        self.switch_tab("fixed")

    def _open_edit_fixed_popup(self, item: dict):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        name_in = _styled_input("Nombre")
        name_in.text = str(item["name"])
        amt_in = _styled_input("Monto mensual", input_filter="float")
        amt_in.text = str(int(item["amount"]) if item["amount"] == int(item["amount"]) else item["amount"])
        day_in = _styled_input("Día pago (1-31)", input_filter="int")
        day_in.text = str(item["due_day"])
        box.add_widget(name_in)
        box.add_widget(amt_in)
        box.add_widget(day_in)

        btns = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        cancel_btn = _styled_btn("Cancelar", bg_color=CARD_ALT)
        save_btn = _styled_btn("Guardar", bg_color=PRIMARY)
        btns.add_widget(cancel_btn)
        btns.add_widget(save_btn)
        box.add_widget(btns)

        popup = Popup(title="Editar Gasto Fijo", content=box, size_hint=(0.9, 0.50))
        cancel_btn.bind(on_release=popup.dismiss)

        def _save(_b):
            val = _parse_number(amt_in.text)
            day = int(_parse_number(day_in.text, 1) or 1)
            day = max(1, min(31, day))
            if not name_in.text.strip() or val is None or val <= 0:
                return
            self.db.update_fixed_expense(item["id"], name_in.text, val, day)
            popup.dismiss()
            self.switch_tab("fixed")

        save_btn.bind(on_release=_save)
        popup.open()

    def _delete_fixed(self, fixed_id: int):
        self.db.delete_fixed_expense(fixed_id)
        self.switch_tab("fixed")

    # =========================================================================
    # 4. SECCIÓN DEUDAS (Control y prioridad de salida)
    # =========================================================================
    def _build_debts_tab(self):
        layout = BoxLayout(orientation="vertical", spacing=dp(8))

        form = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(6))
        form.bind(minimum_height=form.setter("height"))
        _set_bg(form, CARD_BG, radius=8)

        form.add_widget(_wrapped_label("Registrar Deuda", font_size=15, bold=True, color=WARN_AMBER))
        self.debt_name = _styled_input("Acreedor o deuda (ej: Tarjeta, Préstamo)")
        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.debt_total = _styled_input("Monto adeudado", input_filter="float")
        self.debt_rate = _styled_input("Interés % (opc)", input_filter="float")
        self.debt_min = _styled_input("Cuota mín (opc)", input_filter="float")
        row.add_widget(self.debt_total)
        row.add_widget(self.debt_rate)
        row.add_widget(self.debt_min)
        form.add_widget(self.debt_name)
        form.add_widget(row)

        add_btn = _styled_btn("+ Registrar Deuda", bg_color=WARN_AMBER)
        add_btn.bind(on_release=self._on_add_debt)
        form.add_widget(add_btn)
        layout.add_widget(form)

        scroll = ScrollView()
        list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        list_box.bind(minimum_height=list_box.setter("height"))

        debts = prioritize_debts(self.db.get_debts(include_paid=True))
        paid_debts = [d for d in self.db.get_debts(include_paid=True) if d["remaining_amount"] <= 0]

        if not debts and not paid_debts:
            list_box.add_widget(
                _wrapped_label("¡No tienes deudas registradas! Mantén esa disciplina.", color=PRIMARY)
            )
        else:
            for idx, d in enumerate(debts):
                card = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(6))
                card.bind(minimum_height=card.setter("height"))
                _set_bg(card, CARD_ALT, radius=8)

                prio = "PRIORIDAD #1 (Atacar primero)" if idx == 0 else f"Prioridad #{idx + 1}"
                card.add_widget(
                    _wrapped_label(
                        f"{d['name']}  —  {prio}",
                        font_size=14,
                        bold=True,
                        color=DANGER_RED if idx == 0 else WARN_AMBER,
                    )
                )
                card.add_widget(
                    _wrapped_label(
                        f"Saldo pendiente: {format_money(d['remaining_amount'])} de {format_money(d['total_amount'])} "
                        f"| Tasa: {d['interest_rate']}% | Cuota mín: {format_money(d['min_payment'])}",
                        font_size=12,
                        color=TEXT_MAIN,
                    )
                )

                btns = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))
                pay_btn = _styled_btn("Abonar", bg_color=PRIMARY, height=36, font_size=12)
                edit_btn = _styled_btn("Editar", bg_color=ACCENT_BLUE, height=36, font_size=12)
                edit_btn.size_hint_x = 0.28
                del_btn = _styled_btn("Eliminar", bg_color=DANGER_RED, height=36, font_size=12)
                del_btn.size_hint_x = 0.28
                pay_btn.bind(on_release=lambda _b, debt=d: self._open_pay_debt_popup(debt))
                edit_btn.bind(on_release=lambda _b, debt=d: self._open_edit_debt_popup(debt))
                del_btn.bind(on_release=lambda _b, did=d["id"]: self._delete_debt(did))
                btns.add_widget(pay_btn)
                btns.add_widget(edit_btn)
                btns.add_widget(del_btn)
                card.add_widget(btns)
                list_box.add_widget(card)

            for d in paid_debts:
                card = BoxLayout(size_hint_y=None, height=dp(44), padding=dp(8), spacing=dp(6))
                _set_bg(card, (0.08, 0.25, 0.18, 1), radius=6)
                card.add_widget(
                    _wrapped_label(f"✅ SALDADA: {d['name']} ({format_money(d['total_amount'])})", font_size=12, bold=True)
                )
                del_btn = _styled_btn("Borrar", bg_color=DANGER_RED, height=30, font_size=11)
                del_btn.size_hint_x = 0.25
                del_btn.bind(on_release=lambda _b, did=d["id"]: self._delete_debt(did))
                card.add_widget(del_btn)
                list_box.add_widget(card)

        scroll.add_widget(list_box)
        layout.add_widget(scroll)
        self.content_area.add_widget(layout)

    def _on_add_debt(self, _instance):
        name = self.debt_name.text.strip()
        total = _parse_number(self.debt_total.text)
        rate = _parse_number(self.debt_rate.text, 0.0) or 0.0
        min_pay = _parse_number(self.debt_min.text, 0.0) or 0.0
        if not name or total is None or total <= 0:
            self._show_message_popup("Datos inválidos", "Ingresa el nombre y el monto adeudado.", color=WARN_AMBER)
            return
        self.db.add_debt(name, total, rate, min_pay)
        self.refresh_banner()
        self.switch_tab("debts")

    def _open_pay_debt_popup(self, debt: dict):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(
            _wrapped_label(
                f"Abonar a '{debt['name']}'\nSaldo actual: {format_money(debt['remaining_amount'])}",
                font_size=14,
            )
        )
        amt_in = _styled_input("Monto del abono", input_filter="float")
        box.add_widget(amt_in)
        btn = _styled_btn("Confirmar Abono", bg_color=PRIMARY)
        box.add_widget(btn)
        popup = Popup(title="Registrar Abono a Deuda", content=box, size_hint=(0.88, 0.42))

        def _confirm(_b):
            val = _parse_number(amt_in.text)
            if val is None or val <= 0:
                return
            rem = self.db.pay_debt(debt["id"], val)
            popup.dismiss()
            self.refresh_banner()
            self.switch_tab("debts")
            if rem <= 0:
                self._show_message_popup(
                    "¡Deuda Saldada!",
                    f"¡Felicidades! Pagaste por completo '{debt['name']}'. "
                    "Se ha eliminado automáticamente de tu lista de deudas activas.",
                    color=PRIMARY,
                )

        btn.bind(on_release=_confirm)
        popup.open()

    def _open_edit_debt_popup(self, debt: dict):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        name_in = _styled_input("Acreedor o deuda")
        name_in.text = str(debt["name"])
        rem_in = _styled_input("Saldo pendiente", input_filter="float")
        rem_in.text = str(
            int(debt["remaining_amount"])
            if debt["remaining_amount"] == int(debt["remaining_amount"])
            else debt["remaining_amount"]
        )
        rate_in = _styled_input("Interés %", input_filter="float")
        rate_in.text = str(debt["interest_rate"])
        min_in = _styled_input("Cuota mínima", input_filter="float")
        min_in.text = str(debt["min_payment"])

        box.add_widget(name_in)
        box.add_widget(rem_in)
        box.add_widget(rate_in)
        box.add_widget(min_in)

        btns = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        cancel_btn = _styled_btn("Cancelar", bg_color=CARD_ALT)
        save_btn = _styled_btn("Guardar", bg_color=PRIMARY)
        btns.add_widget(cancel_btn)
        btns.add_widget(save_btn)
        box.add_widget(btns)

        popup = Popup(title="Editar Deuda", content=box, size_hint=(0.9, 0.58))
        cancel_btn.bind(on_release=popup.dismiss)

        def _save(_b):
            rem_val = _parse_number(rem_in.text)
            rate_val = _parse_number(rate_in.text, 0.0) or 0.0
            min_val = _parse_number(min_in.text, 0.0) or 0.0
            if not name_in.text.strip() or rem_val is None or rem_val < 0:
                return
            self.db.update_debt(debt["id"], name_in.text, rem_val, rate_val, min_val)
            popup.dismiss()
            self.refresh_banner()
            self.switch_tab("debts")

        save_btn.bind(on_release=_save)
        popup.open()

    def _delete_debt(self, debt_id: int):
        self.db.delete_debt(debt_id)
        self.refresh_banner()
        self.switch_tab("debts")

    # =========================================================================
    # 5. SECCIÓN AHORROS (Plan basado en dinero actual y tiempo máximo)
    # =========================================================================
    def _build_savings_tab(self):
        layout = BoxLayout(orientation="vertical", spacing=dp(8))

        form = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(6))
        form.bind(minimum_height=form.setter("height"))
        _set_bg(form, CARD_BG, radius=8)

        form.add_widget(_wrapped_label("Crear Plan de Ahorro", font_size=15, bold=True, color=PRIMARY))
        self.sav_name = _styled_input("Meta (ej: Matrimonio, Fondo Emergencia)")
        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.sav_curr = _styled_input("Dinero actual", input_filter="float")
        self.sav_target = _styled_input("Meta total", input_filter="float")
        self.sav_months = _styled_input("Meses máx", input_filter="int")
        row.add_widget(self.sav_curr)
        row.add_widget(self.sav_target)
        row.add_widget(self.sav_months)
        form.add_widget(self.sav_name)
        form.add_widget(row)

        add_btn = _styled_btn("+ Calcular y Guardar Plan", bg_color=PRIMARY)
        add_btn.bind(on_release=self._on_add_savings)
        form.add_widget(add_btn)
        layout.add_widget(form)

        scroll = ScrollView()
        list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        list_box.bind(minimum_height=list_box.setter("height"))

        plans = self.db.get_savings_plans()
        total_debt = self.db.get_total_debt()
        if not plans:
            list_box.add_widget(
                _wrapped_label(
                    "Crea un plan indicando cuánto tienes hoy, cuánto necesitas y en cuántos meses máximos quieres lograrlo.",
                    color=TEXT_MUTED,
                )
            )
        else:
            for p in plans:
                calc = calculate_savings_plan(
                    name=p["name"],
                    current_amount=p["current_amount"],
                    target_amount=p["target_amount"],
                    max_months=p["max_months"],
                    total_debt=total_debt,
                )
                card = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(10), spacing=dp(5))
                card.bind(minimum_height=card.setter("height"))
                _set_bg(card, CARD_ALT, radius=8)

                card.add_widget(
                    _wrapped_label(
                        f"{calc.name}  ({calc.progress_percent:.1f}% completado)",
                        font_size=14,
                        bold=True,
                        color=PRIMARY,
                    )
                )
                card.add_widget(
                    _wrapped_label(
                        f"Tienes: {format_money(calc.current_amount)} / Meta: {format_money(calc.target_amount)} "
                        f"| Faltan: {format_money(calc.remaining_amount)} en {calc.max_months} meses",
                        font_size=12,
                        color=TEXT_MAIN,
                    )
                )
                card.add_widget(
                    _wrapped_label(
                        f"Cuota requerida: {format_money(calc.monthly_quota)}/mes  |  "
                        f"{format_money(calc.biweekly_quota)}/quincena  |  {format_money(calc.daily_quota)}/día",
                        font_size=12,
                        bold=True,
                        color=ACCENT_BLUE,
                    )
                )
                card.add_widget(_wrapped_label(calc.advice, font_size=12, color=TEXT_MUTED))

                btns = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))
                add_fund_btn = _styled_btn("+ Sumar", bg_color=PRIMARY, height=36, font_size=12)
                edit_btn = _styled_btn("Editar", bg_color=ACCENT_BLUE, height=36, font_size=12)
                edit_btn.size_hint_x = 0.28
                del_btn = _styled_btn("Eliminar", bg_color=DANGER_RED, height=36, font_size=12)
                del_btn.size_hint_x = 0.28
                add_fund_btn.bind(on_release=lambda _b, plan=p: self._open_add_savings_popup(plan))
                edit_btn.bind(on_release=lambda _b, plan=p: self._open_edit_savings_popup(plan))
                del_btn.bind(on_release=lambda _b, pid=p["id"]: self._delete_savings(pid))
                btns.add_widget(add_fund_btn)
                btns.add_widget(edit_btn)
                btns.add_widget(del_btn)
                card.add_widget(btns)
                list_box.add_widget(card)

        scroll.add_widget(list_box)
        layout.add_widget(scroll)
        self.content_area.add_widget(layout)

    def _on_add_savings(self, _instance):
        name = self.sav_name.text.strip()
        curr = _parse_number(self.sav_curr.text, 0.0)
        target = _parse_number(self.sav_target.text)
        months = int(_parse_number(self.sav_months.text, 0) or 0)
        if not name or curr is None or curr < 0 or target is None or target <= 0 or months <= 0:
            self._show_message_popup(
                "Datos inválidos",
                "Verifica el nombre, dinero actual (>=0), meta (>0) y meses máximos (>0).",
                color=WARN_AMBER,
            )
            return
        self.db.add_savings_plan(name, curr, target, months)
        self.switch_tab("savings")

    def _open_add_savings_popup(self, plan: dict):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(_wrapped_label(f"Sumar dinero a '{plan['name']}'", font_size=14))
        amt_in = _styled_input("Monto ahorrado", input_filter="float")
        box.add_widget(amt_in)
        btn = _styled_btn("Guardar Aporte", bg_color=PRIMARY)
        box.add_widget(btn)
        popup = Popup(title="Abonar al Ahorro", content=box, size_hint=(0.88, 0.40))

        def _confirm(_b):
            val = _parse_number(amt_in.text)
            if val is None or val <= 0:
                return
            self.db.add_to_savings_plan(plan["id"], val)
            popup.dismiss()
            self.switch_tab("savings")

        btn.bind(on_release=_confirm)
        popup.open()

    def _open_edit_savings_popup(self, plan: dict):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        name_in = _styled_input("Meta")
        name_in.text = str(plan["name"])
        curr_in = _styled_input("Dinero actual", input_filter="float")
        curr_in.text = str(
            int(plan["current_amount"])
            if plan["current_amount"] == int(plan["current_amount"])
            else plan["current_amount"]
        )
        target_in = _styled_input("Meta total", input_filter="float")
        target_in.text = str(
            int(plan["target_amount"])
            if plan["target_amount"] == int(plan["target_amount"])
            else plan["target_amount"]
        )
        months_in = _styled_input("Meses máximos", input_filter="int")
        months_in.text = str(plan["max_months"])

        box.add_widget(name_in)
        box.add_widget(curr_in)
        box.add_widget(target_in)
        box.add_widget(months_in)

        btns = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        cancel_btn = _styled_btn("Cancelar", bg_color=CARD_ALT)
        save_btn = _styled_btn("Guardar", bg_color=PRIMARY)
        btns.add_widget(cancel_btn)
        btns.add_widget(save_btn)
        box.add_widget(btns)

        popup = Popup(title="Editar Plan de Ahorro", content=box, size_hint=(0.9, 0.58))
        cancel_btn.bind(on_release=popup.dismiss)

        def _save(_b):
            curr_val = _parse_number(curr_in.text, 0.0)
            target_val = _parse_number(target_in.text)
            months_val = int(_parse_number(months_in.text, 0) or 0)
            if (
                not name_in.text.strip()
                or curr_val is None
                or curr_val < 0
                or target_val is None
                or target_val <= 0
                or months_val <= 0
            ):
                return
            self.db.update_savings_plan(plan["id"], name_in.text, curr_val, target_val, months_val)
            popup.dismiss()
            self.switch_tab("savings")

        save_btn.bind(on_release=_save)
        popup.open()

    def _delete_savings(self, plan_id: int):
        self.db.delete_savings_plan(plan_id)
        self.switch_tab("savings")
