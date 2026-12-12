import fitz
d=fitz.open('form/Application Form 2027.pdf'); p=d[0]
CSS="*{font-family:sans-serif;font-size:9px;line-height:1.25} p{margin:0 0 3px 0}"
def put(r,html,size=9):
    s,_=p.insert_htmlbox(fitz.Rect(*r),html,css=CSS.replace('9px','%spx'%size),scale_low=0.6)
    assert s>=0,(r,html)
put((200,132,545,148),'A4 International Residency Fellowship (Fully Funded), Spring 2028 · A4国际驻留奖学金（全额资助），2028年春季')
put((130,181,372,202),'Ahmad Haddad 艾哈迈德·哈达德')
put((462,181,543,202),'Irbid, Jordan<br>约旦伊尔比德',8)
put((129,206,210,225),'+962 79 925 6345',8)
put((294,206,377,225),'+962 79 925 6345',8)
put((461,207,545,225),'ahmad000haddad@gmail.com',6.5)
put((129,232,263,304),'Film: directing, cinematography, colour grading, editing; photography<br>电影：导演、摄影、调色、剪辑；图片摄影')
put((408,232,543,304),'<p>Yes. Communities and NGOs: UN Women, UNICEF, USAID, Mercy Corps, Erasmus. Brands: L&#39;Occitane, Astrolabe, Em Sherif Café Amman.</p><p>有。与联合国妇女署、联合国儿童基金会等公益机构及L&#39;Occitane等商业品牌合作。</p>',8)
put((130,308,543,379),'<p>I am a director and cinematographer from Irbid, Jordan: photography since 2014, cinema since 2018, founder of FAII HOUSE, a team of young freelancers. I have filmed in Jordan, the UAE, Saudi Arabia, Tunisia, Morocco and Mauritania. My documentary Ezwitti won second prize in the Al Jazeera Documentary Competition 2022.</p><p>来自约旦伊尔比德的导演和摄影指导：2014年开始摄影，2018年进入影视行业，青年自由职业者团队FAII HOUSE创始人。曾在约旦、阿联酋、沙特阿拉伯、突尼斯、摩洛哥和毛里塔尼亚拍摄。纪录片《Ezwitti》获2022年半岛电视台纪录片比赛二等奖。</p>')
put((222,405,543,463),'<p>Through my own search for international residencies, on the A4 Art Museum website.</p><p>我在查找国际驻留项目时，从A4美术馆官网了解到。</p>')
put((222,471,543,558),'<p>No, not yet.</p><p>尚未参加过。</p>')
put((185,586,543,627),'The Old Hands of the New South, short documentary. Preferred dates: Spring 2028 (April–June).<br>《新南城里的老手艺》，短纪录片。期望驻留时间：2028年春季（4月至6月）。')
put((185,633,543,794),'<p><b>Idea:</b> a 12–15 minute documentary about one person in or near the A4 district who does an old kind of work in the new southern city, followed over several weeks, with their consent and seeing the cut first.</p><p><b>Public events:</b> a dawn phone-filming walk with residents; a first screening for the people in the film.</p><p><b>Plan (8 weeks):</b> weeks 1–2 meeting people and choosing the subject with the Super Agent; 3–6 filming; 7–8 edit, colour and screenings.</p><p><b>Budget (RMB 10,000):</b> translator/fixer, sound recordist, local transport, drives, subtitles, screening. Full proposal attached.</p><p><b>构想：</b>12至15分钟纪录片，跟拍A4区域附近一位在新南城从事老行当的人，事先征得同意，本人先看剪辑版本。<b>公共活动：</b>与居民的清晨手机拍摄散步；为片中人举行首映。<b>进度（8周）：</b>第1–2周走访并与超级经纪人选定对象；第3–6周拍摄；第7–8周剪辑、调色和放映。<b>经费（1万元）：</b>翻译向导、录音师、交通、硬盘、字幕、放映。完整方案见附件。</p>',8.5)
d.save('Ahmad Haddad - A4 Application Form.pdf',deflate=True,garbage=4)
d[0].get_pixmap(dpi=100).save(r'C:\Users\ahmad\AppData\Local\Temp\claude\s\300341182276\scratchpad\filled.png')
