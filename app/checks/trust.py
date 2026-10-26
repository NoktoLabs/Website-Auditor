"""
checks/trust.py — trust & conversion: can a visitor CONTACT and BELIEVE this business?

This category is Nokto's secret weapon. Generic SEO tools don't check it,
but for a Guntur boutique or a Hyderabad builder, "no WhatsApp button" loses more
money than a slow LCP. These findings make the best sales hooks in the report.
"""

import re

from app.checks.base import PageContext, check, result
from app.models import Category, Status

PASS, WARN, FAIL, INFO = Status.PASS, Status.WARN, Status.FAIL, Status.INFO
TRUST = Category.TRUST

# Indian mobiles (+91 optional, starts 6-9, 10 digits, allows spaces/dashes)
# plus landlines like 040-2345 6789. Deliberately loose: false negatives are worse here.
PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b|\b0\d{2,4}[\s-]\d{6,8}\b")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]{2,}")
SOCIAL_DOMAINS = ("instagram.com", "facebook.com", "linkedin.com", "youtube.com",
                  "x.com", "twitter.com")
COPYRIGHT_RE = re.compile(r"(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})", re.I)


@check("trust.https", TRUST, "Secure connection (HTTPS)", weight=3)
def https(ctx: PageContext):
    if ctx.snapshot.final_url.startswith("https://"):
        return result(PASS, "Site loads over HTTPS.")
    return result(FAIL, "Site is not on HTTPS — Chrome shows 'Not secure' next to the address.",
                  "Install a free SSL certificate (Let's Encrypt / Cloudflare) and redirect http to https.")


@check("trust.phone", TRUST, "Phone number visible", weight=2)
def phone(ctx: PageContext):
    tel_links = [h for h in ctx.all_hrefs if h.lower().startswith("tel:")]
    if tel_links:
        return result(PASS, "Click-to-call phone link present.", value=tel_links[0])
    m = PHONE_RE.search(ctx.text)
    if m:
        return result(WARN, f"Phone number shown ({m.group(0)}) but not clickable.",
                      "Wrap it in a tel: link so mobile visitors can call in one tap.", m.group(0))
    return result(FAIL, "No phone number found on the page.",
                  "Show a phone number in the header and footer, as a tap-to-call link.")


@check("trust.whatsapp", TRUST, "WhatsApp contact", weight=2)
def whatsapp(ctx: PageContext):
    wa = [h for h in ctx.all_hrefs if "wa.me" in h or "whatsapp.com" in h]
    if wa:
        return result(PASS, "WhatsApp chat link present.", value=wa[0])
    return result(FAIL, "No WhatsApp link. In India, most customers prefer WhatsApp over forms.",
                  "Add a floating WhatsApp button (https://wa.me/91XXXXXXXXXX) with a pre-filled message.")


@check("trust.email", TRUST, "Email visible", weight=1)
def email(ctx: PageContext):
    mailto = [h for h in ctx.all_hrefs if h.lower().startswith("mailto:")]
    if mailto:
        return result(PASS, "Email link present.", value=mailto[0])
    m = EMAIL_RE.search(ctx.text)
    if m and not m.group(0).lower().endswith((".png", ".jpg", ".webp")):
        return result(PASS, f"Email shown: {m.group(0)}.", value=m.group(0))
    return result(WARN, "No email address found.", "Add a business email (ideally @yourdomain).")


@check("trust.location", TRUST, "Address / map", weight=1)
def location(ctx: PageContext):
    has_map = any("google.com/maps" in (f.get("src") or "") or "maps.google" in (f.get("src") or "")
                  for f in ctx.soup.find_all("iframe"))
    has_maps_link = any("maps.app.goo.gl" in h or "google.com/maps" in h or "goo.gl/maps" in h
                        for h in ctx.all_hrefs)
    has_pin = bool(re.search(r"\b\d{6}\b", ctx.text)) and bool(
        re.search(r"\b(road|street|nagar|colony|hyderabad|guntur|vijayawada|plot|floor|"
                  r"andhra pradesh|telangana)\b", ctx.text, re.I)
    )
    if has_map or has_maps_link:
        return result(PASS, "Google Maps location linked or embedded.")
    if has_pin:
        return result(WARN, "Address text found but no map.",
                      "Embed Google Maps or link to your Google Business Profile.")
    return result(FAIL, "No address or map found.",
                  "Show your address with a Google Maps link — it builds trust and helps local SEO.")


@check("trust.social", TRUST, "Social media links", weight=1)
def social(ctx: PageContext):
    found = sorted({d.split(".")[0] for h in ctx.all_hrefs for d in SOCIAL_DOMAINS if d in h})
    if found:
        return result(PASS, f"Links to {', '.join(found)}.", value=found)
    return result(WARN, "No social media links.",
                  "Link your Instagram / Facebook — visitors check them to see you're active.")


@check("trust.testimonials", TRUST, "Reviews / testimonials", weight=2)
def testimonials(ctx: PageContext):
    # EVAL FIX (found on nokto.in): the old pattern matched the bare word "review", so
    # "We review your current site" counted as social proof. A bare verb/noun is not
    # evidence. We now need a strong signal: an explicit section phrase, a star/score
    # rating, or Review/AggregateRating structured data.
    strong = re.search(
        r"\btestimonials?\b|what (our )?(clients|customers|people) (say|said)|"
        r"(customer|client|google) reviews\b|client stories|kind words|"
        r"★{3,}|\b[3-5](\.\d)?\s*(/\s*5|out of 5|stars?)\b|\brated [3-5](\.\d)?\b",
        ctx.text, re.I,
    )
    if strong:
        return result(PASS, f"Social proof detected ('{strong.group(0)}').", value=strong.group(0))
    if '"aggregaterating"' in ctx.snapshot.html.lower() or '"@type":"review"' in ctx.snapshot.html.lower().replace(" ", ""):
        return result(PASS, "Review / rating structured data found.")
    if re.search(r"\bcase stud(y|ies)\b", ctx.text, re.I):
        return result(WARN, "Case studies shown, but no client quotes or ratings.",
                      "Add 2-3 short quotes with the client's name and business under each case study.")
    return result(WARN, "No reviews or testimonials found.",
                  "Add 3-5 real customer reviews (or embed your Google reviews) near the top.")


@check("trust.copyright_year", TRUST, "Site looks maintained", weight=1)
def copyright_year(ctx: PageContext):
    years = [int(y) for y in COPYRIGHT_RE.findall(ctx.text)]
    if not years:
        return result(INFO, "No copyright year found.")
    year, current = max(years), ctx.now.year
    if year >= current - 1:
        return result(PASS, f"Copyright year {year} — looks maintained.", value=year)
    return result(WARN, f"Footer says © {year}. Visitors read that as 'this business may be closed'.",
                  "Update the footer year (or make it automatic).", year)
