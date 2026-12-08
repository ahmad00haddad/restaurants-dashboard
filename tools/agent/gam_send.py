"""The Amman Municipality partners that passed every check (never contacted, published address, real fact, a close film).
Written by hand on 2026-12-08; Ahmad asked for these to be sent directly.
  python gam_send.py check   write the text on the draft rows and run the send gate (sends nothing)
  python gam_send.py send    send them one by one through agent.approve, with gaps
  python gam_send.py hold    note on every other draft why it was not sent"""
import sys
import time

import agent
import gam_drafts as g

SITE = "https://ahmadhaddad.lovable.app"
G = "https://www.behance.net/gallery/"
RAJAA, CLASSES, BARISTA, KINANA, EXCHANGE = (G + x for x in ("206048153/Rajaa-USAID", "248817069/-QRTA", "248490425/_", "179156911/_", "256801237/Erasmus-event"))
SIG_AR = ["أحمد حدّاد", "مخرج ومدير تصوير، FAII HOUSE", f"بعض أعمالي ومن عملت معهم: {SITE}"]
SIG_EN = ["Ahmad Haddad", "Director & Cinematographer, FAII HOUSE", f"Selected work: {SITE}"]
ME = "أنا أحمد حدّاد، مخرج ومدير تصوير من الأردن، "

M = {  # name prefix: (subject, greeting, fact, who I am, idea, film line, link, close)
    "Tamweelcom": (
        "قصة من عملاء تمويلكم", "السادة في تمويلكم المحترمين،",
        "تمويلكم من الأسماء المعروفة في التمويل الأصغر في الأردن، وخلف كل تمويل مشروع صغير وعائلة.",
        ME + "أصنع أفلاماً قصيرة عن الناس الذين يقفون خلف البرامج والمبادرات.",
        "يمكننا تصوير فيلم قصير يتابع صاحبة مشروع من عملائكم في يوم عملها، وتروي بصوتها ما تغيّر في بيتها بعد التمويل.",
        "من أقرب أعمالي لهذه الفكرة فيلم عن سيدة تصنع الكيك من بيتها، وكيف غيّر برنامج لريادة الأعمال مشروعها:", RAJAA,
        "يسعدني أن نتحدث عن الفكرة في لقاء قصير أونلاين. وإن لم يكن هذا وقته فلا بأس، وكل التوفيق لكم."),
    "البنك الوطني": (
        "قصص نجاح عملائكم", "السادة في البنك الوطني لتمويل المشاريع الصغيرة المحترمين،",
        "رأيت على موقعكم قسم قصص نجاح عملائكم، وهي قصص تستحق أن تُرى بصوت أصحابها.",
        ME + "أصنع أفلاماً قصيرة عن الناس الذين يقفون خلف البرامج والمبادرات.",
        "يمكننا تصوير فيلم قصير يتابع أحد أصحاب هذه القصص في مكان عمله، من أول خطوة إلى ما وصل إليه اليوم.",
        "من أقرب أعمالي لهذه الفكرة فيلم عن سيدة تصنع الكيك من بيتها، وكيف غيّر برنامج لريادة الأعمال مشروعها:", RAJAA,
        "إن رأيتم أن الفكرة تناسبكم، يسعدني أن نتحدث عنها في لقاء بسيط أونلاين. وإن لم يكن التوقيت مناسباً فلا بأس، ويعطيكم العافية."),
    "HAVA": (
        "The women of the SWEET project", "Dear Habibi Valtiberina team,",
        "Your SWEET project trains vulnerable Jordanian and refugee women so they can reach real jobs and an income of their own.",
        "I'm Ahmad Haddad, a director and cinematographer based in Jordan, and I make short films about the people behind programmes and initiatives.",
        "We could film a short documentary following one woman from the training room to her first work, telling in her own voice what changed at home.",
        "The closest film I have made follows a woman who bakes from her home, and how an entrepreneurship programme changed her work:", RAJAA,
        "I'd be glad to talk it through in a short online call. If the timing isn't right, no problem at all."),
    "الجمعية الملكية": (
        "برنامج المدارس الصحية", "السادة في الجمعية الملكية للتوعية الصحية المحترمين،",
        "قرأت عن تكريمكم 139 مدرسة من المحافظات لتطبيقها معايير برنامج المدارس الصحية.",
        ME + "وجزء كبير من عملي أفلام وثائقية قصيرة من داخل المدارس.",
        "يمكننا تصوير فيلم قصير من داخل إحدى هذه المدارس، يتابع طالباً ومعلمة ويُظهر كيف صارت الممارسة الصحية جزءاً من يومهم.",
        "من أقرب أعمالي لهذه الفكرة سلسلة قصيرة صوّرتها داخل حصص مدرسية في محافظات مختلفة:", CLASSES,
        "يسعدني أن أسمع رأيكم، ولو في لقاء بسيط أونلاين. وإن لم يكن هذا ما تحتاجونه الآن فلا بأس، وكل التوفيق لكم."),
    "متحف الأطفال": (
        "المتحف المتنقل في المحافظات", "السادة في متحف الأطفال الأردن المحترمين،",
        "قرأت عن تجديد الشراكة لبرنامج المتحف المتنقل، الذي ينقل تجربة التعلم التفاعلي من عمّان إلى المحافظات.",
        ME + "وجزء كبير من عملي أفلام وثائقية قصيرة من داخل المدارس.",
        "يمكننا تصوير فيلم قصير يرافق المتحف المتنقل في إحدى محطاته، ويتابع طفلاً من لحظة وصوله حتى يجرّب بيده.",
        "من أقرب أعمالي لهذه الفكرة سلسلة قصيرة صوّرتها داخل حصص مدرسية في محافظات مختلفة:", CLASSES,
        "الفكرة قابلة للتعديل بما يناسبكم، ويسعدني أن نتحدث عنها في لقاء قصير أونلاين. وإن لم يكن هذا وقته فلا بأس، وبالتوفيق لكم."),
    "Marouf": (
        "الناس خلف قهوة معروف", "السادة في معروف للقهوة المحترمين،",
        "قهوتكم حاضرة منذ عام 1978، واليوم تتوسعون من الأردن إلى السعودية.",
        ME + "وأصنع مع فريقي أفلاماً قصيرة للشركات عن الناس الذين يقفون خلف عملها.",
        "يمكننا تصوير فيلم قصير يتابع رحلة فنجان واحد من خلال أصحاب الخبرة عندكم، من التحميص حتى يد الزبون.",
        "من أقرب أعمالي لهذه الفكرة فيلم لشركة قهوة، تتحدث فيه أقسامها عن دور الباريستا في تجربة الزبون:", BARISTA,
        "يسعدني أن نتحدث عن الفكرة متى ناسبكم، ولو في لقاء قصير أونلاين. وإن لم يكن هذا وقته فلا بأس، وبالتوفيق لكم."),
    "Dream Way": (
        "Jordan as your guests see it", "Dear Dream Way team,",
        "You describe your travellers as honoured guests rather than tourists, and I liked that this is how you present Jordan.",
        "I'm Ahmad Haddad, a director and cinematographer based in Jordan.",
        "We could film a short piece following one of your guests and the local people who host them, so a traveller abroad can feel the visit before booking it.",
        "The closest film I have made is about tourism in the Bani Kinanah district of Irbid, its rural house museum and its waterfalls:", KINANA,
        "I'd be glad to talk it through in a short online call. If the timing isn't right, no problem at all."),
    "Luminus": (
        "من القاعة إلى التدريب", "السادة في كلية لومينوس الجامعية التقنية المحترمين،",
        "قرأت عن اتفاقيتكم مع مصنع الجيل الرابع للألبسة لتوفير التدريب والتشغيل لطلبة قسم الفنون التطبيقية.",
        ME + "أصنع أفلاماً قصيرة بأسلوب وثائقي يتحدث فيها الناس بأصواتهم.",
        "يمكننا تصوير فيلم قصير يتابع طالبة من القاعة إلى يومها الأول في التدريب، وتروي ما تغيّر عندها.",
        "من أقرب أعمالي لهذه الفكرة فيلم قصير من تبادل طلابي، يروي فيه الطلاب كيف غيّرتهم التجربة:", EXCHANGE,
        "إن رأيتم أن الفكرة تناسبكم، يسعدني أن نتحدث عنها في لقاء بسيط أونلاين. وإن لم يكن التوقيت مناسباً فلا بأس، ويعطيكم العافية."),
    "Run Jordan": (
        "أيلة نصف ماراثون البحر الأحمر", "السادة في الجمعية الأردنية للماراثونات المحترمين،",
        "رأيت إعلانكم فتح التسجيل لأيلة نصف ماراثون البحر الأحمر 2026.",
        ME + "أصنع أفلاماً قصيرة بأسلوب وثائقي من قلب الفعاليات.",
        "يمكننا تصوير فيلم قصير من يوم السباق يتابع عدّاءً ومتطوعاً من قبل الانطلاق حتى خط النهاية.",
        "من أقرب أعمالي لهذه الفكرة فيلم قصير صوّرته في فعالية شبابية ويرويه المشاركون أنفسهم:", EXCHANGE,
        "يسعدني أن نتحدث عن الفكرة في لقاء قصير أونلاين. وإن كان الوقت قد ضاق لهذه النسخة فلا بأس، وكل التوفيق لكم."),
}


def drafts():
    rows = g.messages(g.leads()) or []
    return [(m, next(k for k in M if m["leads"]["name"].startswith(k))) for m in rows
            if m["draft"] and any(m["leads"]["name"].startswith(k) for k in M)]


def check():
    ok = True
    found = drafts()
    for m, k in found:
        subject, hello, fact, who, idea, lead, link, close = M[k]
        sig = SIG_EN if hello.startswith("Dear") else SIG_AR
        nl = chr(10)
        body = (nl * 2).join([hello, fact, who, idea, lead + nl + link, close, nl.join(sig)])
        m.update(subject=subject, body=body)
        why = agent.gate(m, m["leads"])
        agent.db.patch("lead_messages", {"id": m["id"]}, {"subject": subject, "body": body, "review": "pending", "review_note": None})
        ok = ok and not why
        print(k, "→", agent.recipients(m["leads"]), "|", " · ".join(why) or "OK")
    print(len(found), "of", len(M), "found;", "all pass" if ok else "SOMETHING BLOCKED")


def send():
    todo = drafts()
    for i, (m, k) in enumerate(todo):
        if M[k][2] not in m["body"]:
            print(k, "skipped: the row does not hold the checked text")
            continue
        res = agent.approve(m["id"], None)
        agent.say(f"{res}\n{m['leads']['name']}")
        print(k, "→", res, flush=True)
        if i < len(todo) - 1:
            time.sleep(75)


def hold():
    n = 0
    for m in g.messages(g.leads()):
        if m["draft"] and m["review"] == "pending" and not any(m["leads"]["name"].startswith(k) for k in M):
            agent.db.patch("lead_messages", {"id": m["id"]}, {"review_note": "⏸ لم تُرسل 2026-12-08: لا معلومة متحقَّقة أو لا عمل مشابه كفاية. لا تعتمدها قبل تعديلها"})
            n += 1
    print("held", n)


if __name__ == "__main__":
    {"check": check, "send": send, "hold": hold}[sys.argv[1]]()
