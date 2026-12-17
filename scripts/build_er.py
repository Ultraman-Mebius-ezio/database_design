# -*- coding: utf-8 -*-
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import landscape,A3
import xml.etree.ElementTree as ET
from math import hypot

OUT = Path(__file__).resolve().parents[1] / 'build'
(OUT / 'pdf').mkdir(parents=True, exist_ok=True)
for key,name in [('R','msyh.ttc'),('B','msyhbd.ttc'),('N','arialbd.ttf'),('A','arial.ttf')]:
    pm.registerFont(TTFont(key,'C:/Windows/Fonts/'+name))
W,H=2400,1697
fw,fh=landscape(A3)
pdf=canvas.Canvas(str(OUT/'pdf/外卖系统-ER图.pdf'),pagesize=(fw,fh),pageCompression=1)
pdf.setTitle("多平台外卖系统 | 实体关系图")
pdf.setAuthor('外卖数据库设计 · V1.0')
mx=ET.Element('mxfile',host='app.diagrams.net',type='device',compressed='false')
INK='#132E43'; DK='#234158'; TXT='#304C60'; GRAY='#50687B'; LIGHT='#CBD9E1'; WHITE='#FFFFFF'; LINE='#667F92'; PALE='#F1F5F7'
palette={
'a':('#116C67','#DCF3ED','平台与菜单'),
'b':('#1856A2','#E3EEFF','订单'),
'c':('#734798','#F2EAFB','资金'),
'd':('#955115','#FFF0D9','优惠与告警'),
'e':('#006987','#E0F2F9','配送与推荐')}
# Index is shared by all views, never a data key.
entities=[
('','a','',''),
('顾客','a','顾客码','昵称、电话、性别'),
('平台账户','a','账户码','顾客、所属平台、余额'),
('平台','a','平台码','平台名称'),
('商户','a','商户码','门店位置、起送价'),
('菜品分类','a','分类码','所属商户、分类名'),
('菜品','a','菜品码','现价、库存、状态'),
('收货地址','a','地址码','收货人、地址、坐标'),
('订单','b','订单码','应付金额、承诺送达时间'),
('订单明细','b','明细码','数量、单价及菜名快照'),
('订单状态日志','b','日志码','前后状态、变更时间'),
('评价','b','评价码','评分、内容、评价时间'),
('支付','c','支付码','金额、方式、支付状态'),
('退款','c','退款码','退款金额、退款状态'),
('账户流水','c','流水码','变动额、变动后余额'),
('券模板','d','模板码','范围、门槛、优惠规则'),
('用户券','d','用户券码','领取账户、状态、领取时间'),
('订单用券','d','用券码','抵扣金额、占用状态'),
('告警','d','告警码','订单、菜品或用户券'),
('骑手','e','骑手码','所属平台、接单状态'),
('骑手位置','e','位置码','经纬度、上报时间'),
('配送单','e','配送码','接单骑手、取送进度'),
('路线方案','e','方案码','起点位置、总里程、版本'),
('路线站点','e','站点码','取送顺序、预计到达时间'),
('地图路段','e','路段码','道路里程、骑行用时'),
('顺路推荐','e','推荐码','候选订单、绕行量、状态')]
def color(c):return HexColor(c)
def fmt(x):return str(round(x,3))
def width(txt,fs=22,font='R'):return pm.stringWidth(txt,font,fs)
def chk(txt,fs,avail,font='R'):
    n=width(txt,fs,font)
    if n>avail+1: warnings.append(f'p{pn} {txt} overflow {n:.1f}/{avail}')
def eid():
    global count
    count+=1
    return 'v'+str(count)
def box_xml(x,y,w,h,style,val='',parent='1',cid=None):
    if cid is None:cid=eid()
    if parent in parents: x,y=x-parents[parent][0],y-parents[parent][1]
    cc=ET.SubElement(root,'mxCell',id=cid,vertex='1',parent=parent,value=val,style=style)
    ET.SubElement(cc,'mxGeometry',x=fmt(x),y=fmt(y),width=fmt(w),height=fmt(h),**{'as':'geometry'})
    return cid
def rect(x,y,w,h,fill=WHITE,stroke=None,r=0,sw=1.7,parent='1',cid=None,xml=True,extra=''):
    if fill:pdf.setFillColor(color(fill))
    if stroke:pdf.setStrokeColor(color(stroke))
    pdf.setLineWidth(sw)
    pdf.roundRect(x,H-y-h,w,h,r,fill=int(bool(fill)),stroke=int(bool(stroke)))
    if xml:
        return box_xml(x,y,w,h,f'rounded={int(r>0)};absoluteArcSize=1;arcSize={2*r};fillColor={fill or "none"};strokeColor={stroke or "none"};strokeWidth={sw};html=0;'+extra,parent=parent,cid=cid)
def text(x,y,s,fs=22,co=TXT,font='R',align='left',parent='1',xml=True):
    wid=width(s,fs,font)
    a={'center':0.5,'left':0,'right':1}[align]
    xx=x-a*wid
    pdf.setFillColor(color(co));pdf.setFont(font,fs)
    pdf.drawString(xx,H-y-fs*(.345 if font in ('A','N') else .342),s)
    if xml:
        face='Arial' if font in ('A','N') else 'Microsoft YaHei'
        extra=18
        box_xml(xx-a*extra,y-fs*.78,wid+extra,fs*1.56,f'text;html=0;strokeColor=none;fillColor=none;align={align};verticalAlign=middle;spacing=0;whiteSpace=noWrap;overflow=visible;fontFamily={face};fontStyle={int(font in ("B","N"))};fontColor={co};fontSize={fs};connectable=0;',s,parent)
def rule(x,y,w,h=2,co=LIGHT,parent='1'):
    rect(x,y,w,h,co,parent=parent)
warnings=[];summary=[];physical=set();first=[]
def start(num,short,title,desc):
    global root,pn,count,parents,boxes,edges,segments,labels,edges_done
    pn=num;count=1;parents={};boxes={};edges=[];segments=[];labels=[];edges_done=[]
    page=ET.SubElement(mx,'diagram',id='sheet'+str(num),name=f'{num:02}  {short}')
    model=ET.SubElement(page,'mxGraphModel',dx='0',dy='0',grid='1',gridSize='10',guides='1',tooltips='1',connect='1',arrows='1',fold='1',page='1',pageScale='1',pageWidth=str(W),pageHeight=str(H),math='0',shadow='0',background=WHITE)
    root=ET.SubElement(model,'root')
    ET.SubElement(root,'mxCell',id='0');ET.SubElement(root,'mxCell',id='1',parent='0')
    pdf.saveState();pdf.scale(fw/W,fh/H);pdf.setLineJoin(1);pdf.setLineCap(1)
    pdf.bookmarkPage('p'+str(num));pdf.addOutlineEntry(short,'p'+str(num),level=0)
    # page furniture
    text(58,53,'外卖数据库设计',24,palette['a'][0],'B')
    text(255,53,'/',24,GRAY,'N')
    text(285,53,'概念结构' if num==1 else '逻辑结构',24,GRAY,'R')
    if num!=1:
        text(1990,53,'返回总图',23,palette['b'][0],'B','right',xml=False)
        pdf.linkRect('总图','p1',(1862,H-78,2002,H-22),relative=1,thickness=0)
    text(2340,53,'V1.0     /     '+f'0{num}    —    04',24,GRAY,'N','right')
    text(55,127,title,54,INK,'B')
    startx=60+width(title,54,'B')+39
    if num==1:
        xx=1056
        for (key,(co,tint,lab)),step in zip(palette.items(),[314,198,202,293,240]):
            rect(xx,117,20,20,co,r=5)
            text(xx+33,126,lab,26,TXT,'B')
            xx+=step
    else:
        rule(startx,105,2,45,LIGHT)
        text(startx+31,127,desc,26,GRAY)
    rule(58,189,W-116,2.4,'#B9CBD4')
def footer(words):
    rule(58,1551,2284,2.2,'#B9CBD4')
    x=60
    seq=[('1','恰好一个'),('0..1','最多一个'),('0..N','零个或多个'),('1..N','至少一个')]
    if pn!=1:seq=[('PK','主键'),('FK','外键'),('UQ','唯一约束'),('?','可空')]
    for n,t in seq:
        text(x,1610,n,25,INK,'N')
        x+=width(n,25,'N')+15;text(x,1610,t,23,TXT)
        x+=width(t,23)+51
    chk(words,23,2340-x);text(2340,1610,words,23,GRAY,'R','right')
def geom(k,x,y,w=308,h=158,rows=None,detail=None):
    if detail is None:detail=k
    boxes[k]=(x,y,w,h,rows,detail)
    if pn==1:first.append(detail)
    else:physical.add(detail)
def anchor(k,side):
    x,y,w,h,_,_=boxes[k];v=0
    if isinstance(side,tuple):side,v=side
    return {'L':(x-w/2,y+v),'R':(x+w/2,y+v),'T':(x+v,y-h/2),'B':(x+v,y+h/2)}[side]
def edge(src,a,tgt,b,label='',ends=('1','0..N'),via=(),at=None,offset=None):
    points=[anchor(src,a),*via,anchor(tgt,b)]
    for p,q in zip(points,points[1:]):
        if p[0]!=q[0] and p[1]!=q[1]:raise ValueError(('non orthogonal',p,q,src,tgt))
    edges.append((src,tgt,points,label,ends,at,offset))
def along(pts,d):
    for (x1,y1),(x2,y2) in zip(pts,pts[1:]):
        ll=hypot(x1-x2,y1-y2)
        if ll>=d:return x1+(x2-x1)*d/ll,y1+(y2-y1)*d/ll
        d-=ll
    return pts[-1]
def node(k):
    x,y,w,h,rows,idx=boxes[k]
    name,cat,pk,body=entities[idx]
    co,tint,_=palette[cat];l=x-w/2;t=y-h/2
    cid='ent'+str(k)
    key=idx==8
    head=61 if rows is None else 62
    full=key and pn==1
    border=co if key else '#B8CBD6'
    wid=3.1 if key else 1.9
    rect(l,t,w,h,WHITE,None,15,1.6,cid=cid,extra=f'container=1;collapsible=0;recursiveResize=0;strokeColor={border};strokeWidth={wid};')
    if pn==1:
        dest=2 if idx<=14 else (3 if idx<=18 else 4)
        pdf.linkRect(name,'p'+str(dest),(l,H-t-h,l+w,H-t),relative=1,thickness=0)
    parents[cid]=(l,t)
    rect(l+1,t+1,w-2,head-1,co if key else tint,r=14,parent=cid)
    rect(l+1,t+head-16,w-2,16,co if key else tint,parent=cid)
    rect(l,t,w,h,None,border,15,wid,xml=False)
    text(l+20,t+head/2-1,name,32 if rows is None else 31,WHITE if key else co,'B',parent=cid)
    text(l+w-20,t+head/2,f'{idx:02}',22,WHITE if key else co,'N','right',cid)
    if not rows:
        text(l+21,t+90,'PK',19,co,'N',parent=cid);text(l+61,t+89,pk,23,INK,'B',parent=cid)
        chk(body,22,w-36);text(l+20,t+129,body,22,TXT,parent=cid)
    else:
        allrows=[('PK',pk)]+rows
        step=(h-head-18)/len(allrows)
        for i,(tag,content) in enumerate(allrows):
            yc=t+head+8+(i+.5)*step
            fg=co if tag in ['PK','FK','FK?','UQ'] else GRAY
            if tag:text(l+20,yc,tag,19,fg,'N',parent=cid)
            fs=23 if w>=390 else 22
            xx=l+(78 if tag else 20)
            font='B' if tag=='PK' else 'R'
            while width(content,fs,font)>l+w-xx-16 and fs>19:fs-=1
            chk(content,fs,l+w-xx-15,font)
            text(xx,yc,content,fs,INK if tag=='PK' else TXT,font,parent=cid)
def edgeset():
    for src,tgt,pts,label,ends,at,off in edges:
        dists=[hypot(p[0]-q[0],p[1]-q[1]) for p,q in zip(pts,pts[1:])]
        total=sum(dists)
        path=pdf.beginPath();path.moveTo(pts[0][0],H-pts[0][1])
        for i,p in enumerate(pts[1:-1],1):
            r=min(11,dists[i-1]/2,dists[i]/2)
            ax,ay=along([p,pts[i-1]],r);bx,by=along([p,pts[i+1]],r)
            path.lineTo(ax,H-ay);path.curveTo(p[0],H-p[1],p[0],H-p[1],bx,H-by)
        path.lineTo(pts[-1][0],H-pts[-1][1])
        pdf.setStrokeColor(color(LINE));pdf.setLineWidth(2.65);pdf.drawPath(path,stroke=1,fill=0)
        for u,v in zip(pts,pts[1:]):segments.append((u,v,src,tgt))
        def rel(k,p):
            x,y,w,h,_,_=boxes[k]
            return fmt(.5+(p[0]-x)/w),fmt(.5+(p[1]-y)/h)
        u,v=rel(src,pts[0]);s,t=rel(tgt,pts[-1])
        cid=eid()
        cel=ET.SubElement(root,'mxCell',id=cid,edge='1',parent='1',source='ent'+str(src),target='ent'+str(tgt),
            style=f'edgeStyle=none;noEdgeStyle=1;rounded=1;strokeColor={LINE};strokeWidth=2.65;endArrow=none;startArrow=none;exitX={u};exitY={v};entryX={s};entryY={t};exitPerimeter=0;entryPerimeter=0;')
        ge=ET.SubElement(cel,'mxGeometry',relative='1',**{'as':'geometry'})
        if len(pts)>2:
            arr=ET.SubElement(ge,'Array',**{'as':'points'})
            for xx,yy in pts[1:-1]:ET.SubElement(arr,'mxPoint',x=fmt(xx),y=fmt(yy))
        def tag(txt,dist,val=False,dy=0,dx=0):
            xx,yy=along(pts,dist)
            fs=20 if val else 22
            font='N' if val else 'R'
            fg=DK if val else GRAY
            ww=width(txt,fs,font);hh=fs+7
            labels.append((xx+dx,yy+dy,txt,fs,fg,font,ww+10,hh,src,tgt))
            face='Arial' if val else 'Microsoft YaHei'
            obj=ET.SubElement(root,'mxCell',id=eid(),parent=cid,vertex='1',connectable='0',value=txt,style=f'edgeLabel;html=0;align=center;verticalAlign=middle;resizable=0;labelBackgroundColor=#FFFFFF;fontColor={fg};fontFamily={face};fontStyle={int(val)};fontSize={fs};spacing=2;')
            geom0=ET.SubElement(obj,'mxGeometry',x=fmt(dist*2/total-1),relative='1',**{'as':'geometry'})
            ET.SubElement(geom0,'mxPoint',x=fmt(dx),y=fmt(dy),**{'as':'offset'})
        for i,(num,(p,q)) in enumerate(zip(ends,[(pts[0],pts[1]),(pts[-1],pts[-2])])):
            if num:
                isV=(p[0]==q[0]);pad=22 if isV else width(num,20,'N')/2+12
                tag(num,total-pad if i else pad,True)
        if label:
            if at is None and len(pts)==2 and pts[0][1]==pts[1][1]:dist=total/2+(width(ends[0],20,'N')-width(ends[1],20,'N'))/2
            elif isinstance(at,tuple):dist=sum(dists[:at[0]])+at[1]*dists[at[0]]
            else:dist=total*(.5 if at is None else at)
            tag(label,dist,False,*(off or (0,0)))
        edges_done.append((src,tgt))
    for x,y,txt,fs,fg,font,ww,hh,_,_ in labels:
        rect(x-ww/2,y-hh/2,ww,hh,WHITE,r=3,xml=False)
        text(x,y-1,txt,fs,fg,font,'center',xml=False)
    for k in boxes:node(k)
def finish():
    # Check every edge against non-participating nodes, every label against other labels and nodes.
    for a,b,s,t in segments:
        for k,(x,y,w,h,_,_) in boxes.items():
            if k in [s,t]:continue
            if max(a[0],b[0])>x-w/2-4 and min(a[0],b[0])<x+w/2+4 and max(a[1],b[1])>y-h/2-4 and min(a[1],b[1])<y+h/2+4:
                warnings.append(f'p{pn} {s}-{t} line through box {k}')
    for i,(u,v,n,_,_,_,ww,hh,src,tgt) in enumerate(labels):
        for k,(x,y,w,h,_,_) in boxes.items():
            if abs(x-u)*2<w+ww and abs(y-v)*2<h+hh:warnings.append(f'p{pn} label {n} {src}-{tgt} near node {k}')
        for x,y,n2,_,_,_,w,h,s,t in labels[:i]:
            if abs(x-u)*2<w+ww and abs(y-v)*2<h+hh:warnings.append(f'p{pn} label overlap {n} {src}-{tgt} with {n2} {s}-{t}')
    for i,(pa,pb,sa,ta) in enumerate(segments):
        for qa,qb,sb,tb in segments[:i]:
            if sa==sb and ta==tb:continue
            for d in (0,1):
                a=1-d
                if pa[d]==pb[d]==qa[d]==qb[d] and max(min(pa[a],pb[a]),min(qa[a],qb[a]))<=min(max(pa[a],pb[a]),max(qa[a],qb[a])):
                    warnings.append(f'p{pn} coincident edges {sa}-{ta} {sb}-{tb}')
        for lx,ly,lt,_,_,_,ww,hh,ss,tt in labels:
            if sa==ss and ta==tt:continue
            if max(pa[0],pb[0])>lx-ww/2 and min(pa[0],pb[0])<lx+ww/2 and max(pa[1],pb[1])>ly-hh/2 and min(pa[1],pb[1])<ly+hh/2:
                warnings.append(f'p{pn} edge {sa}-{ta} near label {ss}-{tt} {lt}')
    for i,((x1,y1),(x2,y2),src,tgt) in enumerate(segments):
        if x1==x2:continue
        for (a,b),(c,d),s,t in segments:
            if a==c and min(x1,x2)<a<max(x1,x2) and min(b,d)<y1<max(b,d):
                warnings.append(f'p{pn} crossed {src}-{tgt} {s}-{t} at {a},{y1}')
    summary.append((pn,len(boxes),len(edges),edges_done))
    pdf.showPage()
def note(x,y,w,h,head,lines,cat='a',fs=23):
    co,tint,_=palette[cat]
    rule(x,y,w,3.5,co)
    text(x,y+43,head,29,co,'B')
    for j,ln in enumerate(lines):
        chk(ln,fs,w);text(x,y+96+j*40,ln,fs,TXT)

def overview():
    start(1,'外卖系统 E-R 总图','多平台外卖系统 · E-R 总图','')
    xs=[212,706,1200,1694,2188];ys=[308,579,850,1121,1392]
    layout=[[1,2,3,4,5],[14,7,10,9,6],[13,12,8,11,18],[15,16,17,25,21],[24,23,22,20,19]]
    for y,ids in zip(ys,layout):
        for x,k in zip(xs,ids):geom(k,x,y)
    N=('1','0..N');M=('1','1..N');U=('1','0..1')
    edge(1,'R',2,'L','开通')
    edge(3,'L',2,'R','管理')
    edge(3,'R',4,'L','入驻')
    edge(4,'R',5,'L','设置')
    edge(5,'B',6,'T','归类')
    edge(2,'B',7,'T','保存')
    edge(2,('B',-99),14,'T','记账',via=[(607,443),(212,443)],at=(1,.52))
    edge(2,('B',98),8,('T',-108),'下单',via=[(804,433),(948,433),(948,712),(1092,712)],at=(2,.52))
    edge(4,('B',-99),8,('T',108),'受理',via=[(1595,433),(1446,433),(1446,697),(1308,697)],at=(2,.54))
    edge(7,('B',96),8,('L',-51),'选用',via=[(802,746),(962,746),(962,799)],at=(1,.42))
    edge(8,'T',10,'B','记录',M)
    edge(8,('R',-49),9,'B','包含',M,[(1496,801),(1496,726),(1694,726)],(2,.48))
    edge(6,'L',9,'R','列入')
    edge(6,'B',18,'T','触发',('0..1','0..N'))
    edge(8,'R',11,'L','获评',U)
    edge(8,('L',23),12,('R',23),'发起')
    edge(12,'L',13,'R','退回')
    edge(12,('T',-94),14,('B',99),'余额扣款',('0..1','0..1'),[(612,713),(311,713)],(1,.53))
    edge(13,'T',14,'B','入账',('0..1','0..1'))
    edge(15,'R',16,'L','发放')
    edge(16,'R',17,'L','抵扣')
    edge(8,'B',17,'T','用券')
    edge(8,('R',49),21,'T','分配配送',N,[(1446,899),(1446,959),(2188,959)],(2,.55))
    edge(8,('B',102),25,'T','作为候选单',N,[(1302,1000),(1694,1000)],(1,.52))
    edge(21,'L',25,'R','搭配')
    edge(19,'T',21,'B','承接')
    edge(19,'L',20,'R','上报')
    edge(20,'L',22,'R','起点')
    edge(22,('T',70),25,'B','试算方案',U,[(1270,1256),(1694,1256)],(1,.50))
    edge(22,'L',23,'R','排序',M)
    edge(24,'R',23,'L','到达')
    edgeset()
    footer('总图展示主要联系。在 PDF 中点击实体，可跳到对应分图查看外键与约束。')
    finish()

def save():
    pdf.save()
    for page in mx:
        base=page.find('mxGraphModel/root')
        for cell in base.findall('mxCell'):
            if not cell.get('id','').startswith('ent'): continue
            # A single explicit style definition per property for diagram editors.
            sty=dict(s.split('=',1) for s in cell.get('style','').strip(';').split(';'))
            cell.set('style',''.join(k+'='+v+';' for k,v in sty.items()))
    ET.indent(mx,space='  ')
    ET.ElementTree(mx).write(OUT/'外卖系统-ER图.drawio',encoding='utf-8',xml_declaration=True)
    print('Pages:',[(a,b,c) for a,b,c,d in summary])
    print('Missing from detail:',set(first)-physical)
    print('\n'.join(warnings) if warnings else 'No overlaps or crossings.')

N=('1','0..N');M=('1','1..N');U=('1','0..1');OPT=('0..1','0..N');BOTH=('0..1','0..1')
attr={
1:[('','昵称、电话、性别'),('','顾客状态、注册时间')],
2:[('FK','顾客码、平台码'),('UQ','顾客码 + 平台码'),('','可用余额、账户状态')],
3:[('','平台名称、启用状态')],
4:[('FK','平台码'),('','商户名、简介、营业状态'),('','电话、门店地址、经纬度'),('','起送价、配送费、配送范围')],
5:[('FK','商户码'),('','分类名称、排序号'),('UQ','商户码 + 分类名称')],
6:[('FK','分类码'),('','菜品名、描述、分量'),('','原价、现价、单份打包费'),('','可售库存、上下架状态')],
7:[('FK','账户码'),('','收货人、称谓、电话'),('','详细地址、经纬度'),('','默认标记、停用标记')],
8:[('FK','账户码、商户码、地址码'),('','状态、下单时间、承诺送达时间'),('','取送快照、预计出餐时间、备注'),('','商品额、配送费、打包费'),('','优惠额、应付额、下单请求号')],
9:[('FK','订单码、菜品码'),('','菜品名快照、分量快照'),('','下单单价、数量、商品小计'),('','单份打包费快照、口味备注')],
10:[('FK','订单码'),('','变更前状态、变更后状态'),('','发生时间、操作方、原因')],
11:[('FK','订单码'),('UQ','订单码'),('','评分、评价内容、评价时间')],
12:[('FK','订单码'),('UQ','支付请求号'),('','渠道、金额、状态'),('','发起时间、支付完成时间')],
13:[('FK','支付码'),('UQ','退款请求号'),('','退款金额、状态、原因'),('','申请时间、退款完成时间')],
14:[('FK','账户码'),('FK?','支付码、退款码'),('','业务类型、业务流水号'),('','变动额、变动后余额、时间')],
15:[('FK','平台码'),('FK?','商户码、菜品码'),('','范围、类型、门槛、减免额或折扣率'),('','抵扣上限、互斥组、每人限领数'),('','生效时间、失效时间、发放状态')],
16:[('FK','账户码、模板码'),('','领取时间、状态、核销时间')],
17:[('FK','订单码、用户券码'),('UQ','订单码 + 用户券码'),('','抵扣顺序、抵扣金额、状态'),('','占用时间、释放时间')],
18:[('FK?','订单码、菜品码、用户券码'),('','类型、触发时间、说明'),('','处理状态、处理时间、去重键')],
19:[('FK','平台码'),('','姓名、电话、性别、接单状态'),('','同时接单上限、任务版本号')],
20:[('FK','骑手码'),('','经纬度、坐标系、上报时间')],
21:[('FK','订单码、骑手码'),('','配送状态、派单时间、接单时间'),('','到店、取餐、送达、结束时间'),('','预计送达时间、配送里程、结束原因')],
22:[('FK','起点位置码'),('','任务版本号、规划时间、方案状态'),('','总里程、总用时、计算方式')],
23:[('FK','方案码、订单码、入站路段码'),('UQ','方案码 + 站序'),('UQ','方案码 + 订单码 + 取送类型'),('','站点经纬度、预计到达及离开时间')],
24:[('','起终点经纬度、坐标系、出行方式'),('','地图服务商、查询时间、失效时间'),('','道路距离、预计用时、路径摘要')],
25:[('FK','基准配送码、候选订单码'),('FK','原方案码、试算方案码'),('UQ','试算方案码'),('','增量里程、增量用时、推荐状态'),('','推送、过期及响应时间、拒绝原因')]
}
def trade():
    start(2,'下单与资金','下单与资金','订单保留下单时的价格和地址。付款、退款各有凭证，余额变动另记流水。')
    xs=[224,712,1200,1688,2176];ys=[369,768,1167]
    for y,ids in zip(ys,[[1,2,3,4,5],[14,7,8,9,6],[13,12,10,11,0]]):
        for x,k in zip(xs,ids):
            if k:geom(k,x,y,332,286,attr[k])
    edge(1,'R',2,'L','开通')
    edge(3,'L',2,'R','管理')
    edge(3,'R',4,'L','入驻')
    edge(4,'R',5,'L','设置')
    edge(5,'B',6,'T','归类')
    edge(2,'B',7,'T','保存')
    edge(2,('B',-106),14,'T','发生',N,[(606,568),(224,568)],(1,.51))
    edge(2,('B',105),8,('T',-95),'下单',N,[(817,568),(1105,568)],(1,.5))
    edge(4,'B',8,('T',95),'受理',N,[(1688,568),(1295,568)],(1,.5))
    edge(7,'R',8,'L','选用')
    edge(8,'R',9,'L','包含',M)
    edge(6,'L',9,'R','列入')
    edge(8,'B',10,'T','记录',M)
    edge(8,('B',106),11,'T','完成后评价',U,[(1306,967),(1688,967)],(1,.5))
    edge(8,('B',-105),12,('T',97),'发起支付',N,[(1095,967),(809,967)],(1,.5))
    edge(12,'L',13,'R','退款')
    edge(12,('T',-101),14,('B',106),'余额支付',BOTH,[(611,967),(330,967)],(1,.5))
    edge(13,'T',14,'B','入账',BOTH)
    edgeset()
    note(2010,1025,332,288,'金额怎么算',[
      '商品额 = 各明细小计之和','小计 = 下单单价 × 数量','应付 = 商品额 + 打包费','           + 配送费 − 优惠额','净收 = 成功支付 − 成功退款'],'c',22)
    note(58,1350,724,175,'下单前校验归属',[
        '地址属于下单账户，菜品均属于接单商户。','账户和商户必须在同一平台。停用地址不改历史快照。'],'a')
    note(844,1350,726,175,'订单状态只沿合法路径前进',[
        '待支付 → 待接单 → 备餐中 → 待取餐 → 配送中 → 已完成。','从创建起逐次记日志，取消与退款分别处理。'],'b')
    note(1630,1350,712,175,'同一笔钱只记一次',[
        '支付允许重试，一单最多成功一次。累计退款不超过实付。','余额扣款、退款各写一条流水，充值不挂支付或退款。'],'c')
    footer('编号与总图一致。扣款和退款流水只关联对应凭证，充值流水两项均空。')
    finish()

def group3(matrix,replace):
    xs=[268,902,1536];ys=[369,768,1167]
    for y,ids in zip(ys,matrix):
        for x,k in zip(xs,ids):
            geom(k,x,y,420,286,replace.get(k,attr[k]))
def sidehead(title,subtitle,cat):
    co,tint,_=palette[cat]
    rect(1805,226,537,1084,'#F6F9FB',r=16)
    rule(1836,260,50,6,co)
    text(1835,315,title,32,co,'B')
    text(1835,365,subtitle,22,GRAY)
def pairs(y,entries,step=54,highlight=(),cat='d'):
    for i,(a,b) in enumerate(entries):
        co=palette[cat][0] if i in highlight else TXT
        f='B' if i in highlight else 'R'
        chk(a,23,475-width(b,23,f)-14,f)
        text(1836,y+i*step,a,23,co,f)
        text(2309,y+i*step,b,23,co,f,'right')
def side_title(y,t):
    rule(1836,y-45,473,1.7,LIGHT)
    text(1836,y,t,25,INK,'B')
def side_lines(y,items,step=38):
    for i,s in enumerate(items):
        chk(s,22,475)
        text(1836,y+i*step,s,22,TXT)
def discount():
    start(3,'用券与告警','用券与告警','券模板规定怎么用，用户券记录谁领了，订单用券记录这一单实际抵扣了多少。')
    group3([[4,3,2],[15,16,17],[6,18,8]],{
        4:[('FK','平台码'),('','商户名、营业状态、起送价'),('','门店地址、经纬度、配送范围')],
        6:[('FK','分类码'),('','菜品名、现价、可售库存、状态'),('','原价、分量、单份打包费')],
        8:[('FK','账户码、商户码、地址码'),('','商品额、优惠额、应付额'),('','订单状态、下单时间、承诺送达时间')]})
    edge(3,'L',4,'R','入驻')
    edge(3,'R',2,'L','管理')
    edge(3,('B',-95),15,('T',116),'发行',N,[(807,568),(384,568)],(1,.52))
    edge(4,('B',-87),15,('T',-87),'限店',OPT)
    edge(6,'T',15,'B','限品',OPT)
    edge(2,'B',16,('T',95),'领取',N,[(1536,568),(997,568)],(1,.48))
    edge(15,'R',16,'L','发放')
    edge(16,'R',17,'L','用于')
    edge(8,'T',17,'B','抵扣')
    edge(6,'R',18,'L','触发',OPT)
    edge(16,'B',18,'T','触发',OPT)
    edge(8,'L',18,'R','触发',OPT)
    edgeset()
    sidehead('一笔订单的选券过程','单位为元，配送费和打包费不参加优惠。','d')
    pairs(434,[('商品金额','60.00'),('配送费 + 打包费','4.00 + 2.00')],50)
    side_title(572,'可用券与互斥规则')
    side_lines(622,['店铺券 A 满 50 减 8。','店铺券 B 打八折，最多减 10。','平台券 C 满 55 减 6。','A、B 同组互斥，C 可与任一张叠加。'])
    side_title(839,'逐一比较应付金额')
    pairs(892,[('不用券','66.00'),('仅用 C','60.00'),('仅用 A  /  仅用 B','58.00  /  56.00'),('A + C','52.00'),('B + C','50.00')],51,(4,))
    rule(1836,1148,473,1.7,LIGHT)
    side_lines(1191,['按优惠前的 60 元判断三张券的门槛。','B 原可减 12 元，封顶后减 10 元。','最终应付 60 + 4 + 2 − 10 − 6 = 50 元。'])
    note(58,1350,724,175,'适用范围三选一',[
        '平台券不填商户和菜品。店铺券只填商户，单品券只填菜品。','券、账户、商户和菜品必须属于同一平台。'],'d',22)
    note(844,1350,726,175,'一张券同时只能用于一单',[
        '提交订单时占用，付款成功后核销。未付款取消则释放。','旧的用券记录保留，防止同一张券被重复抵扣。'],'d',22)
    note(1630,1350,712,175,'一条告警只指向一个对象',[
        '订单超时、在售菜品售罄、用户券即将过期分别触发。','三个目标外键恰好填一个，同一问题未解除前只提醒一次。'],'d',22)
    footer('同组券最多选一张。先按适用商品金额判断门槛，再按单品、店铺、平台的顺序抵扣。')
    finish()

def delivery():
    start(4,'多单配送与顺路推荐','多单配送与顺路推荐','“双胞胎订单”指能顺路一起送的订单。地图服务给出道路里程和用时，系统据此安排取送顺序。')
    group3([[3,19,20],[21,25,22],[8,23,24]],{
        8:[('FK','账户码、商户码、地址码'),('','取送坐标快照、订单状态'),('','预计出餐时间、承诺送达时间')]})
    edge(3,'R',19,'L','签约')
    edge(19,'R',20,'L','上报')
    edge(19,'B',21,'T','承接',N,[(902,568),(268,568)],(1,.5))
    edge(20,'B',22,'T','起点')
    edge(21,'R',25,'L','基准单')
    edge(8,('T',-103),21,('B',-103),'派送')
    edge(8,('T',112),25,('B',-111),'候选单',N,[(380,966),(791,966)],(1,.52))
    edge(22,('L',-65),25,('R',-65),'原方案')
    edge(22,('L',65),25,('R',65),'试算方案',U)
    edge(22,'B',23,'T','依次经过',M,[(1536,967),(902,967)],(1,.5))
    edge(8,'R',23,'L','取或送')
    edge(24,'L',23,'R','入站')
    edgeset()
    sidehead('骑手手上已有一单','模拟数据，用来判断订单 B 是否顺路。','e')
    pairs(430,[('当前时间','12:00'),('订单 A 承诺送达','12:20'),('订单 B 承诺送达','12:25')],48,(), 'e')
    side_title(613,'试算取送顺序')
    pairs(672,[('01    到店取 A','12:04'),('02    到店取 B','12:08'),('03    送达 A','12:16'),('04    送达 B','12:22')],50,(),'e')
    side_title(922,'与原路线比较')
    pairs(977,[('原路线','4.2 公里  /  14 分钟'),('加入 B 后','4.9 公里  /  22 分钟'),('增加的路程和时间','0.7 公里  /  8 分钟')],51,(2,),'e')
    rule(1836,1131,473,1.7,LIGHT)
    side_lines(1175,['两单都准时，且 A 只比原计划晚 2 分钟。','若最多绕行 1 公里，原单最多延时 3 分钟，','可以推送 B。骑手确认后才分配新订单。'])
    note(58,1350,724,175,'取送约束',[
        '未取餐的订单先取后送，计入等餐时间。已取餐的只规划送达点。','在不超载、所有订单都准时的方案中，选择道路总里程最短的。'],'e',22)
    note(844,1350,726,175,'用道路数据判断顺路',[
        '起点取同一条骑手位置记录。往返分开查询，路段不可颠倒。','地图数据缺失或过期时重新测算，未验证前不推送。'],'e',22)
    note(1630,1350,712,175,'接单时再核验',[
        '核对骑手任务版本、候选订单状态和推荐有效期。','同一订单只能有一条有效配送记录，改派保留旧记录。'],'e',22)
    footer('站序在方案内唯一。入站路段从骑手起点或上一站出发，终点必须与当前站点一致。')
    finish()
if __name__=='__main__':
    overview();trade();discount();delivery()
    assert set(first)==physical==set(range(1,26))
    save()
