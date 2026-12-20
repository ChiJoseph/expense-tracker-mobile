import csv
import os
import uuid
from datetime import datetime
import flet as ft

RECORD_FIELDS = ["id", "date", "type", "category", "amount", "note"]
BUDGET_FIELDS = ["month", "budget"]

CATEGORIES = {
    "expense": ["餐飲", "交通", "購物", "娛樂", "帳單", "醫療", "教育", "其他支出"],
    "income": ["薪水", "獎金", "投資", "兼職", "其他收入"],
}

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
RECORDS_CSV = os.path.join(DATA_DIR, "records.csv")
BUDGETS_CSV = os.path.join(DATA_DIR, "budgets.csv")


def ensure_data_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(RECORDS_CSV):
        with open(RECORDS_CSV, "w", newline="", encoding="utf-8-sig") as f:
            csv.DictWriter(f, fieldnames=RECORD_FIELDS).writeheader()
    if not os.path.exists(BUDGETS_CSV):
        with open(BUDGETS_CSV, "w", newline="", encoding="utf-8-sig") as f:
            csv.DictWriter(f, fieldnames=BUDGET_FIELDS).writeheader()


def read_records():
    ensure_data_files()
    records = []
    with open(RECORDS_CSV, "r", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if not row.get("id"):
                continue
            row["amount"] = float(row.get("amount") or 0)
            records.append(row)
    records.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    return records


def write_records(records):
    ensure_data_files()
    with open(RECORDS_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=RECORD_FIELDS)
        writer.writeheader()
        for r in records:
            writer.writerow({k: r.get(k, "") for k in RECORD_FIELDS})


def read_budgets():
    ensure_data_files()
    budgets = {}
    with open(BUDGETS_CSV, "r", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row.get("month"):
                budgets[row["month"]] = float(row.get("budget") or 0)
    return budgets


def write_budgets(budgets):
    ensure_data_files()
    with open(BUDGETS_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=BUDGET_FIELDS)
        writer.writeheader()
        for month, budget in sorted(budgets.items()):
            writer.writerow({"month": month, "budget": budget})


def fmt(val: float) -> str:
    return f"${val:,.0f}" if val == int(val) else f"${val:,.2f}"


def main(page: ft.Page):
    page.title = "我的記帳本"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.window.width = 410
    page.window.height = 780

    state = {
        "month": datetime.now().strftime("%Y-%m"),
        "tab": 0,
        "editing_id": None,
        "form_type": "expense",
    }

    content = ft.Container(expand=True, padding=16)

    def show_snack(msg: str):
        page.open(ft.SnackBar(ft.Text(msg)))

    def get_month_records():
        return [r for r in read_records() if r["date"].startswith(state["month"])]

    def export_csv(only_month: bool):
        records = get_month_records() if only_month else read_records()
        tag = state["month"] if only_month else "all"
        out_path = os.path.join(DATA_DIR, f"export_{tag}.csv")
        with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "日期", "類型", "分類", "金額", "備註"])
            for r in records:
                t_label = "支出" if r["type"] == "expense" else "收入"
                writer.writerow([r["id"], r["date"], t_label, r["category"], r["amount"], r.get("note", "")])
        show_snack(f"已匯出至: {out_path}")

    def open_record_dialog(record=None):
        state["editing_id"] = record["id"] if record else None
        state["form_type"] = record["type"] if record else "expense"

        amount_field = ft.TextField(
            label="金額",
            keyboard_type=ft.KeyboardType.NUMBER,
            value=str(record["amount"]) if record else "",
        )
        date_field = ft.TextField(
            label="日期 (YYYY-MM-DD)",
            value=record["date"] if record else datetime.now().strftime("%Y-%m-%d"),
        )
        note_field = ft.TextField(
            label="備註",
            value=record.get("note", "") if record else "",
        )
        cat_dropdown = ft.Dropdown(
            label="分類",
            options=[ft.dropdown.Option(c) for c in CATEGORIES[state["form_type"]]],
            value=record["category"] if record else CATEGORIES[state["form_type"]][0],
        )

        def switch_type(new_type):
            state["form_type"] = new_type
            cat_dropdown.options = [ft.dropdown.Option(c) for c in CATEGORIES[new_type]]
            cat_dropdown.value = CATEGORIES[new_type][0]
            btn_exp.style = ft.ButtonStyle(
                bgcolor=ft.colors.RED_100 if new_type == "expense" else None,
            )
            btn_inc.style = ft.ButtonStyle(
                bgcolor=ft.colors.GREEN_100 if new_type == "income" else None,
            )
            dlg.update()

        btn_exp = ft.OutlinedButton("支出", on_click=lambda e: switch_type("expense"), expand=True)
        btn_inc = ft.OutlinedButton("收入", on_click=lambda e: switch_type("income"), expand=True)
        btn_exp.style = ft.ButtonStyle(bgcolor=ft.colors.RED_100 if state["form_type"] == "expense" else None)
        btn_inc.style = ft.ButtonStyle(bgcolor=ft.colors.GREEN_100 if state["form_type"] == "income" else None)

        def save(e):
            try:
                amount = round(float(amount_field.value), 2)
                if amount <= 0:
                    raise ValueError()
            except Exception:
                show_snack("請輸入大於 0 的正確金額")
                return

            records = read_records()
            if state["editing_id"]:
                for r in records:
                    if r["id"] == state["editing_id"]:
                        r["type"] = state["form_type"]
                        r["amount"] = amount
                        r["category"] = cat_dropdown.value
                        r["date"] = date_field.value.strip()
                        r["note"] = note_field.value.strip()
                        break
            else:
                records.append({
                    "id": uuid.uuid4().hex[:10],
                    "date": date_field.value.strip() or datetime.now().strftime("%Y-%m-%d"),
                    "type": state["form_type"],
                    "category": cat_dropdown.value,
                    "amount": amount,
                    "note": note_field.value.strip(),
                })
            write_records(records)
            page.close(dlg)
            render_tab()

        def delete(e):
            records = [r for r in read_records() if r["id"] != state["editing_id"]]
            write_records(records)
            page.close(dlg)
            render_tab()

        actions = [ft.TextButton("取消", on_click=lambda e: page.close(dlg))]
        if record:
            actions.append(ft.TextButton("刪除", on_click=delete, style=ft.ButtonStyle(color=ft.colors.RED)))
        actions.append(ft.ElevatedButton("儲存", on_click=save))

        dlg = ft.AlertDialog(
            title=ft.Text("編輯紀錄" if record else "新增紀錄"),
            content=ft.Column(
                tight=True,
                controls=[
                    ft.Row([btn_exp, btn_inc]),
                    amount_field,
                    cat_dropdown,
                    date_field,
                    note_field,
                ],
            ),
            actions=actions,
        )
        page.open(dlg)

    def open_budget_dialog():
        budgets = read_budgets()
        budget_field = ft.TextField(
            label="每月預算金額 (0 表示不限)",
            keyboard_type=ft.KeyboardType.NUMBER,
            value=str(budgets.get(state["month"], 0)),
        )

        def save_budget(e):
            try:
                val = max(0, round(float(budget_field.value or 0), 2))
            except Exception:
                show_snack("請輸入正確的數字")
                return
            budgets[state["month"]] = val
            write_budgets(budgets)
            page.close(dlg)
            render_tab()

        dlg = ft.AlertDialog(
            title=ft.Text(f"設定 {state['month']} 預算"),
            content=budget_field,
            actions=[
                ft.TextButton("取消", on_click=lambda e: page.close(dlg)),
                ft.ElevatedButton("儲存", on_click=save_budget),
            ],
        )
        page.open(dlg)

    def build_record_tile(r):
        is_exp = r["type"] == "expense"
        color = ft.colors.RED_600 if is_exp else ft.colors.GREEN_600
        sign = "-" if is_exp else "+"
        subtitle = f"{r['date']} · {r['note']}" if r.get("note") else r["date"]
        return ft.ListTile(
            title=ft.Text(r["category"], weight=ft.FontWeight.W_600),
            subtitle=ft.Text(subtitle, size=12),
            trailing=ft.Text(f"{sign}{fmt(r['amount'])}", color=color, weight=ft.FontWeight.BOLD, size=15),
            on_click=lambda e, rec=r: open_record_dialog(rec),
        )

    def render_home():
        records = get_month_records()
        income = sum(r["amount"] for r in records if r["type"] == "income")
        expense = sum(r["amount"] for r in records if r["type"] == "expense")
        balance = income - expense
        budget = read_budgets().get(state["month"], 0)
        ratio = min(1.0, expense / budget) if budget > 0 else 0

        summary_card = ft.Container(
            bgcolor=ft.colors.INDIGO_600,
            border_radius=16,
            padding=20,
            content=ft.Column([
                ft.Text(f"{state['month']} 結餘", color=ft.colors.WHITE70, size=13),
                ft.Text(fmt(balance), color=ft.colors.WHITE, size=32, weight=ft.FontWeight.BOLD),
                ft.Divider(color=ft.colors.WHITE24),
                ft.Row([
                    ft.Column([ft.Text("收入", color=ft.colors.WHITE70, size=12), ft.Text(fmt(income), color=ft.colors.GREEN_200, weight=ft.FontWeight.BOLD)], expand=True),
                    ft.Column([ft.Text("支出", color=ft.colors.WHITE70, size=12), ft.Text(fmt(expense), color=ft.colors.RED_200, weight=ft.FontWeight.BOLD)], expand=True),
                ]),
            ]),
        )

        budget_text = (
            f"預算 {fmt(budget)} · 已用 {int(ratio * 100)}% · 剩餘 {fmt(budget - expense)}"
            if budget > 0
            else "尚未設定本月預算"
        )
        budget_card = ft.Card(
            content=ft.Container(
                padding=14,
                content=ft.Column([
                    ft.Row([
                        ft.Text("本月預算", weight=ft.FontWeight.BOLD),
                        ft.TextButton("設定", on_click=lambda e: open_budget_dialog()),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Text(budget_text, size=13),
                    ft.ProgressBar(value=ratio, color=ft.colors.RED if ratio >= 1 else ft.colors.GREEN),
                ]),
            )
        )

        recent_items = [build_record_tile(r) for r in records[:5]] or [
            ft.Container(ft.Text("本月還沒有紀錄，點擊右下角 ＋ 開始記帳！", color=ft.colors.GREY), padding=20, alignment=ft.alignment.center)
        ]

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                summary_card,
                budget_card,
                ft.Text("最近紀錄", weight=ft.FontWeight.BOLD, size=15),
                ft.Card(content=ft.Column(recent_items)),
            ],
        )

    def render_records():
        records = get_month_records()
        items = [build_record_tile(r) for r in records] or [
            ft.Container(ft.Text("本月沒有紀錄", color=ft.colors.GREY), padding=20, alignment=ft.alignment.center)
        ]
        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Text(f"{state['month']} 明細 ({len(records)} 筆)", weight=ft.FontWeight.BOLD, size=16),
                ft.Card(content=ft.Column(items)),
            ],
        )

    def render_charts():
        records = [r for r in get_month_records() if r["type"] == "expense"]
        totals = {}
        for r in records:
            totals[r["category"]] = totals.get(r["category"], 0) + r["amount"]
        grand = sum(totals.values()) or 1

        bars = []
        for cat, val in sorted(totals.items(), key=lambda x: x[1], reverse=True):
            pct = val / grand
            bars.append(
                ft.Column([
                    ft.Row([ft.Text(f"{cat} ({int(pct * 100)}%)"), ft.Text(fmt(val), weight=ft.FontWeight.BOLD)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.ProgressBar(value=pct, color=ft.colors.INDIGO_500),
                ])
            )

        if not bars:
            bars = [ft.Text("本月尚無支出資料", color=ft.colors.GREY)]

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Text(f"{state['month']} 支出分類比例", weight=ft.FontWeight.BOLD, size=16),
                ft.Card(content=ft.Container(padding=16, content=ft.Column(bars, spacing=12))),
            ],
        )

    def render_export():
        return ft.Column([
            ft.Card(
                content=ft.Container(
                    padding=16,
                    content=ft.Column([
                        ft.Text("匯出 CSV / Excel", weight=ft.FontWeight.BOLD, size=16),
                        ft.Text(f"資料檔案位置:\n{RECORDS_CSV}", size=12, color=ft.colors.GREY_700),
                        ft.ElevatedButton("匯出本月紀錄 (.csv)", on_click=lambda e: export_csv(True)),
                        ft.OutlinedButton("匯出全部紀錄 (.csv)", on_click=lambda e: export_csv(False)),
                    ], spacing=10),
                )
            )
        ])

    def render_tab():
        t = state["tab"]
        if t == 0:
            content.content = render_home()
        elif t == 1:
            content.content = render_records()
        elif t == 2:
            content.content = render_charts()
        else:
            content.content = render_export()
        page.update()

    def on_nav_change(e):
        state["tab"] = e.control.selected_index
        render_tab()

    page.appbar = ft.AppBar(
        title=ft.Text("我的記帳本", color=ft.colors.WHITE, weight=ft.FontWeight.BOLD),
        bgcolor=ft.colors.INDIGO_600,
    )
    page.floating_action_button = ft.FloatingActionButton(
        icon=ft.icons.ADD,
        bgcolor=ft.colors.INDIGO_600,
        on_click=lambda e: open_record_dialog(),
    )
    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        on_change=on_nav_change,
        destinations=[
            ft.NavigationBarDestination(icon=ft.icons.HOME, label="總覽"),
            ft.NavigationBarDestination(icon=ft.icons.LIST_ALT, label="明細"),
            ft.NavigationBarDestination(icon=ft.icons.PIE_CHART, label="圖表"),
            ft.NavigationBarDestination(icon=ft.icons.DOWNLOAD, label="匯出"),
        ],
    )

    page.add(content)
    render_tab()


if __name__ == "__main__":
    ft.app(target=main)
