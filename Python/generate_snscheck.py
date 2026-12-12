#!/usr/bin/env python3
"""
ハロー！SNSチェック(ハロ！ステのコーナー)のスプレッドシートを読み取り、
PHPインクルード用のカード・フィルタ選択肢フラグメントを生成する

  シート : number,movie,mc1,group1,mc2,group2,target,date,account,url,title
    number   回数(#574)。同じ回の行(=取り上げた投稿)をまとめて1枚のカードにする
    movie    ハロ！ステの動画URL。&t= がその投稿の話をしている時刻
    mcN      その回のMC2人。groupN はそのときの所属
    target   取り上げられたメンバー(グループ名のこともある)
    date     投稿日
    account  投稿したアカウント。URLから分からない Instagram・YouTube 用(他はURLから取る)
    url      投稿のURL。ホスト名からサービス(Instagram・アメブロ・X・TikTok・YouTube)を判定する
    title    投稿のタイトル(本文の書き出し)

回数が大きいものが上。
新しい回が出たときだけの更新なので手動実行(generate-manual.ymlのsnscheck)で回す。
ローカル確認用にCSVパスも渡せる:
  python Python/generate_snscheck.py --csv sns.csv --master master.csv
"""

import argparse
import csv
import html
import io
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

from icons import icon

from gh_warn import warn, warn_missing_members

CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vQT-Ag_fgm-8WuGXwqSoi-moD4Ny1eQoWw5d2vEOYQQyBWQVPwyvEgkPFI8BfZ-Ef0ynVB5t9JXV5Yg/pub"
    "?gid=1106313577&single=true&output=csv"
)

# メンバーマスター(別スプレッドシート): Member,Yomigana,Group
# 全ハロメンのロスター。よみがな順ソートと、グループ→メンバー絞り込みに使う。
# 他プログラムでも使う共通マスターなので、余分なメンバーを含む。
MASTER_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vS7zVX-GcZhARaYFCFwkoKvtapNqcG3aZ8EwEE87VxPSpMGBRk-Wca3EVkcX9hEh4MX0CVY4G6m68SE/pub"
    "?gid=0&single=true&output=csv"
)

REPO_ROOT = Path(__file__).resolve().parent.parent  # Python/ の親

OUTPUT_CARDS = REPO_ROOT / "Spreadsheet" / "snscheck_cards.php"
OUTPUT_GROUPS = REPO_ROOT / "Spreadsheet" / "snscheck_groups.php"
OUTPUT_NAMES = REPO_ROOT / "Spreadsheet" / "snscheck_names.php"
OUTPUT_SERVICES = REPO_ROOT / "Spreadsheet" / "snscheck_services.php"
OUTPUT_GENERATED = REPO_ROOT / "Generated" / "snscheck_generated.php"

# 投稿URLのホスト名 → (サービス, アイコン)。サービスの並びはフィルタの表示順にもなる
SERVICES = {
    "instagram.com": ("Instagram", "instagram-brand"),
    "ameblo.jp": ("アメブロ", "ameblo"),
    "x.com": ("X", "x"),
    "twitter.com": ("X", "x"),
    "tiktok.com": ("TikTok", "tiktok-brand"),
    "youtube.com": ("YouTube", "youtube-brand"),
    "youtu.be": ("YouTube", "youtube-brand"),
}
SERVICE_ORDER = list(dict.fromkeys(label for label, _ in SERVICES.values()))
OTHER_SERVICE = ("その他", "link-brand")

GROUP_ORDER = [
    "OG", "モーニング娘。", "アンジュルム", "Juice=Juice", "つばきファクトリー",
    "BEYOOOOONDS", "OCHA NORMA", "ロージークロニクル", "ハロプロ研修生",
]

# mc列 → 対応するgroup列
MC_COLS = [("mc1", "group1"), ("mc2", "group2")]


def order_by(values: set[str], order: list[str]) -> list[str]:
    def key(v: str):
        return (order.index(v), "") if v in order else (len(order), v)
    return sorted(values, key=key)


def fetch_csv(source: str) -> list[dict]:
    """URLでもローカルのCSVパスでも読める。ヘッダの前後空白は除去する"""
    path = Path(source)
    if path.exists():
        content = path.read_text(encoding="utf-8-sig")
    else:
        with urllib.request.urlopen(source) as res:
            content = res.read().decode("utf-8")
    reader = csv.reader(io.StringIO(content))
    rows = list(reader)
    if not rows:
        return []
    header = [h.strip() for h in rows[0]]
    result = []
    for raw in rows[1:]:
        raw += [""] * (len(header) - len(raw))
        result.append({header[i]: raw[i] for i in range(len(header))})
    return result


def fetch_master(source: str) -> dict[str, dict]:
    """メンバーマスター: Member名 → {"yomigana": ..., "group": ...}"""
    result: dict[str, dict] = {}
    for row in fetch_csv(source):
        name = val(row, "Member")
        if not name:
            continue
        result[name] = {
            "yomigana": val(row, "Yomigana"),
            "group": val(row, "Group"),
        }
    return result


def esc(s: str) -> str:
    return html.escape((s or "").strip())


def val(row: dict, key: str) -> str:
    return (row.get(key) or "").strip()


def episode_no(row: dict) -> int | None:
    """#574 → 574"""
    m = re.search(r"\d+", val(row, "number"))
    return int(m.group()) if m else None


def format_date(s: str) -> str:
    """2025/03/07・2025/03//07(打ち間違い)・2025年6月15日 → 2025/06/15"""
    nums = re.findall(r"\d+", s or "")
    if len(nums) == 3:
        y, m, d = (int(n) for n in nums)
        try:
            datetime(y, m, d)
            return f"{y}/{m:02d}/{d:02d}"
        except ValueError:
            pass
    return (s or "").strip()


def service_of(url: str) -> tuple[str, str]:
    """投稿URL → (サービス名, アイコン名)"""
    host = urllib.parse.urlparse(url).netloc.lower()
    for domain, service in SERVICES.items():
        if host == domain or host.endswith("." + domain):
            return service
    return OTHER_SERVICE


def account_of(service: str, url: str, account: str) -> str:
    """表示するアカウント。アメブロ・TikTok・XはURLから取り、
    URLから分からない Instagram・YouTube はシートの account 列を使う"""
    parts = [p for p in urllib.parse.urlparse(url).path.split("/") if p]
    if service == "アメブロ" and parts:
        return parts[0]                     # ameblo.jp/angerme-new/entry-...
    if service == "TikTok" and parts and parts[0].startswith("@"):
        return parts[0]                     # tiktok.com/@ocha_norma/video/...
    if service == "X" and parts:
        return "@" + parts[0]               # x.com/BEYOOOOONDS_/status/...
    if account and service != "アメブロ" and not account.startswith("@"):
        return "@" + account
    return account


def video_time(url: str) -> tuple[str, str]:
    """動画URL → (&t= を除いたURL, 39:12)。t が無ければ時刻は空"""
    u = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qsl(u.query)
    t = next((v for k, v in query if k == "t"), "")
    base = urllib.parse.urlunparse(
        u._replace(query=urllib.parse.urlencode([(k, v) for k, v in query if k != "t"]))
    )
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?", t)
    if not t or not m:
        return base, ""
    sec = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)
    h, rest = divmod(sec, 3600)
    mm, ss = divmod(rest, 60)
    return base, f"{h}:{mm:02d}:{ss:02d}" if h else f"{mm}:{ss:02d}"


def resolve_group(name: str, master: dict, fallback: dict) -> str:
    """絞り込み用グループ: マスター(名簿)を優先、無ければ動画当時のgroupで代替。"""
    return master.get(name, {}).get("group") or fallback.get(name, "")


def is_group(name: str, master: dict) -> bool:
    """target にはグループ名(BEYOOOOONDS など)が入ることもある"""
    return name in GROUP_ORDER or any(m["group"] == name for m in master.values())


def name_span(name: str, master: dict) -> str:
    """メンバー名をクリックで絞り込める <span> に包む。グループ名は選択肢が無いので包まない"""
    if is_group(name, master):
        return esc(name)
    return f'<span class="snc-name" data-name="{esc(name)}">{esc(name)}</span>'


def build_title(row: dict, master: dict) -> str:
    """1行目: MC2人(・区切り、所属を（ ）付きで)"""
    parts = []
    for mkey, gkey in MC_COLS:
        name = val(row, mkey)
        if not name:
            continue
        grp = val(row, gkey)
        parts.append(f"{name_span(name, master)}（{esc(grp)}）" if grp else name_span(name, master))
    return f'<p class="snc-title">{"・".join(parts)}</p>'


def build_posts(posts: list[dict], master: dict) -> str:
    """取り上げた投稿: サービスアイコン + タイトル(投稿へのリンク)、
    その下に 投稿日・取り上げられたメンバー・アカウント・動画の該当時刻"""
    lines = []
    for p in posts:
        url = val(p, "url")
        service, ic = service_of(url)
        title = val(p, "title") or url
        title_html = f'<a href="{esc(url)}" target="_blank">{esc(title)}</a>' if url else esc(title)

        meta = []
        date = format_date(val(p, "date"))
        if date:
            meta.append(f'<span class="snc-date">{esc(date)}</span>')
        target = val(p, "target")
        if target:
            meta.append(name_span(target, master))
        account = account_of(service, url, val(p, "account"))
        if account:
            meta.append(f'<span class="snc-account">{esc(account)}</span>')
        movie = val(p, "movie")
        if movie:
            _, t = video_time(movie)
            meta.append(
                f'<a class="snc-time" href="{esc(movie)}" target="_blank">'
                f'{icon("youtube-brand", "ic")}{esc(t) or "動画"}</a>'
            )
        lines.append(
            f'<li data-service="{esc(service)}">'
            f'<p class="snc-post">{icon(ic, "ic", label=service)}{title_html}</p>'
            f'<p class="snc-meta">{"".join(meta)}</p></li>'
        )
    return f'<ul class="snc-posts">{"".join(lines)}</ul>' if lines else ""


def build_videos(row: dict) -> str:
    """動画リンク(ハロ！ステ #574)。時刻を除いた動画の頭へ"""
    url, _ = video_time(val(row, "movie"))
    no = episode_no(row)
    label = f"ハロ！ステ #{no}" if no is not None else f"ハロ！ステ {val(row, 'number')}"
    if not url:
        return '<p class="snc-novideo">動画なし</p>'
    return (
        f'<ul class="snc-videos"><li>{icon("youtube-brand", "ic")}'
        f'<a href="{esc(url)}" target="_blank">{esc(label)}</a></li></ul>'
    )


def build_cards(posts_by_no: dict, master: dict, fallback: dict) -> str:
    def order(item):
        no, rows = item
        n = episode_no(rows[0])
        return (0, -n) if n is not None else (1, no)   # 数値は降順、非数値は後ろ

    cards = []
    for no, posts in sorted(posts_by_no.items(), key=order):
        head = posts[0]
        mcs = [val(head, mkey) for mkey, _ in MC_COLS if val(head, mkey)]
        targets = [val(p, "target") for p in posts
                   if val(p, "target") and not is_group(val(p, "target"), master)]
        names = list(dict.fromkeys(mcs + targets))
        groups = order_by(
            {resolve_group(n, master, fallback) for n in names
             if resolve_group(n, master, fallback)},
            GROUP_ORDER,
        )
        services = order_by({service_of(val(p, "url"))[0] for p in posts}, SERVICE_ORDER)

        search_parts = [
            no, *names,
            *[val(head, gkey) for _, gkey in MC_COLS],
            *[val(p, "target") for p in posts],
            *[val(p, "title") for p in posts],
            *[account_of(service_of(val(p, "url"))[0], val(p, "url"), val(p, "account")) for p in posts],
        ]
        search = " ".join(p for p in search_parts if p)

        cards.append(
            f'<div class="card snc-card" id="snc-{episode_no(head) or esc(no)}"'
            f' data-groups="{esc("|".join(groups))}"'
            f' data-names="{esc("|".join(names))}"'
            f' data-services="{esc("|".join(services))}"'
            f' data-search="{esc(search)}">'
            f'<div class="snc-top">'
            f"{build_title(head, master)}"
            f"{build_posts(posts, master)}"
            f"</div>"
            f"{build_videos(head)}"
            "</div>"
        )
    return "\n".join(cards)


def build_options(values: list[str]) -> str:
    return "\n".join(f'<option value="{esc(v)}">{esc(v)}</option>' for v in values)


def build_name_options(names: list[str], master: dict, fallback: dict) -> str:
    """メンバー選択肢。よみがな順で並び、グループ絞り込み用に data-group を持たせる。"""
    return "\n".join(
        f'<option value="{esc(n)}" data-group="{esc(resolve_group(n, master, fallback))}">{esc(n)}</option>'
        for n in names
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=CSV_URL)
    parser.add_argument("--master", default=MASTER_URL)
    args = parser.parse_args()

    jst = timezone(timedelta(hours=9))
    generated = datetime.now(jst).strftime("%Y/%m/%d")

    rows = fetch_csv(args.csv)
    master = fetch_master(args.master)

    # 回ごとにまとめる。URLもタイトルも無い行は飛ばす
    posts_by_no: dict[str, list[dict]] = {}
    for r in rows:
        no = val(r, "number")
        if no and (val(r, "url") or val(r, "title")):
            posts_by_no.setdefault(no, []).append(r)
    posts = [p for ps in posts_by_no.values() for p in ps]

    # マスター(名簿)に無いメンバーのフォールバック: 動画当時のgroup1/group2
    fallback_group: dict[str, str] = {}
    for r in posts:
        for mkey, gkey in MC_COLS:
            nm, g = val(r, mkey), val(r, gkey)
            if nm and g and nm not in fallback_group:
                fallback_group[nm] = g

    # 登場するメンバー(MCと取り上げられた人)。グループ名の target は除く
    snscheck_names = {val(r, mkey) for r in posts for mkey, _ in MC_COLS if val(r, mkey)}
    snscheck_names |= {val(r, "target") for r in posts
                       if val(r, "target") and not is_group(val(r, "target"), master)}

    def yomi_key(n: str):
        return (master.get(n, {}).get("yomigana") or n, n)

    names_sorted = sorted(snscheck_names, key=yomi_key)  # あいうえお順
    groups = order_by(
        {resolve_group(n, master, fallback_group) for n in snscheck_names
         if resolve_group(n, master, fallback_group)},
        GROUP_ORDER,
    )
    services = order_by({service_of(val(r, "url"))[0] for r in posts}, SERVICE_ORDER)

    stamp = f"<!-- generated: {datetime.now(timezone.utc).isoformat()} -->\n"

    OUTPUT_CARDS.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GENERATED.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_CARDS, "w", encoding="utf-8") as f:
        f.write(stamp + build_cards(posts_by_no, master, fallback_group) + "\n")
    with open(OUTPUT_GROUPS, "w", encoding="utf-8") as f:
        f.write(stamp + build_options(groups) + "\n")
    with open(OUTPUT_NAMES, "w", encoding="utf-8") as f:
        f.write(stamp + build_name_options(names_sorted, master, fallback_group) + "\n")
    with open(OUTPUT_SERVICES, "w", encoding="utf-8") as f:
        f.write(stamp + build_options(services) + "\n")
    with open(OUTPUT_GENERATED, "w", encoding="utf-8") as f:
        f.write(f'<div class="last-update">最終更新日：{generated}</div>\n')

    for r in posts:
        if service_of(val(r, "url"))[0] == OTHER_SERVICE[0]:
            warn(f"{val(r, 'number')}: サービスを判定できないURL: {val(r, 'url') or '(空)'}")
    warn_missing_members(
        sorted(n for n in snscheck_names if n not in master),
        note="(動画側groupで代替・よみがな順が名前基準になる)",
    )
    print(f"生成完了: {OUTPUT_CARDS} "
          f"({len(posts_by_no)} 回 / メンバー {len(snscheck_names)} 名 / 投稿 {len(posts)} 件)")


if __name__ == "__main__":
    main()
