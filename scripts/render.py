"""페이지 HTML 을 만든다. 틀은 templates/*.html (string.Template).

모양은 2026-10-25 화첩 C안(평면): 세로로 긴 흰 종이 한 장(.sheet)에 앱 아이콘 판을 원화처럼 건다.
3D(WebGL)는 쓰지 않는다(사용자 10-25 "C로 가자", A 전면 3D 와 B 허브만 3D 는 부담스럽다고 접음).
허브는 첫 화면 더미 그림 아래로 앱 판이 차례로 걸리고, 소개는 판 하나가 크게, 지원과 개인정보는 머리에 작은 판 하나.
"""
from __future__ import annotations

import json
import re
from string import Template

from sitelib import Site, app_store_url, esc, page_path

KIND_UI_KEY = {"about": "navAbout", "support": "navSupport", "privacy": "navPrivacy"}
GLOBE = (
    '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
    '<path d="M3 12h18M12 3c2.4 2.6 3.7 5.6 3.7 9s-1.3 6.4-3.7 9c-2.4-2.6-3.7-5.6-3.7-9S9.6 5.6 12 3z"/></svg>'
)
# 낱말표 앞의 k (파비콘과 같은 글자꼴). 색은 글자색을 따른다
MARK = ('<svg viewBox="0 0 32 32" aria-hidden="true"><g transform="translate(5.524 28) scale(0.03243 -0.03243)">'
        '<path d="M69 0V740H217V415V303H223L288 400L393 525H557L382 324L577 0H401L283 222L217 148V0Z"/></g></svg>')


def tpl(site: Site, name: str) -> Template:
    return Template((site.root / "templates" / name).read_text(encoding="utf-8"))


def text(site: Site, name: str) -> str:
    return (site.root / "templates" / name).read_text(encoding="utf-8")


HUB_ONLY, SUB_ONLY = "/*h*/", "/*s*/"


def css(site: Site, hub: bool = False) -> str:
    """style.css 한 벌. 줄머리 /*h*/ 는 허브에서만, /*s*/ 는 허브가 아닌 페이지에서만 쓰는 규칙이라
    맞지 않는 쪽에서는 뺀다(B안 무게 줄이기)."""
    keep, drop = (HUB_ONLY, SUB_ONLY) if hub else (SUB_ONLY, HUB_ONLY)
    lines = text(site, "style.css").split("\n")
    return "\n".join(line.removeprefix(keep) for line in lines if not line.startswith(drop))


def asset(slug: str, name: str) -> str:
    return f"/assets/{slug}/{name}"


def icon(site: Site, slug: str, big: bool = True) -> str:
    """판에 쓰는 아이콘. 큰 판은 640 이 있으면 그것을, 없으면 360."""
    if big and (site.root / "assets" / slug / "icon-640.webp").exists():
        return asset(slug, "icon-640.webp")
    return asset(slug, "icon-360.webp")


DEFAULT_LOOK = {"mode": "plain", "ink": "dark", "color": "#F5F5F7"}


def look(site: Site, slug: str) -> dict:
    return site.looks.get(slug) or DEFAULT_LOOK


def store_code(site: Site, slug: str, lang: str) -> str | None:
    """스토어 합성본이 있는 언어 폴더. 이 언어가 없으면 영어, 그다음 한국어."""
    for code in (lang, "en", "ko"):
        if (site.root / "assets" / slug / "store" / code / "01.webp").exists():
            return code
    return None


def store_images(site: Site, slug: str, lang: str, copy: dict, count: int) -> list[tuple[str, str]]:
    """(주소, 대체 문구) 목록. 스토어 합성본이 있으면 그것을, 없으면 원래 캡처를 쓴다.
    합성본의 대체 문구는 그 장의 스토어 문구다(합성본에 박힌 글자와 같다)."""
    code = store_code(site, slug, lang)
    if code:
        alts = look(site, slug).get("alts", {}).get(code, [])
        out = []
        for i in range(1, count + 1):
            if not (site.root / "assets" / slug / "store" / code / f"{i:02d}.webp").exists():
                break
            alt = alts[i - 1] if i - 1 < len(alts) else (shot_alt(site, copy, lang) if i == 1 else "")
            out.append((asset(slug, f"store/{code}/{i:02d}.webp"), alt))
        return out
    first = shot_path(site, slug, lang)
    out = [(first, shot_alt(site, copy, lang))]
    folder = first.rsplit("/", 1)[0]
    for i in range(2, count + 1):
        rel = f"{folder}/{i:02d}.webp"
        if (site.root / rel.lstrip("/")).exists():
            out.append((rel, ""))
    return out


def panorama(site: Site, slug: str, lang: str, copy: dict) -> str:
    """스토어 첫 세 장을 매트 위 원화처럼 건다. 첫 장만 바로 읽는다."""
    lazy = ' loading="lazy"'
    prints = "".join(
        f'<figure class="print"><img src="{src}" alt="{esc(alt)}"{lazy if i else ""}>'
        f'<span class="lab" aria-hidden="true">Pl. {i + 1:02d}</span></figure>'
        for i, (src, alt) in enumerate(store_images(site, slug, lang, copy, 3))
    )
    return f'<section class="pano">{prints}</section>'


def shot_path(site: Site, slug: str, lang: str, index: int = 1) -> str:
    name = f"{index:02d}.webp"
    for code in (lang, "en", "ko"):
        if (site.root / "assets" / slug / "shots" / code / name).exists():
            return asset(slug, f"shots/{code}/{name}")
    raise FileNotFoundError(f"no screenshot {name} for {slug}")


def fill(value: str, **values: str) -> str:
    for key, v in values.items():
        value = value.replace("{" + key + "}", v)
    return value


def items(values: list[str]) -> str:
    return "".join(f"<li>{esc(v)}</li>" for v in values)


def paragraphs(values: list[str], cls: str = "") -> str:
    attr = f' class="{cls}"' if cls else ""
    return "".join(f"<p{attr}>{esc(v)}</p>" for v in values)


def shot_alt(site: Site, copy: dict, lang: str) -> str:
    return copy.get("hero", {}).get("shotAlt") or f'{copy["name"]} {site.ui[lang]["screenshot"]}'


def alternates(site: Site, slug: str | None, kind: str) -> str:
    langs = site.page_langs(slug)
    tags = [
        f'<link rel="alternate" hreflang="{esc(site.lang(code)["hreflang"])}" '
        f'href="{site.base_url}{page_path(code, slug, kind)}">'
        for code in langs
    ]
    default = "en" if "en" in langs else langs[0]
    tags.append(f'<link rel="alternate" hreflang="x-default" href="{site.base_url}{page_path(default, slug, kind)}">')
    return "\n".join(tags)


def lang_links(site: Site, lang: str, slug: str | None, kind: str) -> str:
    available = site.page_langs(slug)
    entries = []
    for option in site.langs:
        code = option["code"]
        target = page_path(code, slug, kind) if code in available else page_path(code)
        current = ' aria-current="true"' if code == lang else ""
        entries.append(
            f'<li><a href="{target}" lang="{esc(option["htmlLang"])}" '
            f'hreflang="{esc(option["hreflang"])}"{current}>{esc(option["label"])}</a></li>'
        )
    return "".join(entries)


def lang_menu(site: Site, lang: str, slug: str | None, kind: str) -> str:
    label = esc(site.ui[lang]["language"])
    return (
        f'<details class="lang"><summary aria-label="{label}">{GLOBE}'
        f'<span>{esc(site.lang(lang)["label"])}</span></summary>'
        f'<ul aria-label="{label}">{lang_links(site, lang, slug, kind)}</ul></details>'
    )


def released(app: dict) -> bool:
    """출시된 앱인가. 아직 나오지 않은 앱은 App Store 링크를 걸지 않는다."""
    return not app.get("unreleased")


def release_order(apps: list[dict]) -> list[dict]:
    """출시 순서(2026-11-25 사용자). site.json 의 firstRelease(App Store 첫 출시일) 순, 같은 날이면 site.json 순서.
    firstRelease 가 없는 앱(막 출시로 바꾼 앱)은 맨 뒤 번호를 받는다."""
    return sorted(apps, key=lambda a: a.get("firstRelease") or "9999")


def listed(site: Site, lang: str) -> list[dict]:
    """허브에 원화로 거는 앱(출시됐고 이 언어 문구가 있는 앱). 출시 순서이고 번호(No. 01 / 13)와 첫 화면 피라미드도 이 순서다."""
    return release_order([a for a in site.apps if released(a) and site.app_copy(a["slug"], lang)])


def quiet_apps(site: Site) -> list[dict]:
    """출시 전 앱 가운데 아이콘이 있는 것. 이름, 링크, 설명 없이 흐린 아이콘으로만 둔다."""
    return [a for a in site.apps if not released(a) and (site.root / "assets" / a["slug"] / "icon-180.webp").exists()]


def number(site: Site, lang: str, slug: str) -> tuple[str, str] | None:
    """허브 화첩의 번호(No. 03 / 08). 출시 전 앱은 번호가 없다."""
    slugs = [a["slug"] for a in listed(site, lang)]
    if slug not in slugs:
        return None
    return f"{slugs.index(slug) + 1:02d}", f"{len(slugs):02d}"


def store_button(site: Site, lang: str, app: dict, small: bool = False) -> str:
    if not released(app):
        return ""
    cls = "btn btn-s" if small else "btn"
    # 10-25 W: 허브와 같은 한 문구. 앱 이름은 접근 이름(storeLabel)에
    label = fill(site.ui[lang]["storeLabel"], name=site.app_copy(app["slug"], lang)["name"])
    return f'<a class="{cls}" href="{app_store_url(app["appStoreId"])}" aria-label="{esc(label)}">App Store ↗</a>'


def hub_footer(site: Site, lang: str) -> str:
    ui = site.ui[lang]
    email = site.config["contact"]
    privacy = "".join(
        f'<li><a href="{page_path(lang, app["slug"], "privacy")}">{esc(site.app_copy(app["slug"], lang)["name"])}</a></li>'
        for app in release_order(site.apps) if released(app) and site.has_pages(app["slug"], lang)
    )
    # 10-25 사용자: 앱마다 한 줄씩 세로로 쌓이면 앱이 늘수록 길어진다 → 맨 아래 한 줄 전체를 쓰고 옆으로 흘려 접는다
    # 10-25 M: 머리띠 메뉴와 같은 언어 8개를 바닥에 한 번 더 두지 않는다
    privacy_block = f'<div class="fpv"><h2>{esc(ui["navPrivacy"])}</h2><ul class="flow">{privacy}</ul></div>' if privacy else ""
    return (
        '<footer class="foot">'
        f'<div><a class="wm" href="{page_path(lang)}">{MARK}<span>kvndh</span></a></div>'
        f'<div><h2>{esc(ui["contactTitle"])}</h2><ul><li><a href="mailto:{email}">{email}</a></li></ul></div>'
        f"{privacy_block}"
        '<p class="copy">© kvndh</p>'
        "</footer>"
    )


def app_footer(site: Site, lang: str, slug: str) -> str:
    ui = site.ui[lang]
    email = site.config["contact"]
    name = site.app_copy(slug, lang)["name"]
    return (
        '<footer class="foot foot-s">'
        f'<a class="wm" href="{page_path(lang)}">{MARK}<span>kvndh</span></a>'
        f'<p>{esc(ui["contactTitle"])} <a href="mailto:{email}">{email}</a>'
        f'<span aria-hidden="true">  /  </span><a href="{page_path(lang, slug, "privacy")}">{esc(name)} {esc(ui["navPrivacy"])}</a></p>'
        '<p class="copy">© kvndh</p>'
        "</footer>"
    )


def canvas_json(data: dict) -> str:
    """판 데이터. 문구가 스크립트를 닫지 못하게 </ 를 바꾼다."""
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/json" id="canvas-data">{body}</script>'


def now_pill(label: str = "", on: bool = False) -> str:
    """오른쪽 위 번호 점. 버밀리언은 이 점 한 자리만 쓴다."""
    return f'<p class="now" data-on="{1 if on else 0}" aria-hidden="true"><i></i><b>{esc(label)}</b></p>'


def wordmark(lang: str) -> str:
    return f'<a class="wm" href="{page_path(lang)}">{MARK}<span>kvndh</span></a>'


def app_bar(site: Site, lang: str, slug: str, current: str) -> str:
    """2026-11-25 제안서 3: 종이 밖 윗줄(kvndh, 언어)과 앱 띠를 한 줄로. kvndh / 앱 이름 | 탭 | App Store | 언어.
    눌리지 않던 번호 알약은 앱 쪽에서 뺀다(번호는 아이콘 틀 위 No. 한 곳)."""
    ui, app, copy = site.ui[lang], site.app(slug), site.app_copy(slug, lang)
    tabs = []
    for kind in ("about", "support", "privacy"):
        mark = ' aria-current="page"' if kind == current else ""
        tabs.append(f'<li><a href="{page_path(lang, slug, kind)}"{mark}>{esc(ui[KIND_UI_KEY[kind]])}</a></li>')
    return tpl(site, "app_bar.html").substitute(
        name=esc(copy["name"]),
        about=page_path(lang, slug),
        icon=asset(slug, "icon-180.webp"),
        tabs="".join(tabs),
        store_btn=store_button(site, lang, app, small=True),
        wm=wordmark(lang),
        lang_menu=lang_menu(site, lang, slug, current),
    )


def hub_bar(site: Site, lang: str) -> str:
    """허브의 머리띠: kvndh | 지금 보는 앱 번호 | 언어. 번호 점(버밀리언)은 여기 한 자리."""
    return (f'<nav class="ab ab-hub" aria-label="kvndh">{wordmark(lang)}<span class="grow" aria-hidden="true"></span>'
            f'{now_pill()}{lang_menu(site, lang, None, "about")}</nav>')


def page(site: Site, *, lang: str, slug: str | None, kind: str, title: str, description: str,
         content: str, footer: str, body_class: str, bar: str = "", after: str = "",
         extra_head: str = "", og_image: str = "/assets/og.jpg", hub: bool = False) -> str:
    """hub=True 면 허브 전용 CSS 규칙(/*h*/)을 싣는다."""
    option = site.lang(lang)
    return tpl(site, "base.html").substitute(
        body_class=body_class,
        html_lang=esc(option["htmlLang"]),
        title=esc(title),
        description=esc(description),
        canonical=site.base_url + page_path(lang, slug, kind),
        alternates=alternates(site, slug, kind),
        og_image=site.base_url + og_image,
        og_locale=esc(option["ogLocale"]),
        extra_head=extra_head,
        css=css(site, hub=hub),
        skip_label=esc(site.ui[lang]["skip"]),
        app_bar=bar,
        content=content,
        footer=footer,
        after=after,
        page_js=text(site, "page.js"),
    )


def bullets_of(copy: dict, count: int = 4) -> list[str]:
    out: list[str] = []
    for section in copy.get("sections", []):
        out += section.get("bullets", [])
    return out[:count]


def render_hub(site: Site, lang: str) -> str:
    ui = site.ui[lang]
    apps, quiet = listed(site, lang), quiet_apps(site)
    total = f"{len(apps):02d}"
    plates, pieces = [], []
    for i, app in enumerate(apps):
        slug = app["slug"]
        copy = site.app_copy(slug, lang)
        linked = site.has_pages(slug, lang)
        no = f"{i + 1:02d}"
        store = app_store_url(app["appStoreId"])
        store_label = fill(ui["storeLabel"], name=copy["name"])
        plates.append({
            "icon": icon(site, slug), "big": icon(site, slug), "name": copy["name"], "no": no,
            "sub": copy["subtitle"], "hook": copy["summary"], "bullets": bullets_of(copy),
            "store": store, "storeLabel": store_label,
            "href": page_path(lang, slug) if linked else None,
            "support": page_path(lang, slug, "support") if linked else None,
        })
        pieces.append(tpl(site, "piece.html").substitute(
            slug=esc(slug), no=no, total=total, i=i,
            view_label=esc(fill(ui["viewLargeLabel"], name=copy["name"])),
            icon=icon(site, slug), name=esc(copy["name"]),   # 10-25 N: 이름은 글자로, 링크는 '자세히 보기' 하나
            subtitle=esc(copy["subtitle"]), summary=esc(copy["summary"]),
            store=store, store_label=esc(store_label),
            more=f'<a class="lnk" href="{page_path(lang, slug)}">{esc(ui["learnMore"])}</a>' if linked else "",
        ))
    slots = []
    for j, app in enumerate(quiet, len(apps)):
        plates.append({"icon": asset(app["slug"], "icon-360.webp"), "soon": True})
        slots.append(f'<span class="qslot"><img src="{asset(app["slug"], "icon-180.webp")}" alt="" '
                     'width="64" height="64" loading="lazy"></span>')
    quiet_html = f'<section class="quiet" aria-hidden="true">{"".join(slots)}</section>' if slots else ""
    # 첫 화면 더미: 출시 순서 세 줄 대각선(2026-11-25 사용자, 피라미드를 바꿈). 출시 순서 번호를 위에서 아래로 세 칸씩
    # 채운 뒤 다음 열로 넘어간다(1,2,3 이 첫 열, 4,5,6 이 둘째 열). 둘째 줄은 아이콘 한 칸, 셋째 줄은 두 칸 앞을 비워
    # 1-2-3, 4-5-6 이 오른쪽 아래로 내려가는 대각선이 된다.
    #   [1][4][7][10][13]
    #   [ ][2][5][8][11]
    #   [ ][ ][3][6][9][12]
    # 새로 출시된 앱은 같은 규칙으로 뒤에 붙는다. 출시 전 앱은 넣지 않는다. 순서는 listed() 의 출시 순서(작품 번호와 같다)
    # 10-25 O: 더미 아이콘은 그 앱 판(#slug)으로 가는 링크
    fan_imgs = [
        f'<a href="#{esc(a["slug"])}"><img src="{asset(a["slug"], "icon-180.webp")}" '
        f'alt="{esc(site.app_copy(a["slug"], lang)["name"])}" width="72" height="72"></a>'
        for a in apps
    ]
    gap = '<i class="sp" aria-hidden="true"></i>'
    lines = [fan_imgs[r::3] for r in range(min(3, len(fan_imgs)))]
    rows = ['<span class="row">' + gap * r + "".join(line) + "</span>" for r, line in enumerate(lines)]
    cols = max((r + len(line) for r, line in enumerate(lines)), default=1)
    # 10-25 L: 아이콘 = min(72px(폰 54px), 칸 폭을 가장 긴 줄의 칸 수(빈칸 포함)로 나눈 크기)(style.css .fan).
    # 폰 폭에서도 줄이 꺾이거나 가로로 밀리지 않고 아이콘이 줄어든다
    content = tpl(site, "hub.html").substitute(
        title=esc(ui["hubMetaTitle"]), rows=len(rows), cols=cols,
        fan="".join(rows), pieces="\n".join(pieces), quiet=quiet_html)
    data = {"page": "hub", "plates": plates,
            "ui": {"total": total, "more": ui["learnMore"], "support": ui["navSupport"]}}
    viewer = tpl(site, "viewer.html").substitute(
        label=esc(ui["viewLarge"]), close=esc(ui["close"]))
    after = f"{viewer}\n{canvas_json(data)}\n<script>{text(site, 'hub.js')}</script>"
    names = ", ".join(site.app_copy(a["slug"], lang)["name"] for a in apps)
    return page(site, lang=lang, slug=None, kind="about", title=ui["hubMetaTitle"], description=names,
                content=content, footer=hub_footer(site, lang), body_class="hub", bar=hub_bar(site, lang),
                after=after, hub=True)


def still_plate(site: Site, slug: str, size: str) -> str:
    """CSS 만으로 그린 두께 있는 정지 판(B안). l 은 소개 첫 화면, s 는 지원과 개인정보 머리."""
    if size == "l":
        big = (site.root / "assets" / slug / "icon-640.webp").exists()
        srcset = (f' srcset="{asset(slug, "icon-360.webp")} 360w, {asset(slug, "icon-640.webp")} 640w"'
                  ' sizes="(max-width:720px) 132px, 240px"') if big else ""
        return (f'<div class="plate plate-l"><img class="ic-l" src="{asset(slug, "icon-360.webp")}"{srcset} alt="" '
                'width="360" height="360" fetchpriority="high"></div>')
    return (f'<span class="plate plate-s"><img src="{asset(slug, "icon-180.webp")}" alt="" '
            'width="76" height="76"></span>')


def number_label(site: Site, lang: str, slug: str) -> str:
    n = number(site, lang, slug)
    return f"No. {n[0]} / {n[1]}" if n else ""


def glyph(site: Site, slug: str, name: str) -> str:
    """붓 그림. assets/<app>/glyphs/<name>.svg 가 있으면 인라인(강조색을 따른다), 없으면 CSS 도형."""
    path = site.root / "assets" / slug / "glyphs" / f"{name}.svg"
    if not path.exists():
        return f'<span class="g g-{esc(name)}"></span>'
    svg = path.read_text(encoding="utf-8").strip()
    svg = re.sub(r"<\?xml[^>]*>\s*", "", svg)
    svg = re.sub(r'\s(?:role|aria-label)="[^"]*"', "", svg)
    svg = svg.replace("<svg ", '<svg aria-hidden="true" focusable="false" ', 1)
    return f'<span class="g-svg">{svg}</span>'


def crop_units(value: str) -> str:
    """"-57px" -> "-57". style.css 가 화면 폭에 맞는 단위(--u)를 곱한다."""
    return re.sub(r"px$", "", value)


def render_visual(site: Site, lang: str, slug: str, visual: dict) -> str:
    kind = visual["type"]
    if kind == "crop":
        offsets = []
        if visual.get("focus"):
            offsets.append(f'--cy:{esc(crop_units(visual["focus"]))}')
        if visual.get("focusX"):
            offsets.append(f'--cx:{esc(crop_units(visual["focusX"]))}')
        if visual.get("focusW"):
            offsets.append(f'--cw:{esc(crop_units(visual["focusW"]))}')
        focus = f' style="{";".join(offsets)}"' if offsets else ""
        return (
            f'<figure class="feat-vis crop"{focus}><img src="{shot_path(site, slug, lang, visual.get("shot", 1))}" '
            f'alt="{esc(visual["alt"])}" loading="lazy"><figcaption>{esc(visual["caption"])}</figcaption></figure>'
        )
    if kind == "kit":
        tools = "".join(
            ('<li class="on">' if tool.get("on") else "<li>")
            + (glyph(site, slug, tool["glyph"]) if tool.get("glyph") else "")
            + f'<b>{esc(tool["name"])}</b><small>{esc(tool["desc"])}</small></li>'
            for tool in visual["items"]
        )
        rows = "".join(
            f'<div class="kit-r"><p>{esc(row["label"])}<b>{esc(row["value"])}</b></p>{meter(row)}</div>'
            for row in visual.get("rows", [])
        )
        plain = "" if any(tool.get("glyph") for tool in visual["items"]) else " kit-b--plain"
        return (
            f'<div class="feat-vis kit" role="img" aria-label="{esc(visual["label"])}">'
            f'<ul class="kit-b{plain}">{tools}</ul>{rows}</div>'
        )
    raise ValueError(f"unknown feature visual: {kind}")


def meter(row: dict) -> str:
    if row.get("meter") == "ticks":
        on = ' class="on"'
        marks = "".join(
            f'<i style="--i:{i}"{on if i == row.get("on") else ""}></i>' for i in range(1, row["count"] + 1)
        )
        return f'<div class="ticks">{marks}</div>'
    if row.get("meter") == "cells":
        # 칸은 크기 단계가 아니라 시간 조각이라 폭과 높이를 똑같이 둔다. 앱 화면과 같은 세 가지 상태.
        now = row.get("on", 0)
        marks = "".join(
            f'<i class="{"past" if i < now else "on" if i == now else "rest"}"></i>'
            for i in range(1, row["count"] + 1)
        )
        return f'<div class="cells">{marks}</div>'
    if row.get("meter") == "levels":
        return '<div class="lv">' + "".join(f'<i style="--i:{i}"></i>' for i in range(1, row["count"] + 1)) + "</div>"
    return ""


def card_extra(visual: dict | None) -> tuple[str, bool]:
    """카드 안 장식. (html, 불릿 대신 쓰는지)"""
    if not visual:
        return "", False
    if visual["type"] == "play":
        return f'<div class="play" aria-hidden="true"><b></b><i></i><span>{esc(visual["label"])}</span></div>', False
    if visual["type"] == "chips":
        return f'<ul class="chips">{items(visual["items"])}</ul>', True
    raise ValueError(f"unknown card visual: {visual['type']}")


def render_sections(site: Site, lang: str, slug: str, sections: list[dict]) -> str:
    out, cards, feature_count = [], [], 0

    def flush_cards() -> None:
        if cards:
            out.append('<section class="duo">' + "".join(cards) + "</section>")
            cards.clear()

    for number, section in enumerate(sections, 1):
        kick = f'<p class="kick">{number:02d}</p>'
        heading = f'<h2>{esc(section["title"])}</h2>'
        body = paragraphs(section["body"], "body")
        bullets = f'<ul class="pts">{items(section["bullets"])}</ul>' if section.get("bullets") else ""
        if section["layout"] == "card":
            extra, replaces = card_extra(section.get("visual"))
            tail = extra if replaces else extra + bullets
            cards.append(f'<div class="card">{kick}{heading}{body}{tail}</div>')
            continue
        flush_cards()
        feature_count += 1
        reverse = " feat-rev" if feature_count % 2 == 0 else ""
        out.append(
            f'<section class="feat{reverse}">{render_visual(site, lang, slug, section["visual"])}'
            f"<div>{kick}{heading}{body}{bullets}</div></section>"
        )
    flush_cards()
    return "\n".join(out)


def render_pro(site: Site, lang: str, pro: dict | None) -> str:
    """Pro 는 고급 기능으로만 소개한다. 가격이나 구매 방식은 적지 않는다."""
    if not pro:
        return ""
    return tpl(site, "pro.html").substitute(
        kick=esc(pro["kick"]),
        title=esc(pro["title"]).replace("\n", "<br>"),
        items=items(pro["items"]),
    )


def partner_blocks(copy: dict) -> tuple[str, str]:
    """제휴 링크(2026-10-25 쿠팡 파트너스, 지금은 spectable ko). 대가성 문구는 쪽의 첫 부분에(쿠팡 가이드), 링크는 도움 칸 앞에.
    rel=sponsored 로 광고 링크임을 밝힌다. 라벨에 '최저가' 같은 말을 쓰지 않는다."""
    pt = copy.get("partners")
    if not pt:
        return "", ""
    notice = f'<p class="pnotice">{esc(pt["notice"])}</p>\n'
    items = "".join(
        f'<li><span>{esc(x["name"])}</span><a class="lnk" href="{esc(x["url"])}" rel="sponsored noopener" '
        f'aria-label="{esc(x["name"])} {esc(pt["linkLabel"])}">{esc(pt["linkLabel"])} ↗</a></li>'
        for x in pt["links"])
    block = f'<section class="partners"><h2>{esc(pt["title"])}</h2><ul>{items}</ul></section>\n'
    return notice, block


def render_app(site: Site, lang: str, slug: str) -> str:
    ui, app, copy = site.ui[lang], site.app(slug), site.app_copy(slug, lang)
    email = site.config["contact"]
    label = number_label(site, lang, slug)
    notice, partners = partner_blocks(copy)
    content = tpl(site, "app.html").substitute(
        notice=notice,
        partners=partners,
        plate=still_plate(site, slug, "l"),
        lab=f'<span class="lab">{label}</span>' if label else "",
        name=esc(copy["name"]),
        subtitle=esc(copy["subtitle"]),
        hook=esc(copy["hero"]["hook"]),
        store_btn=store_button(site, lang, app),
        meta=f'<span class="meta">{esc(copy["hero"]["meta"])}</span>' if copy["hero"].get("meta") else "",
        pano=panorama(site, slug, lang, copy),
        sections=render_sections(site, lang, slug, copy["sections"]),
        pro=render_pro(site, lang, copy.get("pro")),
        help_title=esc(ui["navSupport"]),
        help_body=esc(ui["helpBody"]),
        support=page_path(lang, slug, "support"),
        support_label=esc(ui["supportPage"]),
        email=email,
    )
    return page(site, lang=lang, slug=slug, kind="about",
                title=f'{copy["name"]}: {copy["subtitle"]}', description=copy["summary"],
                content=content, footer=app_footer(site, lang, slug), body_class="app",
                bar=app_bar(site, lang, slug, "about"),
                # ASC 레코드가 없는 출시 전 앱(2026-09-26 Readride)은 스마트 배너를 달지 않는다
                extra_head=(f'<meta name="apple-itunes-app" content="app-id={app["appStoreId"]}">'
                            if app.get("appStoreId") else ""),
                og_image=asset(slug, "og.jpg"))


def render_support(site: Site, lang: str, slug: str) -> str:
    ui, copy = site.ui[lang], site.app_copy(slug, lang)
    # 10-25 AD: 답마다 주소 #q1 부터 #qN(page.js 가 그 주소로 오면 답을 연다)
    faq = "".join(f'<details id="q{i}"><summary>{esc(f["q"])}</summary>{paragraphs(f["a"])}</details>'
                  for i, f in enumerate(copy["faq"], 1))
    content = tpl(site, "support.html").substitute(
        plate=still_plate(site, slug, "s"),
        name=esc(copy["name"]),
        kind=number_label(site, lang, slug),
        title=esc(ui["faqTitle"]),
        faq=faq,
        contact_title=esc(ui["contactTitle"]),
        contact_body=esc(ui["contactBody"]),
        email=site.config["contact"],
    )
    return page(site, lang=lang, slug=slug, kind="support", title=f'{copy["name"]} {ui["navSupport"]}',
                description=copy["summary"], content=content, footer=app_footer(site, lang, slug),
                body_class="page-doc", bar=app_bar(site, lang, slug, "support"),
                og_image=asset(slug, "og.jpg"))


def privacy_section(number: int, section: dict) -> str:
    html = f'<section id="p{number}"><h2><span>{number:02d}</span>{esc(section["title"])}</h2>'
    html += paragraphs(section["paragraphs"])
    if section.get("bullets"):
        html += f'<ul>{items(section["bullets"])}</ul>'
    if section.get("pairs"):
        rows = []
        for pair in section["pairs"]:
            value = esc(pair["value"])
            if "@" in pair["value"]:
                value = f'<a href="mailto:{value}">{value}</a>'
            rows.append(f'<dt>{esc(pair["label"])}</dt><dd>{value}</dd>')
        html += f'<dl>{"".join(rows)}</dl>'
    return html + "</section>"


def render_privacy(site: Site, lang: str, slug: str) -> str:
    ui, copy = site.ui[lang], site.app_copy(slug, lang)
    policy = copy["privacy"]
    toc = "".join(f'<li><a href="#p{i}">{esc(s["title"])}</a></li>' for i, s in enumerate(policy["sections"], 1))
    body = "".join(privacy_section(i, s) for i, s in enumerate(policy["sections"], 1))
    date = esc(policy["effectiveDate"])
    content = tpl(site, "privacy.html").substitute(
        toc_label=esc(ui["toc"]),
        toc=toc,
        plate=still_plate(site, slug, "s"),
        name=esc(copy["name"]),
        kind=number_label(site, lang, slug),
        title=esc(ui["navPrivacy"]),
        effective_label=esc(ui["effectiveDate"]),
        date=date,
        summary_label=esc(ui["summaryLabel"]),
        summary=esc(policy["summary"]),
        intro=paragraphs(policy["intro"]),
        body=body,
        end=fill(esc(ui["effectiveFrom"]), date=date),
    )
    return page(site, lang=lang, slug=slug, kind="privacy", title=policy["title"], description=policy["summary"],
                content=content, footer=app_footer(site, lang, slug), body_class="page-doc",
                bar=app_bar(site, lang, slug, "privacy"),
                og_image=asset(slug, "og.jpg"))


def language_items(site: Site) -> str:
    return "".join(
        f'<li><a href="{page_path(option["code"])}" lang="{esc(option["htmlLang"])}">{esc(option["label"])}</a></li>'
        for option in site.langs
    )


def render_root(site: Site) -> str:
    return tpl(site, "root.html").substitute(
        base=site.base_url, langs_json=json.dumps(site.lang_codes()), css=css(site), items=language_items(site),
        mark=MARK,
    )


def render_404(site: Site) -> str:
    # 10-25 F: 언어마다 안내문을 쌓아 360폭 첫 화면에 언어 링크가 하나도 없었다 → 404 와 언어 목록만
    return tpl(site, "404.html").substitute(css=css(site), items=language_items(site), mark=MARK)


def render_sitemap(site: Site, paths: list[str]) -> str:
    urls = "".join(f"<url><loc>{site.base_url}{p}</loc></url>" for p in paths if p.endswith("/"))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'
    )
