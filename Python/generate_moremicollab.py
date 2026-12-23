#!/usr/bin/env python3
"""
「盛れ！ミ・アモーレ」をJuice=Juiceと他の人が一緒に踊った投稿のスプレッドシートを読み取り、
PHPインクルード用のtr・絞り込み選択肢・更新日を生成する

  列: プラットフォーム, 日付, アカウント, URL, メンバー, コラボ相手
      プラットフォームは TikTok / Instagram / YouTube(アイコンで出す)。
      URLは投稿のURLそのまま(TikTok=/@user/video/ID、Instagram=/reel/ID か /p/ID、YouTube=/shorts/ID か watch?v=ID)。
      メンバーは Juice=Juice のメンバー名を「・」でつなぐ(公式の並び順)。
          11人全員なら表では「Juice=Juice全員」と短く出す。絞り込み・検索では11人それぞれに引っかかる。
      コラボ相手は「A・B（グループ）・C（グループ）・D」の形。
          「・」でつないだ人の最後に付けた（）がその人たちのグループ。（）の無い人は最後にまとめる。

出力: Spreadsheet/moremicollab_table.php(新しい順のtr)
      Spreadsheet/moremicollab_members.php(メンバーの絞り込み選択肢)
      Spreadsheet/moremicollab_groups.php(コラボ相手のグループの絞り込み選択肢)
      Generated/moremicollab_generated.php(最終更新日)

リンクは href に元の投稿、data-embed に埋め込みURLを持つ。
押したときだけ iframe を作るのは JuiceJuice/more-mi-collab.php 側のJS。
"""

import csv
import html
import io
import re
import sys
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse

from gh_warn import warn
from icons import icon
from sheets import fetch_text

PUB_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vQMfjazQl4Wu8Ajob93MZNZW4L090MeEpnbw_2ahdBd_RyXtWbxNnriANl-WCqvvpOun9zRZvvyrQpL/pub"
    "?output=tsv"
)

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_TABLE = REPO_ROOT / "Spreadsheet" / "moremicollab_table.php"
OUTPUT_MEMBERS = REPO_ROOT / "Spreadsheet" / "moremicollab_members.php"
OUTPUT_GROUPS = REPO_ROOT / "Spreadsheet" / "moremicollab_groups.php"
OUTPUT_GENERATED = REPO_ROOT / "Generated" / "moremicollab_generated.php"

# Juice=Juice 現メンバー(公式の並び順)。絞り込みの選択肢とメンバー欄の名前チェックに使う
JUICE_MEMBERS = [
    "段原瑠々", "井上玲音", "工藤由愛", "松永里愛", "有澤一華", "入江里咲",
    "江端妃咲", "石山咲良", "遠藤彩加里", "川嶋美楓", "林仁愛",
]
ALL_LABEL = "Juice=Juice全員"

# プラットフォーム → (アイコン名, ラベル)
PLATFORMS = {
    "TikTok": ("tiktok", "TikTok"),
    "Instagram": ("instagram", "Instagram"),
    "YouTube": ("youtube", "YouTube"),
}

# 400px幅のポップアップ内でそのまま収まる高さ(JSが画面に収まるよう縮める)
H_TIKTOK = 740
H_INSTAGRAM = 780
H_YOUTUBE_SHORTS = 700  # 縦動画
H_YOUTUBE = 260


def esc(s: str) -> str:
    return html.escape((s or "").strip(), quote=True)


def parse_date(s: str):
    for fmt in ("%Y/%m/%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            continue
    return None


def read_rows(text: str) -> list[dict]:
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff")), delimiter="\t"))
    header = [h.strip() for h in rows[0]]
    out = []
    for raw in rows[1:]:
        if not any(c.strip() for c in raw):
            continue
        raw = raw + [""] * (len(header) - len(raw))
        row = {}
        for h, v in zip(header, raw):
            if h and h not in row:  # 空見出し・重複見出しは最初のものだけ
                row[h] = v.strip()
        out.append(row)
    return out


def parse_post_url(platform: str, url: str):
    """投稿URL → (リンク先, 埋め込みURL or "", 埋め込みの高さ, アカウントのページ)。読めなければ None"""
    u = urlparse(url)
    parts = [p for p in u.path.split("/") if p]
    if platform == "TikTok":
        m = re.fullmatch(r"/(@[A-Za-z0-9_.]+)/video/(\d{19})/?", u.path)
        if m:
            return (f"https://www.tiktok.com/{m.group(1)}/video/{m.group(2)}",
                    f"https://www.tiktok.com/embed/v2/{m.group(2)}", H_TIKTOK,
                    f"https://www.tiktok.com/{m.group(1)}")
    elif platform == "Instagram":
        if len(parts) == 2 and parts[0] in ("reel", "p") and re.fullmatch(r"[A-Za-z0-9_-]{11}", parts[1]):
            kind, vid = parts
            return (f"https://www.instagram.com/{kind}/{vid}/",
                    f"https://www.instagram.com/{kind}/{vid}/embed/captioned/", H_INSTAGRAM, "")
    elif platform == "YouTube":
        vid, height = "", H_YOUTUBE
        if len(parts) == 2 and parts[0] == "shorts":
            vid, height = parts[1], H_YOUTUBE_SHORTS
        elif u.netloc.endswith("youtu.be") and len(parts) == 1:
            vid = parts[0]
        else:
            m = re.search(r"(?:^|&)v=([A-Za-z0-9_-]{11})(?:&|$)", u.query)
            vid = m.group(1) if m else ""
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            href = (f"https://www.youtube.com/shorts/{vid}" if height == H_YOUTUBE_SHORTS
                    else f"https://www.youtube.com/watch?v={vid}")
            return (href, f"https://www.youtube.com/embed/{vid}", height, "")
    return None


def account_url(platform: str, account: str, url_account_page: str) -> str:
    if url_account_page:
        return url_account_page
    a = account.lstrip("@")
    if platform == "Instagram":
        return f"https://www.instagram.com/{a}/"
    if platform == "YouTube":
        return f"https://www.youtube.com/@{a}"
    if platform == "TikTok":
        return f"https://www.tiktok.com/@{a}"
    return ""


def parse_members(text: str, where: str) -> tuple[list[str], bool]:
    """メンバー欄 → (名前の一覧(公式順), 11人全員か)"""
    t = text.strip()
    if "全員" in t or "11人" in t:
        return list(JUICE_MEMBERS), True
    names = [n.strip() for n in t.split("・") if n.strip()]
    for n in names:
        if n not in JUICE_MEMBERS:
            warn(f"{where} のメンバー欄に現メンバーにない名前があります: {n}", title="メンバー名")
    known = [n for n in JUICE_MEMBERS if n in names]
    return known, len(known) == len(JUICE_MEMBERS)


def parse_partner(text: str) -> list[tuple[list[str], str]]:
    """コラボ相手欄 → [(人の一覧, グループ名 or "")]。（）の無い人は最後に(グループ""で)まとめる"""
    tokens, cur, depth = [], "", 0
    for ch in text:
        if ch in "（(":
            depth += 1
        elif ch in "）)":
            depth -= 1
        if ch == "・" and depth == 0:
            tokens.append(cur)
            cur = ""
        else:
            cur += ch
    tokens.append(cur)

    runs, pending = [], []
    for t in tokens:
        t = t.strip()
        if not t:
            continue
        m = re.match(r"^(.*?)[（(]([^（）()]*)[）)]$", t)
        if m:
            runs.append((pending + [m.group(1).strip()], m.group(2).strip()))
            pending = []
        else:
            pending.append(t)
    if pending:
        runs.append((pending, ""))
    return runs


def build_rows(rows: list[dict]):
    dated = []
    for i, row in enumerate(rows):
        d = parse_date(row.get("日付", ""))
        if d is None:
            warn(f"日付を読めない行があります: {row.get('日付', '')!r} {row.get('URL', '')}", title="日付")
            continue
        dated.append((d, i, row))
    dated.sort(key=lambda t: (t[0], t[1]), reverse=True)  # 新着順。同じ日は下の行が上

    member_count = Counter()
    group_count = Counter()
    lines = []
    for n, (d, _, row) in enumerate(dated):
        date_label = d.strftime("%Y/%m/%d")
        platform = row.get("プラットフォーム", "")
        url = row.get("URL", "")
        account = row.get("アカウント", "")
        where = f"{date_label} {account}"

        if platform not in PLATFORMS:
            warn(f"{where} のプラットフォームが TikTok/Instagram/YouTube ではありません: {platform!r}", title="プラットフォーム")
        icon_name, label = PLATFORMS.get(platform, ("link", platform or "リンク"))

        parsed = parse_post_url(platform, url) if url else None
        if url and parsed is None:
            warn(f"{where} のURLから投稿IDを読めません(短縮URLなど)。埋め込みなしのリンクにします: {url}", title="投稿URL")
        if not url:
            warn(f"{where} にURLがありません", title="リンクなし")

        if parsed:
            href, embed, height, acct_page = parsed
            link = (
                f'<a href="{esc(href)}" target="_blank" class="pf-link" '
                f'data-embed="{esc(embed)}" data-h="{height}" '
                f'data-label="{esc(label)}で見る" aria-label="{esc(label)}">'
                f'{icon(icon_name, "ic sns-icon")}</a>'
            )
        elif url:
            acct_page = ""
            link = (
                f'<a href="{esc(url)}" target="_blank" class="pf-link" aria-label="{esc(label)}">'
                f'{icon(icon_name, "ic sns-icon")}</a>'
            )
        else:
            acct_page = ""
            link = ""

        acct_href = account_url(platform, account, acct_page) if account else ""
        acct_cell = (
            f'<a href="{esc(acct_href)}" target="_blank">@{esc(account.lstrip("@"))}</a>'
            if acct_href else esc(account)
        )

        members, is_all = parse_members(row.get("メンバー", ""), where)
        for m in members:
            member_count[m] += 1
        if is_all:
            members_cell = f'<span class="mc-all">{ALL_LABEL}</span>'
        else:
            members_cell = esc("・".join(members)) or "—"

        partner_text = row.get("コラボ相手", "")
        runs = parse_partner(partner_text)
        groups = []
        people = []
        for persons, group in runs:
            people += persons
            if group and group not in groups:
                groups.append(group)
        for g in groups:
            group_count[g] += 1
        if not partner_text:
            warn(f"{where} にコラボ相手がありません", title="コラボ相手")

        search = " ".join([date_label, account, platform, *members, *people, *groups]).lower()
        cls = ' class="row-even"' if n % 2 else ""
        lines.append(
            f'<tr{cls} data-date="{d.strftime("%Y-%m-%d")}" data-platform="{esc(platform)}" '
            f'data-members="{esc("|".join(members))}" data-groups="{esc("|".join(groups))}" '
            f'data-search="{esc(search)}">'
            f"<td>{date_label}</td>"
            f'<td class="pf-links">{link}</td>'
            f"<td>{acct_cell}</td>"
            f'<td class="mc-members">{members_cell}</td>'
            f'<td class="mc-partner">{esc(partner_text) or "—"}</td>'
            "</tr>"
        )
    return "\n".join(lines), member_count, group_count, len(dated)


def build_member_options(member_count: Counter) -> str:
    return "\n".join(
        f'<option value="{esc(m)}">{esc(m)}（{member_count[m]}）</option>' for m in JUICE_MEMBERS
    )


def build_group_options(group_count: Counter) -> str:
    # 多い順、同数なら名前順
    ordered = sorted(group_count.items(), key=lambda kv: (-kv[1], kv[0]))
    return "\n".join(f'<option value="{esc(g)}">{esc(g)}（{c}）</option>' for g, c in ordered)


def main():
    rows = read_rows(fetch_text(PUB_URL))
    jst = timezone(timedelta(hours=9))

    table, member_count, group_count, n = build_rows(rows)

    OUTPUT_TABLE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GENERATED.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_TABLE, "w", encoding="utf-8") as f:
        f.write(f"<!-- generated: {datetime.now(timezone.utc).isoformat()} -->\n")
        f.write(table + "\n")
    with open(OUTPUT_MEMBERS, "w", encoding="utf-8") as f:
        f.write(build_member_options(member_count) + "\n")
    with open(OUTPUT_GROUPS, "w", encoding="utf-8") as f:
        f.write(build_group_options(group_count) + "\n")
    with open(OUTPUT_GENERATED, "w", encoding="utf-8") as f:
        f.write(f'<div class="last-update">最終更新日：{datetime.now(jst).strftime("%Y/%m/%d")}</div>\n')

    print(f"生成完了: {OUTPUT_TABLE} ({n} 行 / グループ {len(group_count)} 種)")


if __name__ == "__main__":
    for st in (sys.stdout, sys.stderr):
        st.reconfigure(encoding="utf-8", errors="replace")
    main()
