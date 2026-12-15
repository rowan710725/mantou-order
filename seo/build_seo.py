#!/usr/bin/env python3
"""依 products.json／shipping.json／store_info.json／seo/faq.json 產生給 Google 與 AI 看的資料：
  - index.html 裡 SEO-JSONLD 區塊（店家、商品、常見問題的結構化資料）
  - faq.html 裡 SEO-FAQ 區塊（看得到的「常見問題」）與 FAQPage 結構化資料
  - llms.txt（給 AI 看的店家介紹）
  - sitemap.xml
彙整後台改商品／價格／運費後，GitHub Actions 會自動重跑這支（.github/workflows/seo.yml）。
"""
import datetime
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://www.a22255663.com.tw/"
NAME = "方王媽媽堅果饅頭"
PHONE = "02-2225-5663"
LINE_ID = "@a22255663"
FB = "https://www.facebook.com/a22255663"
DESC = ("新北市中和區 20 年手工堅果饅頭。古法老麵發酵、非基改黃豆、寶山黑糖，包入六種堅果與煙燻乳酪，"
        "口感紮實不膨鬆、無添加防腐劑，可客製無糖饅頭。全台冷凍宅配、7-11／全家超商取貨、中和門市自取，適合團購、送禮與早餐。")
KEYWORDS = ["堅果饅頭", "手工饅頭", "無糖饅頭", "黑糖饅頭", "乳酪饅頭", "老麵饅頭", "冷凍饅頭宅配", "饅頭團購",
            "中和饅頭", "新北饅頭", "雙和美食", "健康早餐", "饅頭伴手禮", "煙燻乳酪饅頭", "芋頭饅頭", "地瓜饅頭", "蔓越莓饅頭"]


def load(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return json.load(f)


def money(n):
    return f"{n:,}"


def is_bread(p):
    return "每包 5 顆" in (p.get("detail") or {}).get("spec", "") and p["id"] != "lotus"


def has_v2(p):
    return bool(p.get("variant2_name")) and (p.get("variant2_price") or 0) > 0


def product_text(p):
    d = p.get("detail") or {}
    parts = [p.get("desc", ""), d.get("text", "")]
    s = "。".join(x.strip().rstrip("。") for x in parts if x.strip())
    return s if s.endswith(("！", "？", "。")) else s + "。"


def price_line(p):
    s = f"{p['variant1_name'].strip()} ${money(p['variant1_price'])}" if p.get("variant1_name") else f"${money(p['variant1_price'])}"
    if has_v2(p):
        s += f"；{p['variant2_name'].strip()} ${money(p['variant2_price'])}"
    return s


DAY_MAP = {"一": "Monday", "二": "Tuesday", "三": "Wednesday", "四": "Thursday", "五": "Friday", "六": "Saturday", "日": "Sunday"}
DAY_ORDER = list(DAY_MAP)


def opening_hours(lines):
    out = []
    for line in lines:
        m = re.match(r"週([一二三四五六日])(?:[～~\-]([一二三四五六日]))?\s*(\d{1,2}:\d{2})\s*[-～~]\s*(\d{1,2}:\d{2})", line.replace("　", " "))
        if not m:
            continue
        a, b, o, c = m.groups()
        days = DAY_ORDER[DAY_ORDER.index(a):DAY_ORDER.index(b or a) + 1]
        out.append({"@type": "OpeningHoursSpecification", "dayOfWeek": [DAY_MAP[x] for x in days],
                    "opens": o.zfill(5), "closes": c.zfill(5)})
    return out


def main():
    products = [p for p in load("products.json") if p.get("active", True)]
    ship = load("shipping.json")
    store = load("store_info.json")
    faq_src = load("seo/faq.json")
    media = load("media_content.json")
    media_names = list(dict.fromkeys(re.sub(r"\s*第.*集$", "", v["title"]) for v in media.get("videos", [])))
    press_names = list(dict.fromkeys(re.sub(r"[ⅠⅡⅢⅣⅤ]+$", "", x["name"]).strip() for x in media.get("press", [])))
    today = datetime.date.today().isoformat()

    breads = [p for p in products if is_bread(p)]
    sugarfree = [p for p in breads if has_v2(p) and "無糖" in p["variant2_name"]]
    snacks = [p for p in products if not is_bread(p) and p["id"] not in ("lotus", "mini")]
    sf_prices = sorted({p["variant2_price"] for p in sugarfree}) or [0]
    hours_text = "、".join(h.replace("　", " ") for h in store["hours"])

    fill = {
        "bread_list": "饅頭有" + "、".join(p["name"] for p in breads),
        "snack_list": "、".join(p["name"] for p in snacks[:6]),
        "sugarfree_list": "、".join(p["name"] for p in sugarfree),
        "sf_high": money(sf_prices[-1]), "sf_low": money(sf_prices[0]),
        "home_fee": money(ship["home"]["fee"]), "home_free": money(ship["home"]["free"]), "home_cod": money(ship["home"]["cod"]),
        "hmp_fee": money(ship["hmp"]["fee"]), "hmp_free": money(ship["hmp"]["free"]),
        "myship_fee": money(ship["myship"]["fee"]), "myship_free": money(ship["myship"]["free"]),
        "address": store["address"], "hours": hours_text,
        "media_list": "、".join(media_names[:8]),
    }
    faq = [{"q": x["q"], "a": x["a"].format(**fill), "show": x.get("show")} for x in faq_src]
    lists = {"breads": [p["name"] for p in breads], "sugarfree": [p["name"] for p in sugarfree],
             "snacks": list(dict.fromkeys(re.sub(r"\s*[（(].*?[)）]$", "", p["name"]) for p in snacks)), "hours": [h.replace("　", " ") for h in store["hours"]]}

    # ── 結構化資料 ──
    store_id = SITE + "#store"
    graph = [
        {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": NAME, "inLanguage": "zh-TW", "publisher": {"@id": store_id}},
        {"@type": "Bakery", "@id": store_id, "name": NAME, "alternateName": ["方王媽媽", "方王媽媽饅頭"],
         "description": DESC, "url": SITE, "telephone": "+886-2-2225-5663",
         "image": SITE + "zp.jpeg", "logo": SITE + "favicon-192.png",
         "address": {"@type": "PostalAddress", "streetAddress": re.sub(r"^.*?區", "", store["address"]),
                     "addressLocality": "中和區", "addressRegion": "新北市", "addressCountry": "TW"},
         "openingHoursSpecification": opening_hours(store["hours"]),
         "priceRange": f"NT${min(p['variant1_price'] for p in products)}-{max(p['variant1_price'] for p in products)}",
         "servesCuisine": "饅頭", "areaServed": "TW", "currenciesAccepted": "TWD",
         "paymentAccepted": "現金, 銀行轉帳, 數位支付, 貨到付款",
         "keywords": "、".join(KEYWORDS),
         "sameAs": [FB, "https://line.me/R/ti/p/" + LINE_ID]},
    ]
    for p in products:
        offers = [{"@type": "Offer", "name": p.get("variant1_name") or p["name"], "price": p["variant1_price"], "priceCurrency": "TWD",
                   "availability": "https://schema.org/InStock", "url": f"{SITE}?p={p['id']}", "seller": {"@id": store_id}}]
        if has_v2(p):
            offers.append({**offers[0], "name": p["variant2_name"], "price": p["variant2_price"]})
        item = {"@type": "Product", "name": p["name"], "sku": p["id"], "description": product_text(p),
                "image": SITE + p["img"], "brand": {"@type": "Brand", "name": NAME}, "offers": offers}
        if p.get("detail", {}).get("spec"):
            item["size"] = p["detail"]["spec"]
        graph.append(item)
    jsonld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1).replace("</", "<\\/")
    # 常見問題的結構化資料放在看得到問答的 faq.html（首頁 12-15 起不顯示問答）
    faq_ld = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "url": SITE + "faq", "mainEntity": [
        {"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": x["a"]}} for x in faq]},
        ensure_ascii=False, indent=1).replace("</", "<\\/")

    # ── 常見問題頁（看得到的） ──
    def inline(t):
        """填入變數、跳脫，再把 [文字](網址) 變成連結"""
        t = html.escape(t.format(**fill))
        return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}"'
                      + (' target="_blank" rel="noopener"' if m.group(2).startswith("http") else "") + f'>{m.group(1)}</a>', t)

    def items(v):
        return lists[v] if isinstance(v, str) else v

    def show_html(blocks):
        out = []
        for b in blocks:
            if "h" in b:
                out.append(f'<h3>{inline(b["h"])}</h3>')
            if "p" in b:
                out.append(f'<p>{inline(b["p"])}</p>')
            for tag in ("ul", "ol"):
                if tag in b:
                    out.append(f'<{tag}>' + "".join(f"<li>{inline(i)}</li>" for i in items(b[tag])) + f'</{tag}>')
            if "tags" in b:
                out.append('<div class="fq-tags">' + "".join(f"<span>{html.escape(i)}</span>" for i in items(b["tags"])) + "</div>")
            if "table" in b:
                head, *rows = b["table"]
                out.append('<table><tr>' + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"
                           + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>")
            if "note" in b:
                out.append(f'<p class="fq-note">{inline(b["note"])}</p>')
        return "".join(out)

    faq_html = "\n".join(
        f'        <details class="faq-item"><summary>{html.escape(x["q"])}</summary><div class="fq-a">'
        + (show_html(x["show"]) if x["show"] else f'<p>{html.escape(x["a"])}</p>') + '</div></details>' for x in faq)

    blocks = {"index.html": (("SEO-JSONLD", f'<script type="application/ld+json">\n{jsonld}\n</script>'),),
              "faq.html": (("SEO-JSONLD", f'<script type="application/ld+json">\n{faq_ld}\n</script>'), ("SEO-FAQ", faq_html))}
    for page, parts in blocks.items():
        path = os.path.join(ROOT, page)
        with open(path, encoding="utf-8") as f:
            old = f.read()
        new = old
        for tag, body in parts:
            pat = re.compile(rf"(<!-- {tag}-START[^>]*-->\n).*?(\n\s*<!-- {tag}-END -->)", re.S)
            assert len(pat.findall(new)) == 1, f"{page} 找不到 {tag} 區塊"
            new = pat.sub(lambda m: m.group(1) + body + m.group(2), new)
        if new != old:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)

    # ── llms.txt ──
    L = [f"# {NAME}", "", f"> {DESC}", "",
         "## 店家資訊",
         f"- 官網（線上訂購）：{SITE}",
         f"- 門市地址：{store['address']}（門市自取，請先預訂）",
         f"- 營業時間：{hours_text}（週六來之前請先告知）",
         f"- 訂購電話：{PHONE}",
         f"- 官方 LINE：{LINE_ID}",
         f"- Facebook：{FB}",
         f"- 媒體報導：{SITE}media",
         f"- 常見問題：{SITE}faq",
         "- 檢驗：無添加防腐劑，台北市衛生局檢驗合格；SGS 檢驗不含塑化劑、不含毒澱粉",
         f"- 電視與新聞採訪：{'、'.join(media_names)}",
         f"- 報章雜誌報導：{'、'.join(press_names)}" if press_names else "",
         "", "## 饅頭（每包 5 顆，每顆約 150g，冷凍配送）"]
    for p in breads + [p for p in products if p["id"] in ("lotus", "mini")]:
        L.append(f"- {p['name']}（{price_line(p)}）：{product_text(p)}")
        d = p.get("detail") or {}
        if d.get("ingredients"):
            L.append(f"  - 成分：{d['ingredients']}")
    L += ["", "## 零食"]
    for p in snacks:
        L.append(f"- {p['name']}（{price_line(p)}）：{p.get('desc', '')}")
    L += ["", "## 運費與取貨",
          f"- 冷凍宅配：運費 ${fill['home_fee']}，滿 ${fill['home_free']} 免運；貨到付款另加 ${fill['home_cod']}",
          f"- 全家店到店（好賣＋）：運費 ${fill['hmp_fee']}，滿 ${fill['hmp_free']} 免運",
          f"- 7-11 店到店（賣貨便）：運費 ${fill['myship_fee']}，滿 ${fill['myship_free']} 免運",
          f"- 常溫零食單獨寄超商：運費 ${money(ship['ambient']['fee'])}，滿 ${money(ship['ambient']['free'])} 免運",
          "- 門市自取：免運費，無最低消費",
          "", "## 常見問題"]
    for x in faq:
        L += [f"### {x['q']}", x["a"], ""]
    L += [f"關鍵字：{'、'.join(KEYWORDS)}", ""]
    with open(os.path.join(ROOT, "llms.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))

    # ── sitemap.xml ──
    urls = [(SITE, "1.0"), (SITE + "faq", "0.6"), (SITE + "media", "0.5")]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"  <url><loc>{u}</loc><lastmod>{today}</lastmod><priority>{pr}</priority></url>" for u, pr in urls]
    sm += ["</urlset>", ""]
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(sm))


if __name__ == "__main__":
    main()
