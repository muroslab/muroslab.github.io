#!/usr/bin/env python3
"""Muros Lab. 홈페이지 빌드 스크립트.

content/ 와 site.yml 의 내용을 templates/ 의 틀에 넣어 _site/ 폴더에 완성된 HTML 을 만듭니다.

    pip install -r requirements.txt
    python build.py            # _site/ 에 사이트 생성
    python build.py --serve    # 생성 후 http://localhost:8000 에서 미리보기
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import os
import html
import re
import shutil
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageChops, ImageOps
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
OUT = ROOT / "_site"

NEWS_CATEGORIES = ["Publication", "People", "Project", "Award", "Patent", "Event"]


class ContentError(Exception):
    """내용 파일의 형식이 맞지 않을 때."""


def fail(path: Path, lineno: int | None, message: str):
    where = f"{path.relative_to(ROOT)}" + (f" {lineno}번째 줄" if lineno else "")
    raise ContentError(f"{where}: {message}")


# ----------------------------------------------------------------------------
# 글자 꾸미기: **굵게**, [글자](주소), \< 같은 이스케이프
# ----------------------------------------------------------------------------
_ESC = re.compile(r"\\([\\<>*\[\]()])")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_TAG = re.compile(r"\*\*\s*\(([^()*]+)\)\s*\*\*")


def inline(text: str, tags: bool = False) -> Markup:
    """한 줄짜리 글을 안전한 HTML 로 바꿉니다."""
    keep: list[str] = []

    def stash(value: str) -> str:
        keep.append(value)
        return f"\x00{len(keep) - 1}\x00"

    text = _ESC.sub(lambda m: stash(html.escape(m.group(1))), text.strip())
    text = html.escape(text, quote=False)

    def link(m: re.Match) -> str:
        label, url = m.group(1), m.group(2)
        external = url.startswith(("http://", "https://"))
        attrs = ' target="_blank" rel="noopener"' if external else ""
        return stash(f'<a href="{html.escape(html.unescape(url), quote=True)}"{attrs}>') + label + stash("</a>")

    text = _LINK.sub(link, text)
    if tags:
        text = _TAG.sub(lambda m: stash(f'<span class="tag">{m.group(1).strip()}</span>'), text)
    text = _BOLD.sub(lambda m: f"<strong>{m.group(1).strip()}</strong>" if m.group(1).strip() else "", text)
    text = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], text)
    return Markup(text)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


# ----------------------------------------------------------------------------
# 간단한 마크다운 읽기
# ----------------------------------------------------------------------------
def read_blocks(path: Path) -> list[dict]:
    """파일을 (제목 / 목록 항목 / 문단) 블록의 목록으로 읽습니다."""
    raw = path.read_text(encoding="utf-8")
    raw = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), raw, flags=re.S)
    blocks: list[dict] = []
    for lineno, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        heading = re.match(r"^(#{1,4})\s+(.*)$", line)
        if heading:
            blocks.append({"type": "h", "level": len(heading.group(1)), "text": heading.group(2).strip(), "line": lineno})
        elif line.startswith("- "):
            blocks.append({"type": "li", "text": line[2:].strip(), "more": [], "line": lineno})
        elif line[:1] in " \t" and blocks and blocks[-1]["type"] == "li":
            blocks[-1]["more"].append(line.strip())
        else:
            blocks.append({"type": "p", "text": line.strip(), "line": lineno})
    return blocks


# ----------------------------------------------------------------------------
# 페이지별 내용 읽기
# ----------------------------------------------------------------------------
def load_news() -> dict:
    path = CONTENT / "news.md"
    sections: list[dict] = []
    pattern = re.compile(r"^\[(?P<date>[^\]]+)\]\s*\((?P<cat>[^)]+)\)\s*(?P<text>.+)$")
    for b in read_blocks(path):
        if b["type"] == "h" and b["level"] == 2:
            sections.append({"title": b["text"], "entries": []})
        elif b["type"] == "li":
            m = pattern.match(b["text"])
            if not m:
                fail(path, b["line"], "형식은 '- [2026.12.30] (People) 내용' 입니다.")
            if m["cat"] not in NEWS_CATEGORIES:
                fail(path, b["line"], f"분류 '{m['cat']}' 은(는) 쓸 수 없습니다. 가능한 분류: {', '.join(NEWS_CATEGORIES)}")
            if not sections:
                sections.append({"title": "News", "entries": []})
            sections[-1]["entries"].append({
                "date": m["date"],
                "category": m["cat"],
                "html": inline(m["text"]),
                "details": [inline(x) for x in b["more"]],
            })
    for index, sec in enumerate(sections):
        sec["collapsed"] = index > 0      # 첫 구역만 펼치고, 나머지(지난 소식)는 접어서 보여 줍니다.
    items = [i for s in sections for i in s["entries"]]
    used = [c for c in NEWS_CATEGORIES if any(i["category"] == c for i in items)]
    return {"sections": sections, "all": items, "categories": used}


def load_publications() -> dict:
    path = CONTENT / "publications.md"
    sections: list[dict] = []
    entry = re.compile(r"^\((\d+)\)\s*(.+)$")
    for b in read_blocks(path):
        if b["type"] == "h" and b["level"] == 2:
            sections.append({"title": b["text"], "id": slugify(b["text"]), "groups": []})
        elif b["type"] == "h" and b["level"] == 3:
            if not sections:
                fail(path, b["line"], "'### ' 소제목 앞에 '## ' 구역 제목이 필요합니다.")
            sections[-1]["groups"].append({"title": b["text"], "entries": []})
        elif b["type"] == "li":
            if not sections:
                fail(path, b["line"], "항목 앞에 '## ' 구역 제목이 필요합니다.")
            m = entry.match(b["text"])
            num, text = (m.group(1), m.group(2)) if m else ("", b["text"])
            if not sections[-1]["groups"]:
                sections[-1]["groups"].append({"title": None, "entries": []})
            sections[-1]["groups"][-1]["entries"].append({"num": num, "html": inline(text, tags=True)})
    for s in sections:
        s["count"] = sum(len(g["entries"]) for g in s["groups"])
    return {"sections": sections, "total": sum(s["count"] for s in sections)}


def load_courses() -> list[dict]:
    path = CONTENT / "courses.md"
    sections: list[dict] = []
    for b in read_blocks(path):
        if b["type"] == "h" and b["level"] == 2:
            sections.append({"title": b["text"], "terms": []})
        elif b["type"] == "h" and b["level"] == 3:
            if not sections:
                sections.append({"title": "", "terms": []})
            sections[-1]["terms"].append({"title": b["text"], "rows": []})
        elif b["type"] == "li":
            if not sections or not sections[-1]["terms"]:
                fail(path, b["line"], "과목 앞에 '### 학기' 제목이 필요합니다.")
            parts = [p.strip() for p in re.split(r"\s+/\s+", b["text"])]
            parts += [""] * (3 - len(parts))
            sections[-1]["terms"][-1]["rows"].append({"name": inline(parts[0]), "time": parts[1], "room": parts[2]})
    for index, sec in enumerate(sections):
        sec["collapsed"] = index > 0      # 첫 구역만 펼치고, 나머지(지난 학기)는 접어서 보여 줍니다.
    return sections


def load_projects() -> dict:
    path = CONTENT / "projects.md"
    sections: list[dict] = []
    for b in read_blocks(path):
        if b["type"] == "h" and b["level"] == 2:
            sections.append({"title": b["text"], "cards": [], "rows": []})
        elif b["type"] == "h" and b["level"] == 3:
            if not sections:
                fail(path, b["line"], "'### 과제명' 앞에 '## ' 구역 제목이 필요합니다.")
            sections[-1]["cards"].append({"title": inline(b["text"]), "fields": [], "logo": None})
        elif b["type"] == "li":
            if not sections:
                fail(path, b["line"], "항목 앞에 '## ' 구역 제목이 필요합니다.")
            sec = sections[-1]
            field = re.match(r"^([A-Za-z가-힣 ]{2,24}):\s*(.+)$", b["text"])
            if sec["cards"] and field and not sec["rows"]:
                key, value = field.group(1).strip(), field.group(2).strip()
                if key.lower() == "logo":
                    sec["cards"][-1]["logo"] = value
                else:
                    sec["cards"][-1]["fields"].append({"key": key, "value": inline(value)})
            else:
                parts = [p.strip() for p in re.split(r"\s+/\s+", b["text"])]
                if len(parts) < 3:
                    fail(path, b["line"], "형식은 '- 과제명 / 기간 / 지원기관' 입니다.")
                sec["rows"].append({"title": inline(" / ".join(parts[:-2])), "period": parts[-2], "sponsor": inline(parts[-1])})
    return {"sections": sections}


def load_recruit() -> list[dict]:
    path = CONTENT / "recruit.md"
    langs: list[dict] = []
    for b in read_blocks(path):
        if b["type"] == "h" and b["level"] == 2:
            langs.append({"title": b["text"], "blocks": []})
        elif b["type"] == "h" and b["level"] == 3:
            if not langs:
                fail(path, b["line"], "'### ' 소제목 앞에 '## ' 제목이 필요합니다.")
            langs[-1]["blocks"].append({"title": inline(b["text"]), "points": [], "notes": []})
        elif b["type"] in ("li", "p"):
            if not langs or not langs[-1]["blocks"]:
                fail(path, b["line"], "내용 앞에 '### ' 소제목이 필요합니다.")
            key = "points" if b["type"] == "li" else "notes"
            langs[-1]["blocks"][-1][key].append(inline(b["text"]))
    return langs


def load_yaml(name: str):
    path = ROOT / name
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        line = getattr(getattr(e, "problem_mark", None), "line", None)
        fail(path, line + 1 if line is not None else None,
             "YAML 형식 오류입니다. 콜론(:)이나 따옴표가 들어간 글자는 \"큰따옴표\"로 감쌌는지 확인해 주세요.")


def load_research(site: dict) -> dict:
    data = load_yaml("content/research.yml")
    hero_ids = {s.get("youtube") for s in site["home"].get("slides", [])}
    chosen = site["home"].get("highlights")          # 직접 고른 목록이 있으면 그 순서대로
    highlights, seen, by_key = [], set(), {}
    for area in data["areas"]:
        area["text_en"] = [inline(t) for t in area.get("text_en") or []]
        area["text_ko"] = [inline(t) for t in area.get("text_ko") or []]
        area.setdefault("media", [])
        for m in area["media"]:
            for key in ("caption", "thumb", "id", "src"):
                m.setdefault(key, "")
            title = m.get("caption") or area["title"]
            thumb = None
            if m["type"] == "youtube" and m.get("thumb"):
                thumb = "assets/img/videos/" + m["thumb"]
            elif m["type"] == "image":
                thumb = "assets/img/research/" + m["src"]
            if not thumb:
                continue
            label = area.get("highlight_label") or area["title"]
            card = {
                "title": title,
                "area": label if title != label else "",
                "thumb": thumb,
                "video": m["type"] == "youtube",
                "link": f"research.html#{area['id']}",
            }
            by_key[m.get("id") or m.get("src")] = card
            if m.get("id") in hero_ids or (area["id"], title) in seen:
                continue
            seen.add((area["id"], title))
            highlights.append(card)
    if chosen:
        missing = [k for k in chosen if k not in by_key]
        if missing:
            fail(ROOT / "site.yml", None, "home.highlights 의 다음 항목을 content/research.yml 에서 찾을 수 없습니다: " + ", ".join(missing))
        highlights = [by_key[k] for k in chosen]
    data["highlights"] = highlights
    return data


# ----------------------------------------------------------------------------
# 빌드
# ----------------------------------------------------------------------------
PAGES = {
    "index": "Home",
    "news": "News",
    "people": "People",
    "research": "Research",
    "projects": "Projects",
    "publications": "Publications",
    "courses": "Courses",
    "gallery": "Gallery",
    "recruit": "Recruit",
    "contact": "Contact",
}


def photo_size(path: Path) -> tuple[int, int]:
    """사진의 가로·세로 크기 (휴대폰 사진의 회전 정보 반영)."""
    with Image.open(path) as im:
        w, h = im.size
        if im.getexif().get(0x0112) in (5, 6, 7, 8):
            w, h = h, w
    return w, h


# 갤러리 목록용 사진 크기(가로, 세로). 세로형은 3:4, 가로형은 두 칸을 차지하므로 약 3:2,
# 큰 사진은 가로 두 칸 × 세로 두 줄을 차지하므로 약 7:10 입니다.
THUMB_SIZE = {"tall": (540, 720), "wide": (1123, 720), "big": (812, 1160)}
LOGO_AREA = 11000   # 지원 기관 로고가 화면에서 차지하는 넓이(px²). 로고 모양이 달라도 비슷한 크기로 보입니다.
LOGO_MAX = (190, 80)


def prepare_photo(path: Path, photo: dict):
    """갤러리 사진 한 장의 칸 모양(shape)과 잘라 낼 부분(crop)을 확인합니다."""
    yml = CONTENT / "gallery.yml"
    w, h = photo_size(path)
    crop = photo.get("crop")
    if crop is not None:
        ok = isinstance(crop, list) and len(crop) == 4 and all(isinstance(v, (int, float)) for v in crop)
        if not ok or not (0 <= crop[0] < crop[2] <= 100 and 0 <= crop[1] < crop[3] <= 100):
            fail(yml, None, f"{photo['image']} 의 crop 은 [왼쪽, 위, 오른쪽, 아래] 를 0~100 사이 숫자로 적습니다. 예) [10, 20, 90, 100]")
        box = (round(w * crop[0] / 100), round(h * crop[1] / 100), round(w * crop[2] / 100), round(h * crop[3] / 100))
    else:
        box = (0, 0, w, h)
    shape = photo.get("shape") or ("wide" if (box[2] - box[0]) / (box[3] - box[1]) >= 1.2 else "tall")
    if shape not in THUMB_SIZE:
        fail(yml, None, f"{photo['image']} 의 shape 은 \"tall\"(세로형), \"wide\"(가로형), \"big\"(큰 사진) 중 하나입니다.")
    photo.update(w=w, h=h, shape=shape, box=box, thumb=Path(photo["image"]).stem + ".jpg")


def write_thumb(src: Path, dest: Path, photo: dict):
    """목록에 보일 사진을 만듭니다: 정해 둔 부분을 잘라 칸 모양에 맞추고, 필요한 만큼만 줄입니다."""
    tw, th = THUMB_SIZE[photo["shape"]]
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB").crop(photo["box"])
        scale = min(1.0, im.width / tw, im.height / th)      # 원본보다 크게 늘리지는 않습니다.
        im = ImageOps.fit(im, (max(1, round(tw * scale)), max(1, round(th * scale))), Image.LANCZOS)
        photo["tw"], photo["th"] = im.size
        im.save(dest, "JPEG", quality=80, optimize=True, progressive=True)


def trimmed_logo(path: Path) -> Image.Image:
    """로고 둘레의 빈 여백을 잘라 냅니다."""
    im = Image.open(path).convert("RGBA")
    flat = Image.new("RGB", im.size, (255, 255, 255))
    flat.paste(im, mask=im.getchannel("A"))
    edge = Image.new("RGB", flat.size, flat.getpixel((0, 0)))
    box = ImageChops.difference(flat, edge).convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
    return im.crop(box) if box else im


def logo_display_size(w: int, h: int) -> tuple[int, int]:
    """가로세로 비율이 달라도 넓이가 비슷하도록 화면에 보일 크기를 정합니다."""
    ratio = w / h
    width = min((LOGO_AREA * ratio) ** 0.5, LOGO_MAX[0], LOGO_MAX[1] * ratio)
    return round(width), round(width / ratio)


def check_images(ctx: dict):
    """내용 파일이 가리키는 그림이 실제로 있는지 확인합니다."""
    img = ROOT / "assets" / "img"
    wanted: list[Path] = []
    people = ctx["people"]
    wanted += [img / "people" / p["photo"] for p in [people["professor"]] + [m for g in people["groups"] for m in g["members"]] if p.get("photo")]
    wanted += [img / "gallery" / p["image"] for y in ctx["gallery"] for p in y["photos"]]
    wanted += [img / "videos" / s["image"] for s in ctx["site"]["home"].get("slides", []) if s.get("image")]
    for area in ctx["research"]["areas"]:
        for m in area["media"]:
            if m["type"] == "youtube" and m.get("thumb"):
                wanted.append(img / "videos" / m["thumb"])
            if m["type"] == "image":
                wanted.append(img / "research" / m["src"])
    for sec in ctx["projects"]["sections"]:
        wanted += [img / "funding" / c["logo"] for c in sec["cards"] if c["logo"]]
    missing = [str(p.relative_to(ROOT)) for p in wanted if not p.exists()]
    if missing:
        raise ContentError("다음 그림 파일을 찾을 수 없습니다:\n  " + "\n  ".join(missing))


def build(preview: bool = False) -> Path:
    site = load_yaml("site.yml")
    people = load_yaml("content/people.yml")
    prof = people["professor"]
    prof["about"] = [inline(t) for t in prof.get("about") or []]
    for key in ("name_ko", "photo", "title", "affiliation", "address", "email"):
        prof.setdefault(key, "")
    for key in ("research_topics", "reviewer_activity"):
        prof.setdefault(key, [])
    people.setdefault("alumni", [])
    for group in people["groups"]:
        for member in group["members"]:
            member.setdefault("name_ko", "")
            member.setdefault("photo", "")
            member.setdefault("interests", [])
    # 디자인 파일이 바뀌면 주소 뒤의 ?v= 값이 바뀌어, 방문자 브라우저가 옛 파일과 새 파일을 섞어 쓰지 않습니다.
    digest = hashlib.sha1()
    for part in ("assets/css/style.css", "assets/js/site.js"):
        digest.update((ROOT / part).read_bytes())
    # 이번 빌드의 이름표. 방문자 브라우저에 남아 있는 옛 페이지가 스스로 새 페이지로 바꿔 읽는 데 씁니다.
    build_id = (os.environ.get("GITHUB_SHA") or "")[:12] or datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    ctx = {
        "site": site,
        "preview": preview,
        "build_id": build_id,
        "asset_version": digest.hexdigest()[:10],
        "year": max(datetime.date.today().year, int(site.get("copyright_year") or 0)),
        "news": load_news(),
        "pubs": load_publications(),
        "courses": load_courses(),
        "projects": load_projects(),
        "recruit": load_recruit(),
        "people": people,
        "research": load_research(site),
        "gallery": load_yaml("content/gallery.yml"),
    }
    check_images(ctx)
    for year in ctx["gallery"]:
        for photo in year["photos"]:
            prepare_photo(ROOT / "assets" / "img" / "gallery" / photo["image"], photo)
    logos: dict[str, Image.Image] = {}
    for sec in ctx["projects"]["sections"]:
        for card in sec["cards"]:
            if card["logo"]:
                if card["logo"] not in logos:
                    logos[card["logo"]] = trimmed_logo(ROOT / "assets" / "img" / "funding" / card["logo"])
                card["logo_w"], card["logo_h"] = logo_display_size(*logos[card["logo"]].size)

    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["inline"] = inline
    env.filters["slug"] = slugify

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets")
    (OUT / ".nojekyll").write_text("")
    (OUT / "version.txt").write_text(build_id + "\n")
    thumbs = OUT / "assets" / "img" / "gallery" / "thumb"
    thumbs.mkdir()
    for year in ctx["gallery"]:
        for photo in year["photos"]:
            write_thumb(ROOT / "assets" / "img" / "gallery" / photo["image"], thumbs / photo["thumb"], photo)
    for name, logo in logos.items():                       # 여백을 잘라 낸 로고로 바꿔 둡니다.
        dest = OUT / "assets" / "img" / "funding" / name
        (logo if dest.suffix.lower() == ".png" else logo.convert("RGB")).save(dest)
    for page, title in PAGES.items():
        out = env.get_template(f"{page}.html").render(page=page, page_title=title, **ctx)
        (OUT / f"{page}.html").write_text(out, encoding="utf-8")
    return OUT


def main():
    ap = argparse.ArgumentParser(description="Muros Lab. 홈페이지 빌드")
    ap.add_argument("--serve", action="store_true", help="빌드 후 http://localhost:8000 에서 미리보기")
    ap.add_argument("--preview", action="store_true", help="외부 영상·지도를 끼워 넣지 못하는 환경용 (링크로 대체)")
    args = ap.parse_args()
    try:
        out = build(preview=args.preview)
    except ContentError as e:
        sys.exit(f"\n[내용 오류] {e}\n")
    print(f"완료: {out.relative_to(ROOT)}/ 에 {len(PAGES)}개 페이지를 만들었습니다.")
    if args.serve:
        import functools
        import http.server
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out))
        print("미리보기: http://localhost:8000  (끝내려면 Ctrl+C)")
        http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler).serve_forever()


if __name__ == "__main__":
    main()
