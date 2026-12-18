"""从当前 ER 图的实体及属性生成两种表汇总。预览文件写入 docs/.local/。"""
import ast
import os
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


DOCS = Path(__file__).resolve().parent
OUT = DOCS / ".local"
NAME = "外卖系统-表汇总"


def er_definitions():
    # build_er.py 在导入时会初始化画布。这里只读取它的两份数据，避免重绘原图。
    code = ast.parse((DOCS / "build_er.py").read_text(encoding="utf-8"))
    data = {}
    for node in code.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            key = node.targets[0].id
            if key in ("entities", "attr"):
                data[key] = ast.literal_eval(node.value)
    return data["entities"], data["attr"]


ENTITIES, ATTR = er_definitions()
TABLES = {i: ENTITIES[i][0] for i in ATTR}
PK = {i: ENTITIES[i][2] for i in ATTR}
TARGET = {key: i for i, key in PK.items()}
TARGET.update({"起点位置码": 20, "入站路段码": 24, "基准配送码": 21,
               "候选订单码": 8, "原方案码": 22, "试算方案码": 22})

# 将图里合写的多项属性逐行列出。快照内容来自需求文档的“金额与历史”。
EXPAND = {
    "经纬度": "经度、纬度",
    "取送快照": ("门店名称快照、门店电话快照、取餐地址快照、取餐经度快照、取餐纬度快照、"
                 "收货人快照、收货电话快照、收货地址快照、送达经度快照、送达纬度快照"),
    "减免额或折扣率": "减免额、折扣率",
    "到店、取餐、送达、结束时间": "到店时间、取餐时间、送达时间、结束时间",
    "站点经纬度": "站点经度、站点纬度",
    "预计到达及离开时间": "预计到达时间、预计离开时间",
    "起终点经纬度": "起点经度、起点纬度、终点经度、终点纬度",
    "推送、过期及响应时间": "推送时间、过期时间、响应时间",
}

# 总览页以“一行代表什么”区分名称相近的表。
PURPOSE = {
    1: "一名顾客的跨平台身份",
    2: "一名顾客在一个平台上的账户和余额",
    3: "一个外卖平台的名称与启用状态",
    4: "一家入驻门店的营业和配送条件",
    5: "一家门店的一个菜单分类",
    6: "一道菜的定价、库存与销售状态",
    7: "一个账户保存的一处收货地址",
    8: "顾客向一家门店提交的一笔订单",
    9: "订单中一道菜的数量与下单单价",
    10: "订单创建或状态改变的一次记录",
    11: "顾客对一笔已完成订单的评价",
    12: "一次支付尝试及其结果",
    13: "针对一笔成功支付的退款申请",
    14: "一次账户余额变动及变动后的余额",
    15: "一种优惠券的适用范围和抵扣规则",
    16: "一个账户实际领取的一张券",
    17: "一张券在一笔订单中的占用和抵扣",
    18: "一次异常告警或临期提醒及其处理结果",
    19: "一名骑手在一个平台的接单信息",
    20: "一名骑手在某一时刻上报的位置",
    21: "一名骑手承接一笔订单的配送记录",
    22: "以骑手某次定位为起点的一份路线方案",
    23: "路线中按顺序安排的一次取餐或送达",
    24: "地图服务给出的一段单向行程估算",
    25: "向已有配送任务的骑手推荐另一单的记录",
}

NOTES = {
    1: "同一顾客可在多个平台分别开通账户。",
    2: "余额、收货地址和领券记录按平台分开。",
    3: "商户和骑手各自归属一个平台。",
    4: "门店评分取评价均值，销量按已完成订单数统计。",
    5: "不同门店可以使用相同的分类名。",
    6: "通过分类确定门店。销量按已完成订单的份数统计。",
    7: "地址停用或修改后，旧订单仍保留下单时的地址。",
    8: "同一账户重复提交相同请求时，返回已有订单。",
    9: "每单至少一条明细，所有菜品必须来自同一家店。",
    10: "创建订单时写首条日志，此后每次变更追加一条。",
    11: "订单完成后才能评价，每单最多一条。",
    12: "允许失败后重试，每单最多支付成功一次。",
    13: "成功和处理中的退款合计不能超过原实付金额。",
    14: "扣款只填支付码，退款只填退款码，充值两者都不填。",
    15: "商户码和菜品码二选一，平台券两项都留空。",
    16: "一张券同时只能被一笔订单占用或核销。",
    17: "一单可用多张券。释放后仍保留本次记录。",
    18: "三个外键必须且只能填写一个，指明告警对象。",
    19: "同一骑手可以同时承接多笔配送任务。",
    20: "规划路线时选用足够新的位置记录作为起点。",
    21: "改派保留旧记录，同一订单同时最多一条有效配送单。",
    22: "同一骑手在同一时刻最多有一份生效方案。",
    23: "已取餐的订单只需安排送达站。",
    24: "去程和回程分别查询，过期后重新测算。",
    25: "骑手接受并通过复核后，才为候选订单创建配送单。",
}

# 只为有歧义或与计算有关的字段加注释。
HINTS = {
    1: {"电话": "顾客本人的联系方式", "顾客状态": "跨平台的身份状态"},
    2: {"可用余额": "限本平台使用", "账户状态": "仅影响当前平台账户"},
    3: {"启用状态": "平台是否开放"},
    4: {"门店地址": "取餐地点", "起送价": "按优惠前的商品额判断",
        "配送费": "下单时复制到订单", "配送范围": "用于判断地址能否送达"},
    5: {"排序号": "菜单中的展示顺序"},
    6: {"分量": "例如大份、小份", "现价": "下单时写入订单明细",
        "单份打包费": "按购买份数计费", "可售库存": "售罄时禁止继续下单"},
    7: {"称谓": "收货人的称呼", "电话": "收货人的联系方式",
        "详细地址": "含楼栋、门牌等信息", "停用标记": "保留历史引用"},
    8: {"状态": "订单当前所处阶段", "承诺送达时间": "配送时限", "预计出餐时间": "用于估算到店等餐时间",
        "商品额": "各明细商品小计之和", "配送费": "下单时确定", "打包费": "按明细份数汇总",
        "优惠额": "各张券实际抵扣的合计", "应付额": "本单应支付的金额",
        "下单请求号": "防止重复提交"},
    9: {"下单单价": "后续调价不影响这笔订单", "数量": "正整数",
        "商品小计": "下单单价 × 数量", "单份打包费快照": "下单时每份的打包费"},
    10: {"变更前状态": "创建订单时为空", "操作方": "顾客、商户、骑手或系统"},
    11: {"评分": "1 至 5 分"},
    12: {"渠道": "如账户余额", "金额": "本次尝试支付的金额", "状态": "据此判断是否支付成功"},
    13: {"退款金额": "可全额或部分退款", "状态": "独立于订单状态"},
    14: {"业务类型": "充值、扣款或退款", "变动额": "入账为正，扣款为负", "时间": "余额变动时间"},
    15: {"范围": "平台、店铺或单品", "类型": "满减或折扣", "门槛": "适用商品的优惠前金额",
         "减免额": "满减券填写", "折扣率": "折扣券填写，如八折为 0.8", "抵扣上限": "本券最多可减的金额",
         "互斥组": "同组最多选一张", "失效时间": "到达此时即不可用"},
    16: {"状态": "区分可用、占用、已核销等", "核销时间": "成功付款后记录"},
    17: {"抵扣顺序": "先单品、再店铺、后平台", "抵扣金额": "本次实际减免的金额"},
    18: {"类型": "订单超时、菜品售罄或券临期", "去重键": "避免同一问题反复通知"},
    19: {"同时接单上限": "控制在途订单数", "任务版本号": "任务变化后更新"},
    20: {"坐标系": "用于同地图坐标对齐"},
    21: {"配送状态": "本次派送的进度", "送达时间": "实际送达时记录",
         "预计送达时间": "与订单承诺时间分别保存", "结束原因": "如送达或改派"},
    22: {"任务版本号": "规划时的骑手任务版本", "方案状态": "区分试算、生效、失效",
         "总用时": "包括等餐和交接时间"},
    23: {"站序": "骑手访问该站的顺序", "取送类型": "取餐或送达"},
    24: {"出行方式": "例如骑行", "失效时间": "判断能否复用查询结果",
         "道路距离": "沿实际道路计算", "预计用时": "从起点到终点的行程时间"},
    25: {"增量里程": "试算里程减原里程", "增量用时": "试算用时减原用时",
         "推荐状态": "如待响应、已接受、已失效", "响应时间": "骑手接受或拒绝的时间"},
}

LAYOUT = [
    ("平台、门店与顾客", [1, 2, 3, 7], [4, 5, 6]),
    ("订单、明细与评价", [8], [9, 10, 11]),
    ("资金、优惠券与告警", [12, 13, 14, 18], [15, 16, 17]),
    ("骑手、配送与路线", [19, 20, 21, 22], [23, 24, 25]),
]
PAGE = {i: p for p, (_, left, right) in enumerate(LAYOUT, 2) for i in left + right}
GROUPS = {8: {"门店名称快照": "取餐信息快照", "收货人快照": "送达信息快照",
              "预计出餐时间": "出餐与结算"}}
EXAMPLE = ["应付额 = 商品额 + 配送费 + 打包费 − 优惠额",
           "例如，商品 60 元，配送费 4 元，打包费 2 元，",
           "用券减 16 元，顾客应付 50 元。"]
CAPTIONS = {
    1: "编号与 ER 图一致。经纬度、取送快照等合写属性已展开。字段类型与默认值见数据字典。",
    2: "顾客可以跨平台使用同一身份。地址和余额归平台账户，菜品通过分类归属门店。",
    3: "下单时保存菜品和取送信息。之后修改菜单或地址簿，已提交的订单仍显示原值。",
    4: "实付取成功支付金额，净收再减成功退款。券模板规定规则，用户券和订单用券分别记录领取与使用。",
    5: "地图服务提供道路距离和用时，后端决定先去哪一站，数据库保存路线和顺路推荐结果。",
}


def fields(i):
    # “订单码”等既可能是外键又是唯一键，同一字段只列一次。
    unique = {name for kind, name in ATTR[i] if kind == "UQ"}
    result = {PK[i]: "PK"}
    for kind, names in ATTR[i]:
        if kind == "UQ":
            # 路线站点的站序、取送类型仅出现在图中的联合唯一约束里。
            for name in names.split(" + "):
                result.setdefault(name, "UQ" if " + " not in names else "")
            continue
        for short in sorted(EXPAND, key=len, reverse=True):
            names = names.replace(short, EXPAND[short])
        for field in names.split("、"):
            if field in result:
                raise ValueError(f"{TABLES[i]} 字段重复：{field}")
            result[field] = (kind + (" UQ" if field in unique else "")).strip()
    return result


FIELDS = {i: fields(i) for i in TABLES}
UNIQUE = {i: [s for kind, s in ATTR[i] if kind == "UQ" and " + " in s] for i in TABLES}
# 需求文档规定同一账户下的下单请求号唯一。资金图中每笔支付或退款至多对应一条流水。
UNIQUE[8].append("账户码 + 下单请求号")
for voucher in ("支付码", "退款码"):
    FIELDS[14][voucher] = "FK? UQ"
FOREIGN = {(i, field): TARGET[field] for i, rows in FIELDS.items()
           for field, kind in rows.items() if kind.startswith("FK")}


def verify():
    """逐项比较三张详细 ER 图的有向连线，同一对表的不同外键分别计数。"""
    if not (TABLES.keys() == PURPOSE.keys() == PAGE.keys() == NOTES.keys()):
        raise ValueError("总览和分栏缺表，请核对 ER 实体编号")
    for i, rows in FIELDS.items():
        for group in UNIQUE[i]:
            if not set(group.split(" + ")).issubset(rows):
                raise ValueError(f"{TABLES[i]} 的联合唯一键缺少字段")
        if not HINTS.get(i, {}).keys() <= rows.keys():
            raise ValueError(f"{TABLES[i]} 的说明中存在未知字段")
    expected = Counter()
    root = ElementTree.parse(DOCS / "外卖系统-ER图.drawio").getroot()
    for sheet in root.findall("diagram")[1:]:
        expected |= Counter((int(c.get("source")[3:]), int(c.get("target")[3:]))
                            for c in sheet.findall(".//mxCell[@edge='1']"))
    actual = Counter((target, source) for (source, _), target in FOREIGN.items())
    if expected != actual:
        raise ValueError(f"外键与图不符，缺少 {expected - actual}，多出 {actual - expected}")


def ref(i):
    return f"{i:02} {TABLES[i]}.{PK[i]}"


def markdown():
    lines = [
        "# 多平台外卖系统 · 数据表汇总", "",
        "[数据字典](外卖系统-数据字典.md) · [ER 总图](外卖系统-ER总图.png) · [四页源图](外卖系统-ER图.drawio) · [需求与业务规则](外卖系统-需求与逻辑.md)", "",
        f"共 **{len(TABLES)} 张表，{len(FOREIGN)} 个外键**。{CAPTIONS[1]}", "",
        "**PK** 表示主键，**FK** 表示外键，**FK?** 表示可空外键，**UQ** 表示唯一约束。"
        "可空外键同时标注 UQ 时，仅已填写的值不能重复。组合唯一约束写在对应表的字段清单下方。", "",
        "## 表名索引", "",
        "| 编号 | 表名 | 主键 | 每行记录的内容 | 数据字典 |", "| --- | --- | --- | --- | --- |",
    ]
    for i, name in TABLES.items():
        lines.append(f"| {i:02} | [{name}](#{i:02}-{name}) | {PK[i]} | {PURPOSE[i]} | [查字段](外卖系统-数据字典.md#{i:02}-{name}) |")
    for i, name in TABLES.items():
        if PAGE.get(i-1) != PAGE[i]:
            lines.extend(["", f"## {LAYOUT[PAGE[i] - 2][0]}", "", CAPTIONS[PAGE[i]]])
        lines.extend(["", f"### {i:02} {name}", "", f"{PURPOSE[i]}。{NOTES[i]}", "",
                      "| 字段 | 键 | 引用或说明 |", "| --- | --- | --- |"])
        for field, kind in FIELDS[i].items():
            note = HINTS.get(i, {}).get(field, "")
            if (i, field) in FOREIGN:
                target = FOREIGN[i, field]
                note = f"→ [{ref(target)}](#{target:02}-{TABLES[target]})"
            lines.append(f"| {field} | {kind} | {note} |")
        if UNIQUE[i]:
            lines.extend(["", *[f"- **UQ**　{x}" for x in UNIQUE[i]]])
        if i == 8:
            lines.extend(["", f"**订单计价**　{EXAMPLE[0]}。{''.join(EXAMPLE[1:])}"])
        lines.extend(["", "[返回表名索引](#表名索引)"])
    (OUT / f"{NAME}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# A4 纵向双栏。坐标以页面左上角为原点，y 表示文字基线。
W, H = A4
MARGIN = 34
COL = (W - 2 * MARGIN - 32) / 2
PAPER, INK, TEXT, MUTED = "#FFFDF6", "#192828", "#253535", "#526462"
TEAL, RUST, RULE = "#09665D", "#93451E", "#C7D3CB"


def text(c, x, y, string, size=10.5, font="Regular", color=TEXT, right=False, limit=None):
    width = pdfmetrics.stringWidth(string, font, size)
    if right:
        x -= width
    if x + width > W - MARGIN + .1 or (limit and width > limit + .1):
        raise ValueError(f"第 {c.getPageNumber()} 页文字超宽：{string} ({width:.1f})")
    c.setFillColor(HexColor(color))
    c.setFont(font, size)
    c.drawString(x, H - y, string)
    return width


def line(c, x, y, end, color=RULE, thickness=.55):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(thickness)
    c.line(x, H - y, end, H - y)


def link(c, dest, x, y, length, height=16):
    c.linkRect("", dest, (x, H - y - height, x + length, H - y), thickness=0)


def page_head(c, p, title):
    c.setFillColor(HexColor(PAPER))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    c.bookmarkPage(f"p{p}")
    c.addOutlineEntry(title, f"p{p}")
    text(c, MARGIN, 29, "多平台外卖系统", 10.5, "Bold", TEAL)
    text(c, MARGIN + 84, 29, "/   数据库设计", 9.5, color=MUTED)
    text(c, W - MARGIN, 29, f"{p:02}   /   {len(LAYOUT) + 1:02}", 10.5, "Latin", INK, True)
    if p > 1:
        text(c, W - MARGIN - 69, 29, "返回总览", 9.7, "Bold", TEAL, True)
        link(c, "p1", W - MARGIN - 120, 16, 54, 19)
    text(c, MARGIN - 1, 65, title, 23.5 if p == 1 else 20.5, "Bold", INK)
    if p == 1:
        summary = f"{len(TABLES)} 张表   /   {len(FOREIGN)} 个外键"
        text(c, W - MARGIN, 64, summary, 12, "Bold", TEAL, True)
        text(c, MARGIN, 90, "点击表名查看字段清单，点击外键右侧的表名可跳到对应表。", 10.3, color=MUTED)
    else:
        x = W - MARGIN
        for k, desc, co in [("UQ", "唯一", RUST), ("FK?", "可空外键", TEAL),
                            ("FK", "外键", TEAL), ("PK", "主键", RUST)]:
            x -= text(c, x, 64, desc, 9.2, "Regular", MUTED, True) + 4
            x -= text(c, x, 64, k, 9.6, "Latin", co, True) + 13
        line(c, MARGIN, 78, W - MARGIN, TEAL, 1.1)
    line(c, MARGIN, 801, W - MARGIN)
    text(c, MARGIN, 820, CAPTIONS[p], 9.2, color=MUTED, limit=W - 2 * MARGIN)


def overview(c):
    page_head(c, 1, "数据表汇总")
    xs = [MARGIN + 6, 84, 183, 278, W - MARGIN - 6]
    c.setFillColor(HexColor("#E4EEE6"))
    c.rect(MARGIN, H - 129, W - 2 * MARGIN, 24, fill=1, stroke=0)
    for j, label in enumerate(["编号", "表名", "主键", "每行记录的内容", "页码"]):
        text(c, xs[j], 121, label, 10, "Bold", TEAL, right=j == 4)
    for i, name in TABLES.items():
        y = 146 + (i - 1) * 26.1
        text(c, xs[0], y, f"{i:02}", 10.8, "Latin", MUTED)
        text(c, xs[1], y, name, 11.2, "Bold", TEAL)
        text(c, xs[2], y, PK[i], 10.5, color=INK)
        text(c, xs[3], y, PURPOSE[i], 10.3, limit=245)
        text(c, xs[4], y, f"{PAGE[i]:02}", 10, "Latin", MUTED, True)
        last = PAGE.get(i+1) != PAGE[i]
        line(c, MARGIN, y + 9, W - MARGIN, TEAL if last else RULE, .85 if last else .4)
        link(c, f"t{i}", MARGIN, y-16, W - 2 * MARGIN, 25.5)
    c.showPage()


def table(c, i, x, y, step):
    c.bookmarkPage(f"t{i}", fit="XYZ", left=0, top=H - y + 25, zoom=0)
    c.addOutlineEntry(f"{i:02}  {TABLES[i]}", f"t{i}", level=1)
    text(c, x, y, f"{i:02}", 12.5, "Latin", TEAL)
    text(c, x + 23, y, TABLES[i], 14.5, "Bold", INK)
    line(c, x, y+6, x+COL)
    y += 22
    for field, kind in FIELDS[i].items():
        if field in GROUPS.get(i, {}):
            text(c, x, y+4, GROUPS[i][field], 10, "Bold", TEAL)
            y += step + 5
        primary = kind == "PK"
        text(c, x, y, field, 10.6, "Bold" if primary else "Regular", INK, limit=82)
        if kind:
            pos = x + 87
            for tag in kind.split():
                color = TEAL if tag.startswith("FK") else RUST
                pos += text(c, pos, y, tag, 9.5, "Latin", color) + 4
            if (i, field) in FOREIGN:
                target = FOREIGN[i, field]
                dest = f"→ {ref(target)}"
                w = text(c, pos, y, dest, 9.35, color=TEAL, limit=x+COL-pos)
                link(c, f"t{target}", pos, y-10, w, 13)
        elif field in HINTS.get(i, {}):
            text(c, x + 87, y, HINTS[i][field], 9.2, color=MUTED, limit=COL-87)
        y += step
    for keys in UNIQUE[i]:
        text(c, x, y, "UQ", 9.5, "Latin", RUST)
        text(c, x+22, y, keys, 9.5, color=RUST)
        y += step
    text(c, x, y+2, NOTES[i], 9.2, color=TEAL, limit=COL)
    return y + 2


def column(c, x, ids, step, bottom):
    top = 103
    height = sum(24 + step * (len(FIELDS[i]) + len(UNIQUE[i]))
                 + (step + 5) * len(GROUPS.get(i, {})) for i in ids)
    gap = (bottom - top - height) / (len(ids) - 1) if len(ids) > 1 else 0
    if len(ids) > 1 and gap < 26:
        raise ValueError(f"表间距不足：{ids}，{gap:.1f}")
    y = top
    for i in ids:
        y = table(c, i, x, y, step) + gap
    if y - gap > bottom + .1:
        raise ValueError(f"内容超出页底：{ids}")


def pdf():
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name, file in [("Regular", "msyh.ttc"), ("Bold", "msyhbd.ttc"), ("Latin", "arialbd.ttf")]:
        pdfmetrics.registerFont(TTFont(name, str(fonts / file)))
    c = canvas.Canvas(str(OUT / f"{NAME}.pdf"), pagesize=A4, invariant=1)
    c.setTitle("多平台外卖系统 | 数据表汇总")
    c.setAuthor("多平台外卖系统数据库设计")
    c.setSubject("字段、主键、外键和唯一约束")
    overview(c)
    # 各页按总行数分配行距，保持同一张表的字段与约束在同一栏。
    spacing = {2: (17.0, 17.7), 3: (18.7, 19.3), 4: (13.8, 16.4), 5: (13.8, 14.3)}
    for p, (title, left, right) in enumerate(LAYOUT, 2):
        page_head(c, p, title)
        column(c, MARGIN, left, spacing[p][0], 696 if p == 3 else 782)
        column(c, W - MARGIN - COL, right, spacing[p][1], 782)
        if p == 3:
            line(c, MARGIN, 711, MARGIN + COL)
            text(c, MARGIN, 729, "订单计价", 11, "Bold", TEAL)
            for j, row in enumerate(EXAMPLE):
                text(c, MARGIN, 748 + j * 16, row, 9.8, limit=COL)
        line_x = W / 2
        c.setStrokeColor(HexColor(RULE))
        c.setLineWidth(.5)
        c.line(line_x, H-94, line_x, H-786)
        c.showPage()
    c.save()


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    verify()
    markdown()
    pdf()
    print(f"校验完成：{len(TABLES)} 张表，{len(FOREIGN)} 个外键。预览目录为 {OUT}")
