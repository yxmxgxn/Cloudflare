#!/usr/bin/env python3
"""
ハロ！ステの「ハロー！SNSチェック」コーナーで取り上げられた投稿のスプレッドシートを読み取り、
PHPインクルード用のカード・絞り込み選択肢フラグメントを生成する。

  シート: number,movie,mc1,group1,mc2,group2,target,date,account,url,title
    number  : 回数(#574)。同じ回の行は1枚のカードにまとめる
    movie   : ハロ！ステ動画のURL(&t=2352s でその投稿を話している時刻)
    mc1/mc2 : その回のMCと所属グループ(group1/group2)
    target  : 取り上げられたメンバー(グループ名のこともある)
    date    : 投稿日(2025/03/07・2025年6月15日などの揺れは吸収する)
    account : 投稿したアカウント。URLから分からない Instagram・YouTube のために入れている
    url     : 投稿のURL。ホスト名からサービス(Instagram/アメブロ/X/TikTok/YouTube)を自動で判定する
    title   : 投稿のタイトル・本文の書き出し

回数が新しいものが上。メンバー・サービスで絞り込める(PHP側JSで処理)。
メンバー選択肢はよみがなマスター(他プログラム共用)の五十音順。

ローカル確認用にCSVファイルのパスも渡せる:
  python Python/generate_snscheck.py --posts posts.csv --master master.csv
"""

import argparse
import csv
import html
import io
import re
import urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path

from gh_warn import warn, warn_missing_members
from icons import icon
from sheets import fetch_text

PUB_BASE = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vQT-Ag_fgm-8WuGXwqSoi-moD4Ny1eQoWw5d2vEOYQQyBWQVPwyvEgkPFI8BfZ-Ef0ynVB5t9JXV5Yg/pub"
)
GID_POSTS = "1106313577"  # sns_check シート

# メンバーマスター(他プログラム共用): Member,Yomigana,Group
MASTER_PUB = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vS7zVX-GcZhARaYFCFwkoKvtapNqcG3aZ8EwEE87VxPSpMGBRk-Wca3EVkcX9hEh4MX0CVY4G6m68SE/pub"
)
MASTER_GID = "0"

REPO_ROOT = Path(__file__).resolve().parent.parent  # Python/ の親

OUTPUT_CARDS = REPO_ROOT / "Spreadsheet" / "snscheck_cards.php"
OUTPUT_NAMES = REPO_ROOT / "Spreadsheet" / "snscheck_names.php"
OUTPUT_SERVICES = REPO_ROOT / "Spreadsheet" / "snscheck_services.php"
OUTPUT_GENERATED = REPO_ROOT / "Generated" / "snscheck_generated.php"

# URLのホスト名 → (サービスのキー, 表示名, アイコン名)。上から順に部分一致で判定する。
# 並び順は絞り込みの選択肢の順にもなる。
SERVICES = (
    ("instagram.com", "instagram", "Instagram", "instagram-brand"),
    ("ameblo.jp", "ameblo", "アメブロ", "ameblo"),
    ("x.com", "x", "X", "x"),
    ("twitter.com", "x", "X", "x"),
    ("tiktok.com", "tiktok", "TikTok", "tiktok-brand"),
    ("youtube.com", "youtube", "YouTube", "youtube-brand"),
    ("youtu.be", "youtube", "YouTube", "youtube-brand"),
)
OTHER_SERVICE = ("other", "その他", "link-brand")


def fetch_csv(source: str) -> list[dict]:
    """URLでもローカルのCSVパスでも読める"""
    path = Path(source)
    if path.exists():
        content = path.read_text(encoding="utf-8-sig")
    else:
        content = fetch_text(source)
    return list(csv.DictReader(io.StringIO(content)))


def esc(s: str) -> str:
    return html.escape((s or "").strip())


def val(row: dict, key: str) -> str:
    return (row.get(key) or "").strip()


def ep_number(s: str) -> int | None:
    """#574 → 574"""
    m = re.search(r"\d+", s or "")
    return int(m.group()) if m else None


def parse_date(s: str) -> tuple[str, str]:
    """(表示用 2025/03/07, 並び替え用 2025-03-07)。
    2025/03//07 のような打ち間違いや 2025年6月15日 も数字を3つ拾って読む"""
    nums = re.findall(r"\d+", s or "")
    if len(nums) == 3:
        y, m, d = (int(n) for n in nums)
        try:
            datetime(y, m, d)
            return f"{y}/{m:02d}/{d:02d}", f"{y:04d}-{m:02d}-{d:02d}"
        except ValueError:
            pass
    return (s or "").strip(), (s or "").strip()


def service_of(url: str) -> tuple[str, str, str]:
    """(キー, 表示名, アイコン名)"""
    host = urllib.parse.urlparse(url).netloc.lower()
    for needle, key, label, ic in SERVICES:
        if host == needle or host.endswith("." + needle):
            return key, label, ic
    return OTHER_SERVICE


def account_of(service: str, url: str, account: str) -> str:
    """表示するアカウント名。URLに入っているサービスはURLから取り、
    Instagram・YouTube など分からないものはシートの account 列を使う"""
    path = urllib.parse.urlparse(url).path
    parts = [p for p in path.split("/") if p]
    if service == "ameblo" and parts:
        return parts[0]                       # ameblo.jp/angerme-new/entry-...
    if service == "tiktok" and parts and parts[0].startswith("@"):
        return parts[0]                       # tiktok.com/@ocha_norma/video/...
    if service == "x" and parts:
        return "@" + parts[0]                 # x.com/BEYOOOOONDS_/status/...
    account = account.strip()
    if not account:
        return ""
    if service in ("instagram", "youtube", "tiktok", "x") and not account.startswith("@"):
        account = "@" + account
    return account


def timestamp_of(movie: str) -> tuple[str, str]:
    """(t=2352s を除いた動画URL, 39:12)。t が無ければ時刻は空"""
    u = urllib.parse.urlparse(movie)
    q = urllib.parse.parse_qsl(u.query)
    t = next((v for k, v in q if k == "t"), "")
    base = urllib.parse.urlunparse(u._replace(query=urllib.parse.urlencode([(k, v) for k, v in q if k != "t"])))
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?", t)
    if not t or not m:
        return base, ""
    sec = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)
    h, rest = divmod(sec, 3600)
    mm, ss = divmod(rest, 60)
    return base, (f"{h}:{mm:02d}:{ss:02d}" if h else f"{mm}:{ss:02d}")


def name_span(n: str) -> str:
    return f'<span class="snc-name" data-name="{esc(n)}">{esc(n)}</span>'


def build_post(row: dict) -> tuple[str, str, list[str]]:
    """(投稿1件のHTML, サービスのキー, 検索用の語)"""
    url = val(row, "url")
    key, label, ic = service_of(url)
    date_disp, date_sort = parse_date(val(row, "date"))
    account = account_of(key, url, val(row, "account"))
    target = val(row, "target")
    title = val(row, "title") or url
    _, ts = timestamp_of(val(row, "movie"))
    movie = val(row, "movie")

    title_html = f'<a href="{esc(url)}" target="_blank">{esc(title)}</a>' if url else esc(title)
    meta = [f'<span class="snc-date">{esc(date_disp)}</span>'] if date_disp else []
    if target:
        meta.append(name_span(target))
    if account:
        meta.append(f'<span class="snc-account">{esc(account)}</span>')
    if movie:
        meta.append(
            f'<a class="snc-ts" href="{esc(movie)}" target="_blank">'
            f'{icon("youtube-brand", "ic")}{esc(ts) or "動画"}</a>'
        )
    post = (
        f'<li class="snc-post" data-service="{key}" data-date="{esc(date_sort)}">'
        f'<p class="snc-post-title">{icon(ic, "ic", label=label)}{title_html}</p>'
        f'<p class="snc-post-meta">{"".join(meta)}</p>'
        "</li>"
    )
    return post, key, [title, target, account, label]


def build_cards(rows: list[dict]) -> tuple[str, list[str]]:
    """(カードのHTML, 登場したメンバー名)"""
    by_ep: dict[str, list[dict]] = {}
    for r in rows:
        num = val(r, "number")
        if not num or not (val(r, "url") or val(r, "title")):
            continue
        by_ep.setdefault(num, []).append(r)

    def order(item):
        n = ep_number(item[0])
        return (n is None, -(n or 0), item[0])

    cards = []
    used_names: list[str] = []
    for num, ep_rows in sorted(by_ep.items(), key=order):
        head = ep_rows[0]
        movie_base, _ = timestamp_of(val(head, "movie"))
        n = ep_number(num)
        ep_label = f"ハロ！ステ #{n}" if n is not None else f"ハロ！ステ {num}"

        mcs = []
        names: list[str] = []
        for mk, gk in (("mc1", "group1"), ("mc2", "group2")):
            mc, grp = val(head, mk), val(head, gk)
            if not mc:
                continue
            names.append(mc)
            mcs.append(name_span(mc) + (f'<span class="snc-group">({esc(grp)})</span>' if grp else ""))

        posts, services, search = [], [], [ep_label]
        for r in ep_rows:
            post_html, key, terms = build_post(r)
            posts.append(post_html)
            services.append(key)
            search += terms
            if val(r, "target"):
                names.append(val(r, "target"))
        search += names + [val(head, "group1"), val(head, "group2")]
        names = list(dict.fromkeys(names))
        used_names += names

        title_html = (
            f'<a href="{esc(movie_base)}" target="_blank">{esc(ep_label)}</a>'
            if movie_base else esc(ep_label)
        )
        cards.append(
            f'<div class="card snc-card" id="ep-{n if n is not None else esc(num)}"'
            f' data-ep="{n if n is not None else 0}"'
            f' data-names="{esc("|".join(names))}"'
            f' data-services="{esc("|".join(dict.fromkeys(services)))}"'
            f' data-search="{esc(" ".join(s for s in search if s))}">'
            f'<p class="snc-head">{title_html}</p>'
            f'<p class="snc-mcs">MC：{"・".join(mcs)}</p>'
            f'<ul class="snc-posts">{"".join(posts)}</ul>'
            "</div>"
        )
    return "\n".join(cards), list(dict.fromkeys(used_names))


def build_options(values: list[tuple[str, str]]) -> str:
    return "\n".join(f'<option value="{esc(v)}">{esc(label)}</option>' for v, label in values)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--posts", default=f"{PUB_BASE}?gid={GID_POSTS}&single=true&output=csv")
    parser.add_argument("--master", default=f"{MASTER_PUB}?gid={MASTER_GID}&single=true&output=csv")
    args = parser.parse_args()

    jst = timezone(timedelta(hours=9))
    generated = datetime.now(jst).strftime("%Y/%m/%d")

    rows = fetch_csv(args.posts)
    master_rows = fetch_csv(args.master)
    yomi = {val(r, "Member"): val(r, "Yomigana") for r in master_rows if val(r, "Member")}
    master_groups = {val(r, "Group") for r in master_rows if val(r, "Group")}

    # URLが無い・知らないサービスの行は気づけるように警告(表示はする)
    for r in rows:
        if val(r, "number") and service_of(val(r, "url"))[0] == "other":
            warn(f"{val(r, 'number')}: サービスを判定できないURL: {val(r, 'url') or '(空)'}", title="SNSチェック")

    cards_html, used_names = build_cards(rows)

    # target にグループ名(BEYOOOOONDS など)が入ることもあるので、それはマスター未登録扱いにしない
    warn_missing_members(
        sorted(n for n in used_names if n not in yomi and n not in master_groups),
        note="(メンバー選択肢の五十音順から漏れる)",
    )
    names = sorted(used_names, key=lambda n: (n in master_groups, yomi.get(n) or n, n))

    used_services = {service_of(val(r, "url"))[0] for r in rows if val(r, "number")}
    services = []
    for _, key, label, _ in SERVICES + (("", *OTHER_SERVICE),):
        if key in used_services and (key, label) not in services:
            services.append((key, label))

    stamp = f"<!-- generated: {datetime.now(timezone.utc).isoformat()} -->\n"
    OUTPUT_CARDS.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GENERATED.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_CARDS, "w", encoding="utf-8") as f:
        f.write(stamp + cards_html + "\n")
    with open(OUTPUT_NAMES, "w", encoding="utf-8") as f:
        f.write(stamp + build_options([(n, n) for n in names]) + "\n")
    with open(OUTPUT_SERVICES, "w", encoding="utf-8") as f:
        f.write(stamp + build_options(services) + "\n")
    with open(OUTPUT_GENERATED, "w", encoding="utf-8") as f:
        f.write(f'<p class="last-update">データ取得日：{generated}</p>\n')

    eps = cards_html.count('class="card snc-card"')
    print(f"生成完了: {OUTPUT_CARDS} ({eps} 回 / 投稿 {len(rows)} 件)")


if __name__ == "__main__":
    main()
