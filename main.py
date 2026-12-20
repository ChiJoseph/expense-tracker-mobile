import csv
import os
import uuid
from datetime import datetime
import flet as ft

RECORD_FIELDS = ["id", "date", "type", "category", "payment_method", "account", "amount", "note"]
BUDGET_FIELDS = ["month", "budget"]
ACCOUNT_FIELDS = ["id", "name", "initial_balance"]
STOCK_FIELDS = ["id", "symbol", "name", "market", "shares", "avg_cost", "note"]

CATEGORIES = {
    "expense": ["餐飲", "交通", "購物", "娛樂", "帳單", "醫療", "教育", "其他支出"],
    "income": ["薪水", "獎金", "投資", "兼職", "其他收入"],
}

PAYMENT_METHODS = ["現金", "行動支付 / 線上", "信用卡", "銀行轉帳"]

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
RECORDS_CSV = os.path.join(DATA_DIR, "records.csv")
BUDGETS_CSV = os.path.join(DATA_DIR, "budgets.csv")
ACCOUNTS_CSV = os.path.join(DATA_DIR, "accounts.csv")
STOCKS_CSV = os.path.join(DATA_DIR, "stocks.csv")


def ensure_data_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(RECORDS_CSV):
        with open(RECORDS_CSV, "w", newline="", encoding="utf-8-sig") as f:
            csv.DictWriter(f, fieldnames=RECORD_FIELDS).writeheader()
    if not os.path.exists(BUDGETS_CSV):
        with open(BUDGETS_CSV, "w", newline="", encoding="utf-8-sig") as f:
            csv.DictWriter(f, fieldnames=BUDGET_FIELDS).writeheader()
    if not os.path.exists(ACCOUNTS_CSV):
        with open(ACCOUNTS_CSV, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=ACCOUNT_FIELDS)
            w.writeheader()
            w.writerow({"id": "acc_cash", "name": "現金錢包", "initial_balance": 0})
            w.writerow({"id": "acc_bank1", "name": "主銀行帳戶", "initial_balance": 0})
    if not os.path.exists(STOCKS_CSV):
        with open(STOCKS_CSV, "w", newline="", encoding="utf-8-sig") as f:
            csv.DictWriter(f, fieldnames=STOCK_FIELDS).writeheader()


def read_csv_rows(path):
    ensure_data_files()
    with open(path, "r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv_rows(path, fieldnames, rows):
    ensure_data_files()
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in fieldnames})


def read_records():
    rows = []
    for row in read_csv_rows(RECORDS_CSV):
        if not row.get("id"):
            continue
        row["amount"] = float(row.get("amount") or 0)
        row.setdefault("payment_method", "現金")
        row.setdefault("account", "現金錢包")
        rows.append(row)
    rows.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    return rows


def write_records(records):
    write_csv_rows(RECORDS_CSV, RECORD_FIELDS, records)


def read_budgets():
    budgets = {}
    for row in read_csv_rows(BUDGETS_CSV):
        if row.get("month"):
            budgets[row["month"]] = float(row.get("budget") or 0)
    return budgets


def write_budgets(budgets):
    rows = [{"month": m, "budget": b} for m, b in sorted(budgets.items())]
    write_csv_rows(BUDGETS_CSV, BUDGET_FIELDS, rows)


def read_accounts():
    accounts = []
    for row in read_csv_rows(ACCOUNTS_CSV):
        if not row.get("id"):
            continue
        row["initial_balance"] = float(row.get("initial_balance") or 0)
        accounts.append(row)
    return accounts


def write_accounts(accounts):
    write_csv_rows(ACCOUNTS_CSV, ACCOUNT_FIELDS, accounts)


def read_stocks():
    stocks = []
    for row in read_csv_rows(STOCKS_CSV):
        if not row.get("id"):
            continue
        row["shares"] = float(row.get("shares") or 0)
        row["avg_cost"] = float(row.get("avg_cost") or 0)
        stocks.append(row)
    return stocks


def write_stocks(stocks):
    write_csv_rows(STOCKS_CSV, STOCK_FIELDS, stocks)


def compute_account_balances(accounts, records):
    balances = {a["name"]: a["initial_balance"] for a in accounts}
    for r in records:
        acc_name = r.get("account") or ""
        if acc_name in balances:
            if r["type"] == "income":
                balances[acc_name] += r["amount"]
            else:
                balances[acc_name] -= r["amount"]
    return balances


def fetch_stock_price(symbol: str):
    """Fetch latest stock price and name (TWSE official API for Taiwan stocks, Yahoo Finance fallback)."""
    import json
    import urllib.request
    import urllib.parse

    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "application/json",
    }

    # 1) Try official TWSE API for Taiwan stock codes (avoids Yahoo 429 and gives Chinese name!)
    clean_sym = symbol.upper().strip()
    tw_code = ""
    if clean_sym.endswith(".TW"):
        tw_code = clean_sym[:-3]
    elif clean_sym.endswith(".TWO"):
        tw_code = clean_sym[:-4]
    elif clean_sym.isdigit():
        tw_code = clean_sym

    if tw_code:
        for prefix in ("tse", "otc"):
            try:
                tw_url = f"https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch={prefix}_{tw_code}.tw&json=1&delay=0"
                req = urllib.request.Request(tw_url, headers=headers)
                with urllib.request.urlopen(req, timeout=10) as resp:
                    tw_data = json.loads(resp.read().decode("utf-8"))
                msg_list = tw_data.get("msgArray") or []
                if msg_list:
                    info = msg_list[0]
                    name = (info.get("n") or info.get("nf") or "").strip()
                    price_str = info.get("z")
                    if not price_str or price_str == "-":
                        price_str = info.get("y")  # yesterday's close when market closed
                    if price_str and price_str != "-":
                        return round(float(price_str), 2), name
            except Exception:
                continue

    # 2) Fallback: Yahoo Finance (try query2 then query1)
    q_sym = f"{tw_code}.TW" if (tw_code and "." not in clean_sym) else clean_sym
    last_err = None
    for host in ("query2.finance.yahoo.com", "query1.finance.yahoo.com"):
        try:
            url = f"https://{host}/v8/finance/chart/{urllib.parse.quote(q_sym)}?interval=1d&range=5d"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            result = data.get("chart", {}).get("result")
            if not result:
                continue
            meta = result[0].get("meta", {})
            price = meta.get("regularMarketPrice")
            if price is None:
                closes = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
                closes = [c for c in closes if c is not None]
                if closes:
                    price = closes[-1]
            name = (meta.get("shortName") or meta.get("longName") or "").strip()
            if price is not None:
                return round(float(price), 2), name
        except Exception as ex:
            last_err = ex
            continue
    if last_err:
        raise last_err
    return None, ""


def parse_and_import_bank_csv(file_path: str, account_name: str, payment_method: str = "銀行轉帳") -> int:
    """Import a bank statement CSV (supports common Chinese/English column names)."""
    def pick(row, keys):
        for k in keys:
            if k in row and row[k] is not None and str(row[k]).strip() != "":
                return str(row[k]).strip()
        return ""

    def to_float(val: str) -> float:
        cleaned = val.replace(",", "").replace("$", "").replace("NT$", "").strip()
        if not cleaned:
            return 0.0
        return float(cleaned)

    records = read_records()
    imported = 0
    latest_bal = None
    with open(file_path, "r", newline="", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_date = pick(row, ["日期", "交易日期", "Date", "date"])
            note_parts = [
                pick(row, ["摘要"]),
                pick(row, ["備註", "說明", "交易說明", "Note", "note", "Description", "Memo"]),
                pick(row, ["註記"]),
            ]
            note = " · ".join([p for p in note_parts if p])
            raw_amt = pick(row, ["金額", "交易金額", "Amount", "amount"])
            raw_exp = pick(row, ["支出", "提款", "Debit", "debit", "Withdrawal"])
            raw_inc = pick(row, ["收入", "存入", "存款", "Credit", "credit", "Deposit"])
            raw_bal = pick(row, ["結餘", "餘額", "帳戶餘額", "Balance", "balance"])

            if latest_bal is None and raw_bal:
                try:
                    latest_bal = to_float(raw_bal)
                except Exception:
                    pass

            rec_type = "expense"
            amount = 0.0
            try:
                if raw_amt:
                    val = to_float(raw_amt)
                    if val < 0:
                        rec_type = "expense"
                        amount = abs(val)
                    else:
                        rec_type = "income"
                        amount = val
                elif raw_exp and to_float(raw_exp) > 0:
                    rec_type = "expense"
                    amount = to_float(raw_exp)
                elif raw_inc and to_float(raw_inc) > 0:
                    rec_type = "income"
                    amount = to_float(raw_inc)
            except Exception:
                continue

            if amount <= 0:
                continue

            norm_date = raw_date.replace("/", "-")[:10] if raw_date else datetime.now().strftime("%Y-%m-%d")
            records.append({
                "id": uuid.uuid4().hex[:10],
                "date": norm_date,
                "type": rec_type,
                "category": "其他支出" if rec_type == "expense" else "其他收入",
                "payment_method": payment_method,
                "account": account_name,
                "amount": round(amount, 2),
                "note": note,
            })
            imported += 1

    if imported > 0:
        write_records(records)
    if latest_bal is not None:
        net = sum(
            (r["amount"] if r["type"] == "income" else -r["amount"])
            for r in records
            if r.get("account") == account_name
        )
        accounts = read_accounts()
        for a in accounts:
            if a["name"] == account_name:
                a["initial_balance"] = round(latest_bal - net, 2)
                break
        write_accounts(accounts)
    return imported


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
        "stock_prices": {},
        "import_account": "主銀行帳戶",
    }

    def on_csv_picked(e: ft.FilePickerResultEvent):
        if not e.files:
            return
        file_path = e.files[0].path
        if not file_path:
            show_snack("無法讀取所選檔案路徑")
            return
        try:
            count = parse_and_import_bank_csv(file_path, state["import_account"])
            show_snack(f"成功匯入 {count} 筆紀錄至「{state['import_account']}」")
            render_tab()
        except Exception as ex:
            show_snack(f"匯入失敗：{ex}")

    file_picker = ft.FilePicker(on_result=on_csv_picked)
    page.overlay.append(file_picker)

    def open_import_dialog():
        accounts = read_accounts()
        acc_names = [a["name"] for a in accounts] or ["現金錢包"]
        acc_dd = ft.Dropdown(
            label="匯入到哪個銀行帳戶",
            options=[ft.dropdown.Option(a) for a in acc_names],
            value=acc_names[0],
        )

        def pick_file(e):
            state["import_account"] = acc_dd.value
            page.close(dlg)
            file_picker.pick_files(allowed_extensions=["csv"], allow_multiple=False)

        dlg = ft.AlertDialog(
            title=ft.Text("匯入銀行對帳單 (.csv)"),
            content=ft.Column(
                tight=True,
                controls=[
                    ft.Text("支援常見欄位：日期/交易日期、金額(負數為支出) 或 支出/存入、摘要/備註。", size=12, color=ft.colors.GREY_700),
                    acc_dd,
                ],
            ),
            actions=[
                ft.TextButton("取消", on_click=lambda e: page.close(dlg)),
                ft.ElevatedButton("選擇 CSV 檔案", on_click=pick_file),
            ],
        )
        page.open(dlg)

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
            writer.writerow(["ID", "日期", "類型", "分類", "付款方式", "帳戶", "金額", "備註"])
            for r in records:
                t_label = "支出" if r["type"] == "expense" else "收入"
                writer.writerow([
                    r["id"], r["date"], t_label, r["category"],
                    r.get("payment_method", ""), r.get("account", ""),
                    r["amount"], r.get("note", ""),
                ])
        show_snack(f"已匯出至: {out_path}")

    # --- Record Add / Edit Dialog ---
    def open_record_dialog(record=None):
        accounts = read_accounts()
        account_names = [a["name"] for a in accounts] or ["現金錢包"]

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
        pay_dropdown = ft.Dropdown(
            label="付款方式",
            options=[ft.dropdown.Option(p) for p in PAYMENT_METHODS],
            value=(record.get("payment_method") if record else PAYMENT_METHODS[0]) or PAYMENT_METHODS[0],
        )
        acc_dropdown = ft.Dropdown(
            label="帳戶 / 銀行",
            options=[ft.dropdown.Option(a) for a in account_names],
            value=(record.get("account") if record and record.get("account") in account_names else account_names[0]),
        )

        def switch_type(new_type):
            state["form_type"] = new_type
            cat_dropdown.options = [ft.dropdown.Option(c) for c in CATEGORIES[new_type]]
            cat_dropdown.value = CATEGORIES[new_type][0]
            btn_exp.style = ft.ButtonStyle(bgcolor=ft.colors.RED_100 if new_type == "expense" else None)
            btn_inc.style = ft.ButtonStyle(bgcolor=ft.colors.GREEN_100 if new_type == "income" else None)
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
                        r["payment_method"] = pay_dropdown.value
                        r["account"] = acc_dropdown.value
                        r["date"] = date_field.value.strip()
                        r["note"] = note_field.value.strip()
                        break
            else:
                records.append({
                    "id": uuid.uuid4().hex[:10],
                    "date": date_field.value.strip() or datetime.now().strftime("%Y-%m-%d"),
                    "type": state["form_type"],
                    "category": cat_dropdown.value,
                    "payment_method": pay_dropdown.value,
                    "account": acc_dropdown.value,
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
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    ft.Row([btn_exp, btn_inc]),
                    amount_field,
                    cat_dropdown,
                    pay_dropdown,
                    acc_dropdown,
                    date_field,
                    note_field,
                ],
            ),
            actions=actions,
        )
        page.open(dlg)

    # --- Budget Dialog ---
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

    # --- Account Add / Edit Dialog ---
    def open_account_dialog(account=None):
        name_field = ft.TextField(label="帳戶名稱 (例如：國泰世華、台新)", value=account["name"] if account else "")
        bal_field = ft.TextField(
            label="初始餘額",
            keyboard_type=ft.KeyboardType.NUMBER,
            value=str(account["initial_balance"]) if account else "0",
        )

        def save_acc(e):
            name = name_field.value.strip()
            if not name:
                show_snack("請輸入帳戶名稱")
                return
            try:
                init_bal = round(float(bal_field.value or 0), 2)
            except Exception:
                show_snack("請輸入正確的金額")
                return
            accounts = read_accounts()
            if account:
                for a in accounts:
                    if a["id"] == account["id"]:
                        a["name"] = name
                        a["initial_balance"] = init_bal
                        break
            else:
                accounts.append({
                    "id": "acc_" + uuid.uuid4().hex[:8],
                    "name": name,
                    "initial_balance": init_bal,
                })
            write_accounts(accounts)
            page.close(dlg)
            render_tab()

        def del_acc(e):
            accounts = [a for a in read_accounts() if a["id"] != account["id"]]
            write_accounts(accounts)
            page.close(dlg)
            render_tab()

        actions = [ft.TextButton("取消", on_click=lambda e: page.close(dlg))]
        if account:
            actions.append(ft.TextButton("刪除", on_click=del_acc, style=ft.ButtonStyle(color=ft.colors.RED)))
        actions.append(ft.ElevatedButton("儲存", on_click=save_acc))

        dlg = ft.AlertDialog(
            title=ft.Text("編輯帳戶" if account else "新增銀行帳戶"),
            content=ft.Column(tight=True, controls=[name_field, bal_field]),
            actions=actions,
        )
        page.open(dlg)

    # --- Stock Add / Edit Dialog ---
    def open_stock_dialog(stock=None):
        sym_field = ft.TextField(
            label="股票代號 (台股如 2330 或 2330.TW，海外如 AAPL)",
            value=stock["symbol"] if stock else "",
        )
        market_dd = ft.Dropdown(
            label="市場",
            options=[ft.dropdown.Option("台股"), ft.dropdown.Option("海外股")],
            value=(stock.get("market") if stock else "台股") or "台股",
        )
        name_field = ft.TextField(
            label="股票名稱 (選填，更新股價時會自動帶入)",
            value=stock.get("name", "") if stock else "",
        )
        shares_field = ft.TextField(
            label="股數",
            keyboard_type=ft.KeyboardType.NUMBER,
            value=str(stock["shares"]) if stock else "",
        )
        cost_field = ft.TextField(
            label="平均成本價",
            keyboard_type=ft.KeyboardType.NUMBER,
            value=str(stock["avg_cost"]) if stock else "",
        )
        note_field = ft.TextField(label="備註", value=stock.get("note", "") if stock else "")

        def save_stock(e):
            sym = sym_field.value.strip().upper()
            if not sym:
                show_snack("請輸入股票代號")
                return
            try:
                shares = float(shares_field.value or 0)
                cost = float(cost_field.value or 0)
            except Exception:
                show_snack("股數與成本請輸入數字")
                return
            stocks = read_stocks()
            if stock:
                for s in stocks:
                    if s["id"] == stock["id"]:
                        s["symbol"] = sym
                        s["name"] = name_field.value.strip()
                        s["market"] = market_dd.value or "台股"
                        s["shares"] = shares
                        s["avg_cost"] = cost
                        s["note"] = note_field.value.strip()
                        break
            else:
                stocks.append({
                    "id": "stk_" + uuid.uuid4().hex[:8],
                    "symbol": sym,
                    "name": name_field.value.strip(),
                    "market": market_dd.value or "台股",
                    "shares": shares,
                    "avg_cost": cost,
                    "note": note_field.value.strip(),
                })
            write_stocks(stocks)
            page.close(dlg)
            render_tab()

        def del_stock(e):
            stocks = [s for s in read_stocks() if s["id"] != stock["id"]]
            write_stocks(stocks)
            page.close(dlg)
            render_tab()

        actions = [ft.TextButton("取消", on_click=lambda e: page.close(dlg))]
        if stock:
            actions.append(ft.TextButton("刪除", on_click=del_stock, style=ft.ButtonStyle(color=ft.colors.RED)))
        actions.append(ft.ElevatedButton("儲存", on_click=save_stock))

        dlg = ft.AlertDialog(
            title=ft.Text("編輯持股" if stock else "新增股票"),
            content=ft.Column(tight=True, controls=[market_dd, sym_field, name_field, shares_field, cost_field, note_field]),
            actions=actions,
        )
        page.open(dlg)

    def refresh_stock_prices(e):
        stocks = read_stocks()
        if not stocks:
            show_snack("尚未新增任何股票")
            return
        updated = 0
        changed_name = False
        last_err = ""
        for s in stocks:
            query_sym = s["symbol"]
            if (s.get("market") == "台股") and ("." not in query_sym):
                query_sym = f"{query_sym}.TW"
            try:
                price, api_name = fetch_stock_price(query_sym)
                if price is not None:
                    state["stock_prices"][s["symbol"]] = price
                    updated += 1
                if api_name and not s.get("name"):
                    s["name"] = api_name
                    changed_name = True
            except Exception as ex:
                last_err = str(ex)
        if changed_name:
            write_stocks(stocks)
        if updated > 0:
            show_snack(f"已更新 {updated}/{len(stocks)} 檔股價")
        elif last_err:
            show_snack(f"更新失敗：{last_err[:60]}")
        else:
            show_snack("找不到股價資料（請確認代號如 2330.TW 或 AAPL）")
        render_tab()

    # --- UI Renderers ---
    def build_record_tile(r):
        is_exp = r["type"] == "expense"
        color = ft.colors.RED_600 if is_exp else ft.colors.GREEN_600
        sign = "-" if is_exp else "+"
        parts = [r["date"], r.get("payment_method", "現金"), r.get("account", "")]
        if r.get("note"):
            parts.append(r["note"])
        subtitle = " · ".join([p for p in parts if p])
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

    def render_accounts():
        accounts = read_accounts()
        records = read_records()
        balances = compute_account_balances(accounts, records)
        total_assets = sum(balances.values())

        acc_tiles = []
        for a in accounts:
            bal = balances.get(a["name"], 0)
            acc_tiles.append(
                ft.ListTile(
                    leading=ft.Icon(ft.icons.ACCOUNT_BALANCE_WALLET, color=ft.colors.INDIGO_600),
                    title=ft.Text(a["name"], weight=ft.FontWeight.W_600),
                    subtitle=ft.Text(f"初始餘額 {fmt(a['initial_balance'])}", size=12),
                    trailing=ft.Text(
                        fmt(bal),
                        color=ft.colors.GREEN_700 if bal >= 0 else ft.colors.RED_600,
                        weight=ft.FontWeight.BOLD,
                        size=15,
                    ),
                    on_click=lambda e, acc=a: open_account_dialog(acc),
                )
            )

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Container(
                    bgcolor=ft.colors.TEAL_600,
                    border_radius=16,
                    padding=20,
                    content=ft.Column([
                        ft.Text("總資產餘額", color=ft.colors.WHITE70, size=13),
                        ft.Text(fmt(total_assets), color=ft.colors.WHITE, size=30, weight=ft.FontWeight.BOLD),
                    ]),
                ),
                ft.Row([
                    ft.Text("銀行帳戶與錢包", weight=ft.FontWeight.BOLD, size=16),
                    ft.TextButton("＋ 新增帳戶", on_click=lambda e: open_account_dialog()),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Card(content=ft.Column(acc_tiles or [ft.Container(ft.Text("尚無帳戶"), padding=16)])),
                ft.ElevatedButton(
                    "匯入銀行對帳單 (.csv)",
                    icon=ft.icons.UPLOAD_FILE,
                    on_click=lambda e: open_import_dialog(),
                ),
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

    def render_stocks():
        stocks = read_stocks()
        tw_tiles, os_tiles = [], []
        tw_val, os_val = 0, 0
        total_cost = 0
        total_val = 0
        has_live = False

        for s in stocks:
            cost_val = s["shares"] * s["avg_cost"]
            total_cost += cost_val
            live_price = state["stock_prices"].get(s["symbol"])
            if live_price is not None:
                has_live = True
                mkt_val = s["shares"] * live_price
                pnl = mkt_val - cost_val
                pnl_color = ft.colors.GREEN_700 if pnl >= 0 else ft.colors.RED_600
                trailing = ft.Column(
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.END,
                    controls=[
                        ft.Text(fmt(mkt_val), weight=ft.FontWeight.BOLD),
                        ft.Text(f"{'+' if pnl >= 0 else ''}{fmt(pnl)}", color=pnl_color, size=12),
                    ],
                )
                sub = f"{s['shares']} 股 · 成本 {s['avg_cost']} · 現價 {live_price}"
            else:
                mkt_val = cost_val
                trailing = ft.Text(fmt(cost_val), weight=ft.FontWeight.BOLD)
                sub = f"{s['shares']} 股 · 成本 {s['avg_cost']} (尚未更新現價)"

            total_val += mkt_val
            display_title = f"{s['symbol']} {s['name']}" if s.get("name") else s["symbol"]
            tile = ft.ListTile(
                leading=ft.Icon(ft.icons.SHOW_CHART, color=ft.colors.INDIGO_600),
                title=ft.Text(display_title, weight=ft.FontWeight.BOLD),
                subtitle=ft.Text(sub, size=12),
                trailing=trailing,
                on_click=lambda e, stk=s: open_stock_dialog(stk),
            )
            market = s.get("market") or ("台股" if s["symbol"].endswith((".TW", ".TWO")) or s["symbol"].isdigit() else "海外股")
            if market == "海外股":
                os_tiles.append(tile)
                os_val += mkt_val
            else:
                tw_tiles.append(tile)
                tw_val += mkt_val

        summary_note = "已更新即時市值" if has_live else "離線顯示成本市值（有網路時可點更新）"
        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Container(
                    bgcolor=ft.colors.BLUE_GREY_800,
                    border_radius=16,
                    padding=20,
                    content=ft.Column([
                        ft.Text("持股總市值", color=ft.colors.WHITE70, size=13),
                        ft.Text(fmt(total_val), color=ft.colors.WHITE, size=28, weight=ft.FontWeight.BOLD),
                        ft.Text(f"總成本 {fmt(total_cost)} · {summary_note}", color=ft.colors.WHITE70, size=11),
                    ]),
                ),
                ft.Row([
                    ft.ElevatedButton("更新股價", icon=ft.icons.REFRESH, on_click=refresh_stock_prices),
                    ft.TextButton("＋ 新增股票", on_click=lambda e: open_stock_dialog()),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Row([
                    ft.Text("台股", weight=ft.FontWeight.BOLD, size=16),
                    ft.Text(fmt(tw_val), color=ft.colors.INDIGO_600, weight=ft.FontWeight.BOLD),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Card(content=ft.Column(tw_tiles or [ft.Container(ft.Text("尚無台股持股", color=ft.colors.GREY), padding=14)])),
                ft.Row([
                    ft.Text("海外股", weight=ft.FontWeight.BOLD, size=16),
                    ft.Text(fmt(os_val), color=ft.colors.TEAL_700, weight=ft.FontWeight.BOLD),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Card(content=ft.Column(os_tiles or [ft.Container(ft.Text("尚無海外股持股", color=ft.colors.GREY), padding=14)])),
            ],
        )

    def render_more():
        records = [r for r in get_month_records() if r["type"] == "expense"]
        totals = {}
        pay_totals = {}
        for r in records:
            totals[r["category"]] = totals.get(r["category"], 0) + r["amount"]
            pm = r.get("payment_method", "現金")
            pay_totals[pm] = pay_totals.get(pm, 0) + r["amount"]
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

        pay_rows = [
            ft.Row([ft.Text(pm), ft.Text(fmt(val), weight=ft.FontWeight.BOLD)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
            for pm, val in sorted(pay_totals.items(), key=lambda x: x[1], reverse=True)
        ]

        return ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Text(f"{state['month']} 支出分類比例", weight=ft.FontWeight.BOLD, size=16),
                ft.Card(content=ft.Container(padding=14, content=ft.Column(bars or [ft.Text("本月尚無支出")], spacing=10))),
                ft.Text(f"{state['month']} 付款方式統計", weight=ft.FontWeight.BOLD, size=16),
                ft.Card(content=ft.Container(padding=14, content=ft.Column(pay_rows or [ft.Text("本月尚無支出")], spacing=8))),
                ft.Card(
                    content=ft.Container(
                        padding=14,
                        content=ft.Column([
                            ft.Text("匯出 CSV / Excel", weight=ft.FontWeight.BOLD, size=15),
                            ft.ElevatedButton("匯出本月紀錄 (.csv)", on_click=lambda e: export_csv(True)),
                            ft.OutlinedButton("匯出全部紀錄 (.csv)", on_click=lambda e: export_csv(False)),
                        ], spacing=8),
                    )
                ),
            ],
        )

    def render_tab():
        t = state["tab"]
        if t == 0:
            content.content = render_home()
        elif t == 1:
            content.content = render_accounts()
        elif t == 2:
            content.content = render_records()
        elif t == 3:
            content.content = render_stocks()
        else:
            content.content = render_more()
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
            ft.NavigationBarDestination(icon=ft.icons.ACCOUNT_BALANCE, label="帳戶"),
            ft.NavigationBarDestination(icon=ft.icons.LIST_ALT, label="明細"),
            ft.NavigationBarDestination(icon=ft.icons.SHOW_CHART, label="股票"),
            ft.NavigationBarDestination(icon=ft.icons.PIE_CHART, label="統計"),
        ],
    )

    page.add(content)
    render_tab()


if __name__ == "__main__":
    ft.app(target=main)
