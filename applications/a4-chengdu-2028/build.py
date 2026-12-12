import fitz, io, re
from PIL import Image
D='applications/a4-chengdu-2028/'
CVPDF=r'C:\Users\ahmad\.claude\skills\ahmad-profile\references\cv-ahmad-haddad-2026.pdf'
PF=r'C:\Users\ahmad\Downloads\for visa\ahmad haddad - portfolio behance.pdf'
W,H=595,842
CSS="body,p,li{font-family:sans-serif;font-size:10.5px;line-height:1.4} h2{font-size:17px} h3{font-size:12px;margin-bottom:0}"
def flow(doc, html):
    story=fitz.Story(html,user_css=CSS)
    buf=io.BytesIO(); w=fitz.DocumentWriter(buf); more=1
    while more:
        dev=w.begin_page(fitz.paper_rect('a4'))
        more,_=story.place(fitz.Rect(50,45,W-50,H-45)); story.draw(dev); w.end_page()
    w.close(); doc.insert_pdf(fitz.open('pdf',buf.getvalue()))
def jpg(page,dpi,clip=None,q=82):
    pm=page.get_pixmap(dpi=dpi,clip=clip,alpha=False)
    b=io.BytesIO(); Image.frombytes('RGB',(pm.width,pm.height),pm.samples).save(b,'JPEG',quality=q); return b.getvalue()

# photo crop from CV header
cv=fitz.open(CVPDF)[0]; r=cv.rect
open(D+'Ahmad Haddad - photo.jpg','wb').write(jpg(cv,260,fitz.Rect(r.width*0.08,r.height*0.055,r.width*0.41,r.height*0.262),92))

# CV: English original + Chinese version
out=fitz.open(); out.new_page(width=W,height=H).insert_image(fitz.Rect(0,0,W,H),stream=jpg(cv,170))
flow(out,"""<h2>艾哈迈德·哈达德（Ahmad Haddad）</h2>
<p>导演、摄影指导、调色师、剪辑师 · 约旦伊尔比德<br>ahmad000haddad@gmail.com · +962 79 925 6345<br>behance.net/ahmad00haddad · ahmadhaddad.lovable.app</p>
<h3>简介</h3><p>2014年开始摄影，2018年进入影视行业。曾在约旦、阿联酋、沙特阿拉伯、突尼斯、摩洛哥和毛里塔尼亚工作。语言：阿拉伯语（母语）、英语（工作语言）。</p>
<h3>工作经历</h3><ul>
<li>FAII HOUSE（青年自由职业者团队），创始人兼创意总监，2024年6月至今</li>
<li>FOX Multimedia Services，自由摄影师，2024年10月至2026年5月</li>
<li>L'Occitane en Provence 迪拜广告项目，摄影指导，2025年</li>
<li>Khutwa Media Production，电视节目《Qalby Etmaan》摄影师</li>
<li>Graphite Studio，迪拜 Liwa 国际节摄影师，2022至2023年</li>
<li>MEA Productions，为 Al-Mamlaka 电视台拍摄内容</li>
<li>Rum Production，商业摄影师，2018至2019年</li></ul>
<h3>社区与公益合作</h3><p>联合国妇女署、联合国儿童基金会、美国国际开发署、Mercy Corps、Erasmus、Community Jameel、全球青年道路安全联盟、QRTA。纪录系列《Nas Irbid》记录伊尔比德的店主、手艺人和家庭。</p>
<h3>商业品牌合作</h3><p>L'Occitane、Kitco Arabia、Crafttec、Kareem Hypermarket、Astrolabe、Khan Zaid、Em Sherif Café Amman、Jerusalem Roastery 等。</p>
<h3>奖项与入选</h3><ul>
<li>《Ezwitti》：2022年半岛电视台纪录片比赛二等奖</li>
<li>道路安全短片：全球青年道路安全联盟青年组一等奖（2022年）</li>
<li>《Error 017》：Mentor Arabia 最佳影片奖</li>
<li>《Bakeer》（摄影、剪辑、调色）：科威特 AIU 国际电影节官方入选</li></ul>
<h3>教育</h3><p>雅尔穆克大学计算机工程学士（2016至2022年）</p>""")
out.save(D+'Ahmad Haddad - CV EN-CN.pdf',deflate=True,garbage=4)

# proposal EN + CN from the package file
md=open('docs/a4-residency-package-2026-10-29.md',encoding='utf-8').read()
def sect(a,b): return md[md.index(a):md.index(b)].split('\n',1)[1].strip()
def html(t):
    t=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',t); t=re.sub(r'\*(.+?)\*',r'<i>\1</i>',t)
    return ''.join('<p>%s</p>'%p.replace('\n','<br>') for p in t.split('\n\n'))
out=fitz.open()
flow(out,'<h2>Project proposal: Spring 2028</h2>'+html(sect('## Project proposal (EN','## 项目方案')))
flow(out,'<h2>项目方案：2028年春季</h2>'+html(sect('## 项目方案 (CN)','> Note for Ahmad')))
out.save(D+'Ahmad Haddad - Project proposal EN-CN.pdf',deflate=True,garbage=4)

# portfolio
out=fitz.open()
flow(out,"""<h2>Portfolio 作品集: Ahmad Haddad</h2>
<p><b>Nas Irbid</b> · short documentary series on the people of Irbid. 伊尔比德人物纪录系列。<br>behance.net/gallery/249073285/_</p>
<p><b>Rajaa</b> (USAID) · a woman and her home business. 一位女性与她的家庭生意。<br>behance.net/gallery/206048153/Rajaa-USAID</p>
<p><b>Bani Kinana</b> · tourism and heritage in northern Jordan. 约旦北部的旅游与遗产。<br>behance.net/gallery/179156911/_</p>
<p><b>Ehsan Haddad</b> · documentary portrait. 人物纪录片。<br>behance.net/gallery/251521863/Ehsan-Haddad-Documentary</p>
<p><b>Astrolabe Matcha</b> · commercial campaign. 商业广告。<br>behance.net/gallery/254729309/Astrolabe-Matcha-Campaign</p>
<p><b>Em Sherif Café Amman</b> · hospitality brand. 餐饮品牌。<br>behance.net/gallery/206884241/Em-Sherif-Cafe-Amman</p>
<p>All work 全部作品: behance.net/ahmad00haddad</p>""")
src=fitz.open(PF)[0]; r=src.rect
pg=out.new_page(width=W,height=H)
pg.insert_image(fitz.Rect(30,65,W-30,H-30),stream=jpg(src,200,fitz.Rect(r.width*0.205,r.height*0.168,r.width*0.995,r.height*0.868)))
pg.draw_rect(fitz.Rect(30,315.5,W-30,329),color=(1,1,1),fill=(1,1,1))
out.save(D+'Ahmad Haddad - Portfolio EN-CN.pdf',deflate=True,garbage=4)
