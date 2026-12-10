import fitz, io
from PIL import Image
R = r'C:\Users\ahmad\.claude\skills\ahmad-profile\references\cv-ahmad-haddad-2026.pdf'
P = r'C:\Users\ahmad\Downloads\for visa\ahmad haddad - portfolio behance.pdf'
W, H = 595, 842

def jpg(page, dpi, clip=None, q=82):
    pm = page.get_pixmap(dpi=dpi, clip=clip, alpha=False)
    im = Image.frombytes('RGB', (pm.width, pm.height), pm.samples)
    b = io.BytesIO(); im.save(b, 'JPEG', quality=q, optimize=True)
    return b.getvalue()

out = fitz.open()
cv = fitz.open(R)[0]
pg = out.new_page(width=W, height=H)
pg.insert_image(pg.rect, stream=jpg(cv, 170), keep_proportion=True)

html = """
<h2>Residency proposal: One Working Day on Sado</h2>
<p>Ahmad Haddad, director and cinematographer, Irbid, Jordan</p>
<h3>Project</h3>
<p>A short observational film, about 8 minutes, on one working day of people on Sado, and on the sounds and light of the island. It is made with the residents' agreement and shown to them before anyone else.</p>
<h3>Why</h3>
<p>Much of my work is about people and the places they belong to: a documentary series about the shop owners, craftspeople and families of Irbid, and a film about tourism and heritage in Bani Kinana, in the north of Jordan. I want to try that way of watching in a place where I am the stranger and have to listen more than I speak.</p>
<h3>Plan for one to two weeks</h3>
<ul>
<li>First days: meet people, walk, listen, ask for permission. No camera until someone agrees.</li>
<li>Middle: filming with a small camera and sound kit, working alone.</li>
<li>End: a rough cut and a free open studio with a conversation.</li>
</ul>
<h3>Practical</h3>
<p>Preferred dates: spring 2027, open to your calendar. Language: English. I understand the studio fee is 22,000 yen per week and that travel, lodging, insurance and living costs are mine.</p>
<h3>Selected work</h3>
<p>Nas Irbid (series on the people of Irbid): behance.net/gallery/249073285/_<br>
Bani Kinana documentary: behance.net/gallery/179156911/_<br>
Rajaa (portrait of a woman running a home business): behance.net/gallery/206048153/Rajaa-USAID<br>
Ehsan Haddad documentary: behance.net/gallery/251521863/Ehsan-Haddad-Documentary</p>
<p>All work: behance.net/ahmad00haddad &middot; ahmadhaddad.lovable.app<br>
ahmad000haddad@gmail.com &middot; +962 79 925 6345</p>
"""
pg = out.new_page(width=W, height=H)
pg.insert_htmlbox(fitz.Rect(50, 45, W-50, H-40), html,
    css="body,p,li{font-family:sans-serif;font-size:10.5px;line-height:1.35} h2{font-size:17px} h3{font-size:12px;margin-bottom:0}")

# portfolio grid only (right part of the profile screenshot)
src = fitz.open(P)[0]
r = src.rect
clip = fitz.Rect(r.width*0.205, r.height*0.168, r.width*0.995, r.height*0.868)
pg = out.new_page(width=W, height=H)
pg.insert_text((50, 45), "Portfolio: stills from selected projects", fontsize=14)
pg.insert_image(fitz.Rect(30, 65, W-30, H-30), stream=jpg(src, 200, clip), keep_proportion=True)
pg.draw_rect(fitz.Rect(30, 315.5, W-30, 329), color=(1,1,1), fill=(1,1,1))
out.save('applications/sado-2027/Ahmad Haddad - Sado AIR application.pdf', deflate=True, garbage=4)
