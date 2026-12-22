#!/usr/bin/env python3
"""依 products.json／shipping.json／store_info.json 產生可下載的 Excel 訂購單 order-form.xlsx。

彙整後台改了商品、價格、運費時，GitHub Actions（seo.yml）會自動重跑，不用手改。
冷凍饅頭（規格二含「無糖」）有原味＋無糖兩欄；迷你饅頭留口味欄；其他商品一欄包數，「N包優惠」自動算。
"""
import io, json, re, zipfile
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'order-form.xlsx'

products = [p for p in json.loads((ROOT / 'products.json').read_text('utf-8')) if p.get('active')]
ship = json.loads((ROOT / 'shipping.json').read_text('utf-8'))['home']
store = json.loads((ROOT / 'store_info.json').read_text('utf-8'))
m = re.search(r"MINI_FLAVORS\s*=\s*\[([^\]]*)\]", (ROOT / 'index.html').read_text('utf-8'))
MINI_FLAVORS = re.findall(r"'([^']+)'", m.group(1)) if m else []

FW = str.maketrans('０１２３４５６７８９', '0123456789')
NUTS = {'腰果', '核桃', '南瓜子', '葵瓜子', '杏仁條', '甜杏仁條', '松子'}
DROP = {'麵粉', '水', '老麵', '酵母'}


def short_ing(text):
    """成分縮短：拿掉麵粉、水、老麵、酵母，6 種堅果合成一個詞。"""
    parts = [t.strip() for t in re.split('[、，,]', (text or '').rstrip('。. ')) if t.strip()]
    out, nut_done = [], False
    nuts = sum(t in NUTS for t in parts) >= 5
    for t in parts:
        if t in DROP:
            continue
        t = t.replace('台灣麥之田的紅麴粉', '紅麴')
        if nuts and t in NUTS:
            if not nut_done:
                out.append('6種堅果'); nut_done = True
            continue
        out.append(t)
    # 黑糖、黃豆是每種都有的麵皮材料，放最後，先讓客人看到內餡
    tail = [t for t in out if '黑糖' in t or '黃豆' in t]
    return '、'.join([t for t in out if t not in tail] + tail)


def deal(p):
    """「2包優惠 200」→ (2, 200)；沒有優惠回 None。"""
    n = (p.get('variant2_name') or '').translate(FW)
    mm = re.match(r'(\d+)\s*包優惠', n)
    if mm and p.get('variant2_price'):
        return int(mm.group(1)), int(p['variant2_price'])
    return None


is_ns = lambda p: '無糖' in (p.get('variant2_name') or '') and p.get('variant2_price')
mantou = [p for p in products if is_ns(p)]
combo = [p for p in products if not is_ns(p) and ('饅頭' in p['name'] or '綜合包' in p['name'])]
snacks = [p for p in products if p not in mantou and p not in combo]

# ── 樣式 ──
FONT = '新細明體'
thin = Side(style='thin'); med = Side(style='medium')
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
F = lambda sz=12, b=False, color=None: Font(name=FONT, size=sz, bold=b, color=color)
CENTER = Alignment(horizontal='center', vertical='center', wrap_text=True)
LEFT = Alignment(horizontal='left', vertical='center', wrap_text=True)
RIGHT = Alignment(horizontal='right', vertical='center')
GRAY = PatternFill('solid', fgColor='EEEEEE')
FILL_IN = PatternFill('solid', fgColor='FFFBD6')   # 客人要填的格子
MONEY = '"$"#,##0;-"$"#,##0;"$"0'
PRICE = '#,##0'

wb = Workbook(); ws = wb.active; ws.title = '訂購單'
for col, w in zip('ABCDEFG', (20, 40, 9, 9, 10, 9, 12)):
    ws.column_dimensions[col].width = w
row = 1


def put(r, c, v=None, font=None, align=CENTER, fill=None, fmt=None):
    cell = ws.cell(r, c, v)
    cell.font = font or F(); cell.alignment = align; cell.border = BOX
    if fill: cell.fill = fill
    if fmt: cell.number_format = fmt
    return cell


def line(text, sz=12, b=False, color=None, h=22, align=CENTER, fill=None):
    global row
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=7)
    put(row, 1, text, F(sz, b, color), align, fill)
    for c in range(2, 8): put(row, c, fill=fill)
    ws.row_dimensions[row].height = h
    row += 1


def label_value(label, label2=None, h=26):
    """收件資料列：標籤＋空白填寫格（有第二組就切兩半）。"""
    global row
    put(row, 1, label, F(13))
    if label2:
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=3)
        put(row, 2, fill=FILL_IN); put(row, 3, fill=FILL_IN)
        ws.merge_cells(start_row=row, start_column=4, end_row=row, end_column=5)
        put(row, 4, label2, F(13)); put(row, 5)
        ws.merge_cells(start_row=row, start_column=6, end_row=row, end_column=7)
        put(row, 6, fill=FILL_IN); put(row, 7, fill=FILL_IN)
    else:
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=7)
        for c in range(2, 8): put(row, c, fill=FILL_IN)
    ws.row_dimensions[row].height = h
    row += 1


def header(cols, h=34):
    global row
    for c, t in enumerate(cols, 1):
        put(row, c, t, F(11, True), fill=GRAY)
    ws.row_dimensions[row].height = h
    row += 1


fee, free = ship['fee'], ship['free']
line('方王媽媽堅果饅頭　訂購單', 20, True, h=34)
line(f'冷凍宅配：本島同地址單趟未滿 {free:,} 元運費 {fee} 元，滿 {free:,} 元免運費。\n'
     '離島同地址單趟：饅頭 30 顆內 260 元、60 顆內 340 元、90 顆內 400 元。', 12, h=40, align=LEFT)
line('008 華南銀行 積穗分行　180-200-393-588　方王寶珠\n（最晚出貨前須匯款，匯款後請來電或 LINE 告知帳號後 5 碼）', 13, True, h=40)
ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
put(row, 1, '訂購日期：　　　　年　　　　月　　　　日', F(12, True))
for c in (2, 3): put(row, c)
ws.merge_cells(start_row=row, start_column=4, end_row=row, end_column=7)
put(row, 4, '請 以 正 楷 字 體 書 寫', F(12, True))
for c in (5, 6, 7): put(row, c)
ws.row_dimensions[row].height = 22; row += 1
label_value('收件人姓名', '電話(市話)')
label_value('訂購人姓名', '行動電話')
label_value('寄送地址')
label_value('希望到貨日／備註')
line('須提前預訂', 13, True, 'C00000', h=24)

sub_rows = []

# ── 一、冷凍饅頭 ──
line('一、冷凍饅頭（每包 5 顆，每顆 150 克）　原味以「包」計、無糖以「4 包一組」計', 12, True, h=24, align=LEFT, fill=GRAY)
header(['品項', '成分', '原味\n每包', '原味\n包數', '無糖\n4包組', '無糖\n組數', '小計'])
for p in mantou:
    r = row
    put(r, 1, p['name'], F(13, True))
    put(r, 2, short_ing((p.get('detail') or {}).get('ingredients')), F(10), LEFT)
    put(r, 3, int(p['variant1_price']), F(14, True), fmt=PRICE)
    put(r, 4, None, F(14), fill=FILL_IN)
    put(r, 5, int(p['variant2_price']), F(14, True), fmt=PRICE)
    put(r, 6, None, F(14), fill=FILL_IN)
    put(r, 7, f'=IF(AND(D{r}="",F{r}=""),"",C{r}*N(D{r})+E{r}*N(F{r}))', F(13), RIGHT, fmt=MONEY)
    ws.row_dimensions[r].height = 30
    sub_rows.append(r); row += 1

# ── 二、綜合包、迷你 ──
if combo:
    line('二、綜合包・客製化迷你饅頭', 12, True, h=24, align=LEFT, fill=GRAY)
    header(['品項', '內容／口味', '單價', '數量', '單位', '', '小計'], h=24)
    for p in combo:
        r = row
        spec = (p.get('detail') or {}).get('spec') or ''
        mini = p.get('id') == 'mini'
        unit = '組' if '組' in (p.get('variant1_name') or '') else '包'
        if mini:
            desc = f'{spec}\n口味（1～2 種）：＿＿＿＿＋＿＿＿＿\n可選：{"、".join(MINI_FLAVORS)}'
        else:
            desc = spec
        put(r, 1, p['name'], F(13, True))
        put(r, 2, desc, F(10), LEFT, fill=FILL_IN if mini else None)
        put(r, 3, int(p['variant1_price']), F(14, True), fmt=PRICE)
        put(r, 4, None, F(14), fill=FILL_IN)
        put(r, 5, unit, F(12)); put(r, 6)
        put(r, 7, f'=IF(D{r}="","",C{r}*D{r})', F(13), RIGHT, fmt=MONEY)
        ws.row_dimensions[r].height = 52 if mini else 30
        sub_rows.append(r); row += 1

# ── 三、點心零嘴 ──
if snacks:
    line('三、點心零嘴', 12, True, h=24, align=LEFT, fill=GRAY)
    header(['品項', '規格', '單價', '包數', '優惠', '', '小計'], h=24)
    for p in snacks:
        r = row
        d = p.get('detail') or {}
        spec = (d.get('spec') or p.get('variant1_name') or '').strip()
        ing = (d.get('ingredients') or '').rstrip('。')
        desc = spec + (f'　{ing}' if ing and len(ing) <= 18 else '')
        price = int(p['variant1_price']); dl = deal(p)
        put(r, 1, p['name'], F(12, True))
        put(r, 2, desc, F(10), LEFT)
        put(r, 3, price, F(13, True), fmt=PRICE)
        put(r, 4, None, F(13), fill=FILL_IN)
        put(r, 5, f'{dl[0]}包{dl[1]}' if dl else '', F(10)); put(r, 6)
        if dl:
            k, dp = dl
            g = f'=IF(D{r}="","",INT(D{r}/{k})*{dp}+MOD(D{r},{k})*C{r})'
        else:
            g = f'=IF(D{r}="","",C{r}*D{r})'
        put(r, 7, g, F(13), RIGHT, fmt=MONEY)
        ws.row_dimensions[r].height = 24
        sub_rows.append(r); row += 1

# ── 合計 ──
first, last = sub_rows[0], sub_rows[-1]


def total_row(label, formula, note='', bold=False, color=None):
    global row
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
    put(row, 1, note, F(12, True, color))
    for c in (2, 3, 4): put(row, c)
    ws.merge_cells(start_row=row, start_column=5, end_row=row, end_column=6)
    put(row, 5, label, F(13, True)); put(row, 6)
    put(row, 7, formula, F(15 if bold else 13, bold), RIGHT, fmt=MONEY)
    ws.row_dimensions[row].height = 26
    row += 1


sub_r = row
total_row('小　計', f'=SUM(G{first}:G{last})', '匯 款 請 含 運 費')
ship_r = row
total_row('運　費', f'=IF(G{sub_r}=0,0,IF(G{sub_r}<{free},{fee},0))',
          f'未滿 {free:,} 元運費 {fee} 元；滿 {free:,} 元（含）免運費', color='C00000')
total_row('總　計', f'=G{sub_r}+G{ship_r}', '離島運費另計，以店家回覆為準', bold=True)

line('出貨日期：　　　　年　　　　月　　　　日（店家填寫用）　到貨日 1～3 天', 11, h=22)
line(f'填好後請傳到官方 LINE：@a22255663　或來電 02-2225-5663\n'
     f'www.a22255663.com.tw　{store.get("address", "")}', 12, True, h=40)

ws.print_area = f'A1:G{row - 1}'
ws.page_setup.paperSize = ws.PAPERSIZE_A4
ws.page_setup.orientation = 'portrait'
ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 1
ws.sheet_properties.pageSetUpPr.fitToPage = True
ws.print_options.horizontalCentered = True
ws.page_margins.left = ws.page_margins.right = 0.3
ws.page_margins.top = ws.page_margins.bottom = 0.4
wb.calculation.fullCalcOnLoad = True

# 存檔：固定時間戳記，內容沒變時檔案就一模一樣，不會每次都多一個 commit
buf = io.BytesIO(); wb.save(buf)
src = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
out = io.BytesIO()
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for info in src.infolist():
        data = src.read(info.filename)
        if info.filename == 'docProps/core.xml':
            data = re.sub(rb'(<dcterms:(?:created|modified)[^>]*>)[^<]*', rb'\g<1>2026-01-01T00:00:00Z', data)
        zi = zipfile.ZipInfo(info.filename, (2026, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, data)
OUT.write_bytes(out.getvalue())
print(f'order-form.xlsx：冷凍饅頭 {len(mantou)}、綜合/迷你 {len(combo)}、點心 {len(snacks)} 項')
