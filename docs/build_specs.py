"""核对两份 Markdown 与 ER 模型，生成查阅用 PDF 和电子表格的中间数据。"""
import json
from pathlib import Path
import re

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

import build_table_summary as er


DOCS = Path(__file__).resolve().parent
OUT = DOCS / ".local"
REQ, DICT = "外卖系统-需求与逻辑", "外卖系统-数据字典"
GROUPS = [(1, 2, 3), (4, 5), (6, 7), (8,), (9, 10), (11, 12), (13, 14),
          (15, 16), (17, 18), (19, 20), (21, 22), (23, 24), (25,)]
INK, TEAL, SAGE, COPPER = "#172F34", "#086B62", "#E2F1EC", "#965329"
MUTED, RULE, PALE = "#476069", "#BBD0CA", "#F3F7F6"
MONO = "Consolas"


def literal(value):
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value).replace("**", "").replace(chr(96), "")


def sections(name):
    pages = re.split("(?m)^## ", (DOCS / (name + ".md")).read_text(encoding="utf8"))
    return [s.strip().splitlines() for s in pages[1:]]


def table_rows(lines):
    return [[literal(s.strip()) for s in line.strip("|").split("|")]
            for line in lines if line.startswith("|") and not re.match(r"\|\s*:?-+", line)]


def check(condition, error):
    if not condition:
        raise ValueError(error)


def parse(dct, req):
    """每个表或字段只在 Markdown 里编辑。校验它与汇总、外键、编号的一致性。"""
    er.verify()
    ids = set(er.TABLES)
    check(sorted(i for group in GROUPS for i in group) == sorted(ids), "排版分组与表不一致")
    summary = table_rows(dct[0])[1:]
    names = {int(row[0]): row[2] for row in summary}
    check(len(summary) == len(names) == len(set(names.values())) == len(ids), "索引中有缺项或重名")
    tables = {}
    for lines, index in zip(dct[2:], summary, strict=True):
        no, name, sql, count, pk, reqs = index
        i = int(no)
        check(lines[0] == f"{no} {er.TABLES[i]}" and name == er.TABLES[i], f"表名不同 {no}")
        check(literal(lines[2]).startswith(sql + "　") and reqs in lines[2], f"{name} 的索引和标题不一致")
        rows = table_rows(lines)
        header, fields = rows[0], rows[1:]
        check([r[0] for r in fields] == list(er.FIELDS[i]), f"{name} 字段不匹配")
        check(len(fields) == int(count) == len(set(r[1] for r in fields)), f"{name} 重名或缺少字段")
        check(pk == fields[0][1], f"{name} 主键不符")
        rules = [literal(v[2:]).split("　", 1) for v in lines if v.startswith("- ")]
        mapping = {r[0]: r[1] for r in fields}
        uq = ["(" + ", ".join(mapping[a] for a in group.split(" + ")) + ")" for group in er.UNIQUE[i]]
        check(uq == [rule for key, rule in rules if key == "联合唯一"], f"{name} 联合键不符")
        for key, rule in rules:
            if key in ("生成列", "查询建议"):
                used = set(re.findall(r"[a-z][a-z0-9_]*", rule))
                check(used <= set(mapping.values()), f"{name} {key} 引用了未知列 {used-set(mapping.values())}")
        check(all(key in dict(rules) for key in ("业务校验", "行内约束", "查询建议")), f"{name} 缺少约束或索引说明")
        tables[i] = dict(no=no, name=name, sql=sql, pk=pk, purpose=er.PURPOSE[i],
                         req=reqs, header=header, fields=fields, rules=rules)
    check(set(tables) == ids, "必须包含所有表")
    for i, t in tables.items():
        for cn, en, typ, nullable, default, key, note in t["fields"]:
            tag = er.FIELDS[i][cn]
            label = f"{t['name']}.{cn}"
            check(key == (tag.replace("?", "") or "-") and note, f"键或说明错误 {label}")
            check(re.fullmatch("[a-z][a-z0-9_]{0,63}", en), f"列名非法 {label}")
            check(nullable in ("是", "否") and (default == "NULL") == (nullable == "是"), f"默认值错误 {label}")
            if "FK" in tag:
                target = tables[er.FOREIGN[i, cn]]
                check(note.startswith(target["sql"] + "." + target["pk"] + "。"), f"外键目标不匹配 {label}")
                check(typ == target["fields"][0][2] and ("?" in tag) == (nullable == "是"), f"外键类型错误 {label}")
            if tag == "PK":
                check(nullable == "否" and default == "AUTO_INCREMENT", f"主键错误 {label}")
            if default.startswith("'"):
                check(default.strip("'") in note, f"默认状态不在值域 {label}")
    cases = table_rows(next(part for part in req if part[0].endswith(" 验收用例")))[1:]
    numbers = re.findall(r"(?m)^### (R\d+) ", "\n".join(line for page in req for line in page))
    specs = set(numbers)
    check(len(numbers) == len(specs), "需求编号重复")
    linked = {rid for table in tables.values() for rid in table["req"].split("、")}
    tested = {rid for row in cases for rid in row[1].split("、")}
    check(specs == linked == tested, f"需求、字典、验收场景未对齐 {specs ^ linked} {specs ^ tested}")
    check([row[0] for row in cases] == [f"T{i+1:02}" for i in range(len(cases))], "测试编号重复或不连续")
    rules = [literal(v[2:]).split("　", 1) for v in dct[1] if v.startswith("- ")]
    data = dict(tables=list(tables.values()), glossary=table_rows(dct[1])[1:] + rules, cases=cases)
    (OUT / "specs.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    print(f"{len(tables)} tables, {sum(len(t['fields']) for t in tables.values())} fields, "
          f"{len(er.FOREIGN)} FKs, {len(specs)} requirements, {len(cases)} cases")
    return tables


def width(value, size, font="Regular"):
    return pdfmetrics.stringWidth(value, font, size)


def wrap(s, limit, size, font="Regular"):
    # 保留请求号、列名和时间等整词，避免中文标点落在行首。
    words = re.findall(r"[a-zA-Z0-9_]+(?:[.:/][a-zA-Z0-9_]+)*|.", s)
    rows = []
    current = ""
    for word in words:
        if width(current + word, size, font) > limit and current:
            last = ""
            if word in "。，、）”》！？" and current[-1].isdigit():
                token=re.search(r"[0-9:]+$", current)[0]
                current, last=current[:-len(token)], token
            elif current[-1] in "（“《" or word in "。，、）”》！？":
                current, last = current[:-1], current[-1]
            rows.append(current.strip())
            current = last
        current += word
    if current.strip():
        rows.append(current.strip())
    return rows


class Paper:
    def __init__(self, name, title, size, total, margin):
        self.w, self.h = size
        self.l = margin
        self.r = self.w - margin
        self.span = self.r - self.l
        self.title, self.total = title, total
        self.c = canvas.Canvas(str(OUT / f"{name}.pdf"), pagesize=size, invariant=1)
        self.c.setTitle(f"多平台外卖系统 | {title}")
        self.c.setAuthor("多平台外卖系统数据库设计")
        self.dry = False

    def text(self, x, y, s, sz=10, font="Regular", color=INK, end=False, limit=None):
        if self.dry:
            return
        w = width(s, sz, font)
        if end:
            x -= w
        if x+w > self.r+.4 or (limit and w > limit+.4) or y >= self.h-5:
            raise ValueError(f"p{self.c.getPageNumber()} 文字越界 {s} ({w:.1f} > {limit})")
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, sz)
        self.c.drawString(x, self.h-y, s)

    def rect(self, x, y, w, h, color=RULE):
        if not self.dry:
            self.c.setFillColor(HexColor(color))
            self.c.rect(x, self.h-y-h, w, h, stroke=0, fill=1)

    def link(self, dest, x, y, w, h):
        if not self.dry:
            self.c.linkRect("", dest, (x, self.h-y-h, x+w, self.h-y), thickness=0)

    def start(self, pg, section):
        self.c.bookmarkPage(f"p{pg}")
        self.c.addOutlineEntry(section, f"p{pg}")
        self.text(self.l, 26, "多平台外卖系统", 10, "Bold", TEAL)
        self.text(self.l+81, 26, "/   "+self.title, 9.8, color=MUTED)
        self.text(self.r, 26, f"{pg:02}   /   {self.total:02}", 10.4, "Latin", INK, True)
        self.rect(self.l, 36, self.span, .9, TEAL)

    def end(self, note):
        self.rect(self.l, self.h-31, self.span, .55)
        self.text(self.l, self.h-14, note, 8.55, color=MUTED)
        self.c.showPage()

    def grid(self, y, rows, cols, size, pad, styles=None, targets=None):
        bottom = y
        check(abs(sum(cols)-self.span) < .5, "列宽错误")
        for j,row in enumerate(rows):
            check(len(row)==len(cols), str(row))
            items = []
            x = self.l
            for k,(col,s) in enumerate(zip(cols,row)):
                font, color, sz = ("Regular", INK, size)
                if not j:
                    font, color, sz = ("Bold", TEAL, min(size,10.1))
                elif styles:
                    font, color, sz = styles(k,s,size)
                items.append((x, col, wrap(s, col-12, sz, font), font, color, sz))
                x += col
            count = max(len(item[2]) for item in items)
            step = size*1.34
            h = count*step + pad
            self.rect(self.l, bottom, self.span, h, SAGE if j==0 else PALE if j%2==0 else "#FFFFFF")
            for x,col,lines,font,color,sz in items:
                base = bottom + (h - (len(lines)-1)*step)/2 + sz*.33
                for l,content in enumerate(lines):
                    self.text(x+6, base + step*l, content, sz, font, color, limit=col-11)
            if targets and j:
                targets(j,row,bottom,h)
            bottom+=h
        self.rect(self.l, bottom, self.span, .5)
        return bottom


def style(k,s,sz):
    return ("Bold",TEAL,sz) if k==0 else ("Regular",INK,sz)


def context_diagram(c, lines, top):
    """从需求文档的 Mermaid 图读取参与方名称和双向数据流。"""
    source = "\n".join(lines)
    names = dict(re.findall(r"(\w+)\(?\[([^\]]+)\]", source))
    edges = {}
    for line in lines[1:]:
        plain = re.sub(r"\(?\[[^\]]+\]\)?", "", line.strip())
        origin, label, dest = re.fullmatch(r"(\w+) -->\|([^|]+)\| (\w+)", plain).groups()
        edges[origin, dest] = label
    positions = {"customer": 39, "shop": 114, "rider": 189, "ops": 72, "map": 156}
    check(len(edges) == 10 and set(names) == set(positions) | {"app"}, "请调整数据流图中的参与方")
    height = 228
    if c.dry:
        return top + height

    def centered(x, y, text, size, font="Regular", color=INK, limit=None):
        c.text(x-width(text, size, font)/2, y, text, size, font, color, limit=limit)

    def arrow(x1, x2, y, caption):
        color = TEAL if x1 < x2 else MUTED
        direction = 1 if x1 < x2 else -1
        tip = x2 - direction*5
        c.rect(min(x1,tip), y, abs(tip-x1), .8, color)
        path = c.c.beginPath()
        path.moveTo(x2, c.h-y-.4)
        path.lineTo(tip, c.h-y+2.3)
        path.lineTo(tip, c.h-y-3.1)
        path.close()
        c.c.drawPath(path, stroke=0, fill=1)
        centered((x1+x2)/2, y-5, caption, 9.5, color=color, limit=abs(x1-x2)-5)

    center = c.w/2
    c.c.setFillColor(HexColor(TEAL))
    c.c.roundRect(center-51, c.h-top-height+10, 102, height-20, 22, stroke=0, fill=1)
    centered(center, top+118, names["app"], 12, "Bold", "#FFFFFF", 97)
    for key, offset in positions.items():
        y = top + offset
        left = key in ("customer", "shop", "rider")
        x = c.l if left else c.r-66
        c.rect(x, y-28, 66, 56, SAGE)
        centered(x+33, y+4, names[key], 11.4, "Bold", TEAL, 63)
        a, b = (key,"app") if left else ("app",key)
        x1, x2 = (x+66,center-51) if left else (center+51,x)
        arrow(x1,x2,y-9,edges[a,b])
        arrow(x2,x1,y+16,edges[b,a])
    return top + height


def requirement_body(c, number, lines, f):
    cols = {
        1:[[13,45,42],[26,30,28,16]], 2:[[19,26,55]], 3:[[19,81],[24,13,12,12,12,13,14]],
        4:[[21,79],[26,33,41]], 5:[[20,34,46]], 6:[[35,11,13,13,28]],
        7:[[19,39,42],[24,37,39]], 8:[[9,15,36,40]], 9:[[23,55,22]],
    }
    h = 88
    idx = 0
    numtable = 0
    while idx<len(lines):
        s = lines[idx]
        if s == chr(96)*3+"mermaid":
            stop=lines.index(chr(96)*3, idx+1)
            h=context_diagram(c,lines[idx+1:stop],h+3)+8
            idx=stop
        elif s.startswith("### "):
            h += 16*f
            title = s[4:]
            c.text(c.l,h,title,13*f,"Bold",TEAL)
            h += 9*f
        elif s.startswith("|"):
            begin=idx
            while idx+1<len(lines) and lines[idx+1].startswith("|"):
                idx+=1
            data = table_rows(lines[begin:idx+1])
            ratios=cols[number][numtable]
            numtable+=1
            def jump(j,row,y,height):
                if number==1 and numtable==2:
                    dest=[2,3,4,5,6,7][j-1]
                    split=c.r-c.span*ratios[-1]/100
                    c.link(f"p{dest}",c.l,y,split-c.l,height)
                    c.link("p8",split,y,c.r-split,height)
                if number==8:
                    page=c.requirement_pages[row[1].split("、")[0]]
                    c.link(f"p{page}",c.l,y,c.span*.24,height)
            sz=(9.65 if number!=8 else 9.35)*f
            h=c.grid(h+2,data,[n*c.span/100 for n in ratios],sz,6*f,style,jump)+8*f
        else:
            bullet = re.match(r"^(\d+\.|-) ",s)
            off = 18 if bullet else 0
            if bullet:
                c.text(c.l,h+10.1*f,bullet[1] if bullet[1]!="-" else "•",10.4*f,"Bold",TEAL)
                s=s[len(bullet[0]):]
            bold = re.match(r"^\*\*(.*?)\*\*",s)
            prefix = bold[1] if bold else ""
            segments=wrap(literal(s),c.span-off-4,10.55*f)
            for k,part in enumerate(segments):
                h+=10.55*f
                left=c.l+off
                if k==0 and prefix and part.startswith(prefix):
                    c.text(left,h,prefix,10.55*f,"Bold",INK)
                    left+=width(prefix,10.55*f,"Bold")
                    part=part[len(prefix):]
                c.text(left,h,part,10.55*f)
                h+=5.0*f
            h+=4.7*f
        idx+=1
    return h


def requirements_pdf(req):
    c=Paper(REQ, "需求规格说明书", A4, len(req), 35)
    c.requirement_pages = {s.split()[1]: i for i,page in enumerate(req,1)
                           for s in page if s.startswith("### R")}
    for p,lines in enumerate(req,1):
        title=lines[0].split(" ",1)[1]
        c.start(p,lines[0])
        c.text(c.l,68,f"{p:02}",23,"Latin",TEAL)
        c.text(c.l+36,68,title,21,"Bold")
        if p>1:
            c.text(c.r-69,26,"功能索引",9.4,"Bold",TEAL,True)
            c.link("p1",c.r-115,12,50,19)
        if p!=8:
            c.text(c.r-133,26,"验收用例",9.4,"Bold",TEAL,True)
            c.link("p8",c.r-177,12,50,19)
        if p==1:
            c.text(c.r-69,26,"数据流图",9.4,"Bold",TEAL,True)
            c.link("p9",c.r-115,12,50,19)
        body=[line for line in lines[1:] if line.strip()]
        c.dry=True
        for n in range(112,83,-1):
            if requirement_body(c,p,body,n/100)<c.h-37:
                break
        c.dry=False
        bottom=requirement_body(c,p,body,n/100)
        print(f"R p{p} scale={n} bottom={bottom:.1f}")
        check(bottom<c.h-34, f"需求第 {p} 页内容过长")
        note="点击索引中的需求编号可跳到功能说明。" if p==1 else "表号沿用 ER 图和数据字典。"
        c.end(note+"  需求编号以 R 开头，验收用例以 T 开头。")
    c.c.save()


def index_pages(c, dct):
    c.start(1, "表名索引")
    c.text(c.l, 66, "数据字典", 21, "Bold")
    c.text(c.l+108, 65, "25 张表   /   231 个字段   /   40 个外键", 11, "Bold", TEAL)
    c.text(c.r, 64, "字段约定   →   02", 10, "Bold", TEAL, True)
    c.link("p2", c.r-98, 48, 98, 25)
    c.text(c.l, 84, "编号与 ER 图和表汇总一致。英文名称、字段类型、长度和默认值是建表建议，需求编号可在需求规格说明书中查阅。", 9.8, color=MUTED)

    def target(j, row, top, height):
        c.link("t"+str(int(row[0])), c.l, top, c.span, height)

    def index_style(k, s, sz):
        if k in [2, 4]:
            return MONO, INK, sz+.35
        return ("Bold", TEAL, sz) if k < 2 else ("Regular", INK, sz)

    y=c.grid(97, table_rows(dct[0]), [52,112,170,64,162,c.span-560], 9.3, 5.1, index_style, target)
    check(y < c.h-36, "索引超长")
    c.end("点击表名查看字段。每页右上角可以返回索引，字段说明中的外键可跳转到被引用表。")

    c.start(2, "字段约定")
    nav(c,False)
    c.text(c.l, 66, "字段约定", 21, "Bold")
    c.text(c.l, 87, literal(dct[1][2]), 10.05, color=MUTED)
    y=c.grid(102,table_rows(dct[1]),[113,c.span-113],10.4,11,style)
    y+=31
    c.text(c.l,y,"需要联合判断的规则",14,"Bold",TEAL)
    for s in dct[1]:
        if s.startswith("- "):
            label, value = literal(s[2:]).split("　",1)
            y+=26
            c.text(c.l+6,y,label,10.4,"Bold",TEAL)
            for j,line in enumerate(wrap(value,c.span-120,10.4)):
                if j:
                    y+=15
                c.text(c.l+119,y,line,10.4)
    check(y < c.h-39, f"字段约定超长 {y:.1f}")
    c.end("行内约束可利用列类型、非空、唯一键和检查约束实现。业务校验涉及其他记录或状态变化，需配合后端事务。")


def nav(c, glossary=True):
    c.text(c.r-67,26,"表名索引",9.4,"Bold",TEAL,True)
    c.link("p1",c.r-111,12,49,20)
    if glossary:
        c.text(c.r-128,26,"字段约定",9.4,"Bold",TEAL,True)
        c.link("p2",c.r-172,12,49,20)


def field_style(k,s,sz):
    if k in (1,2) or k==4 and s.isascii():
        return MONO, INK if k!=2 else MUTED, min(sz+.1,9.75)
    if k==5 and s!="-":
        return "Bold", COPPER if "PK" in s else TEAL, sz-.4
    if k==6 and re.match(r"[a-z_]+\.[a-z_]+。", s):
        return "Regular", TEAL, sz
    return "Regular", INK, sz


def group_body(c, tables, group, size, pad):
    y=60
    cols=[83,114,102,37,121,49,c.span-506]
    for i in group:
        t=tables[i]
        if not c.dry:
            c.c.bookmarkPage(f"t{i}",fit="XYZ",left=0,top=min(c.h,c.h-y+50),zoom=0)
            c.c.addOutlineEntry(f"{i:02} {t['name']}",f"t{i}",level=1)
        c.text(c.l,y,t["no"],14,"Latin",TEAL)
        c.text(c.l+25,y,t["name"],14,"Bold")
        c.text(c.l+139,y,t["sql"],12.5,MONO,TEAL)
        c.text(c.l+302,y,t["purpose"],10.2,color=MUTED)
        c.text(c.r,y,t["req"],9.9,"Bold",TEAL,True)

        def follow(j,row,top,h):
            if "FK" in row[5]:
                c.link("t"+str(er.FOREIGN[i,row[0]]),c.l+sum(cols[:5]),top,sum(cols[5:]),h)

        y=c.grid(y+8,[t["header"]]+t["fields"],cols,size,pad,field_style,follow)+5
        labels={}
        for key,val in t["rules"]:
            labels.setdefault(key,[]).append(val)
        for label,values in labels.items():
            val="   ".join(values)
            sz=min(size,9.9)
            font=MONO if val.isascii() else "Regular"
            y+=sz*1.32+pad*.28
            c.text(c.l+6,y,label,sz,"Bold",TEAL)
            for j,line in enumerate(wrap(val,c.span-89,sz,font)):
                if j:
                    y+=sz*1.3
                c.text(c.l+89,y,line,sz,font)
        if i!=group[-1]:
            y+=26+pad
    return y


def dictionary_pdf(dct,tables):
    c=Paper(DICT, "数据字典", landscape(A4), len(GROUPS)+2, 29)
    index_pages(c,dct)
    for pg,group in enumerate(GROUPS,3):
        c.start(pg, "、".join(f"{i:02} {tables[i]['name']}" for i in group))
        nav(c)
        c.dry=True
        for n in range(38,-1,-1):
            sz=min(10,8.6+n/12)
            pad=1.2+.28*n
            if group_body(c,tables,group,sz,pad)<c.h-42:
                break
        c.dry=False
        bottom=group_body(c,tables,group,sz,pad)
        print(f"D p{pg} size={sz:.1f} pad={pad:.1f} bottom={bottom:.1f}")
        check(bottom<c.h-38, f"表 {group} 超长")
        c.end("PK   主键      FK   外键      UQ   唯一键       /       “无”表示必须提供值，NULL 表示允许缺省。绿色外键说明可跳转至目标表。")
    c.c.save()


def main():
    OUT.mkdir(exist_ok=True)
    for name,file in [("Regular","msyh.ttc"), ("Bold","msyhbd.ttc"), ("Latin","arialbd.ttf"), (MONO,"consola.ttf")]:
        pdfmetrics.registerFont(TTFont(name, "C:/Windows/Fonts/"+file))
    dct, req = sections(DICT), sections(REQ)
    tables=parse(dct,req)
    requirements_pdf(req)
    dictionary_pdf(dct,tables)


if __name__=="__main__":
    main()
