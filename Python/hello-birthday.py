#!/usr/bin/env python3
"""
バースデーイベントスプレッドシートを読み取り、
メンバーごとにPHPページを生成する
"""
import csv
import io
import os
import urllib.request
from itertools import groupby
from collections import defaultdict
from datetime import datetime, timezone, timedelta

CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/2PACX-1vQSRqxK38hOeau3jVUZ0faqKs7ce-iTi9EWo7Xx3U9gNe2J7rrWUJE2HDLwYouYF-6XrDSLU-cDpPMr/pub?gid=1771631512&single=true&output=csv"
)

VENUE_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/2PACX-1vQSRqxK38hOeau3jVUZ0faqKs7ce-iTi9EWo7Xx3U9gNe2J7rrWUJE2HDLwYouYF-6XrDSLU-cDpPMr/pub?gid=639197751&single=true&output=csv"
)

# メンバーマスター(別スプレッドシート): Member,Yomigana,Group(generate_hellocover.py などと同じマスター)
MASTER_URL = (
    "https://docs.google.com/spreadsheets/d/e/2PACX-1vS7zVX-GcZhARaYFCFwkoKvtapNqcG3aZ8EwEE87VxPSpMGBRk-Wca3EVkcX9hEh4MX0CVY4G6m68SE/pub?gid=0&single=true&output=csv"
)

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent  # Python/ の親 = リポジトリルート

OUTPUT_DIR = REPO_ROOT / "Birthday"
OUTPUT_GENERATED = REPO_ROOT / "Generated" / "birthday_generated.php"

def fetch_csv(url: str) -> list[list[str]]:
    with urllib.request.urlopen(url) as res:
        content = res.read().decode("utf-8")
    reader = csv.reader(io.StringIO(content))
    return list(reader)

def fetch_venue_maps(url: str) -> dict[str, str]:
    """会場マスターシートから venueID -> 地図URL の対応表を作る。地図が空の会場は含めない。"""
    rows = fetch_csv(url)
    headers = [h.strip() for h in rows[0]]
    for c in ("venueID", "map"):
        if c not in headers:
            raise SystemExit(f"会場シートに必要な列がありません: {c}（列: {headers}）")
    i_id, i_map = headers.index("venueID"), headers.index("map")
    table = {}
    for r in rows[1:]:
        if len(r) <= max(i_id, i_map):
            continue
        vid, url_map = r[i_id].strip(), r[i_map].strip()
        if vid and url_map:
            table[vid] = url_map
    return table

def fetch_yomigana(url: str) -> dict[str, str]:
    """メンバーマスターから 名前 -> よみがな の対応表を作る。"""
    rows = fetch_csv(url)
    headers = [h.strip() for h in rows[0]]
    for c in ("Member", "Yomigana"):
        if c not in headers:
            raise SystemExit(f"メンバーマスターに必要な列がありません: {c}（列: {headers}）")
    i_name, i_yomi = headers.index("Member"), headers.index("Yomigana")
    table = {}
    for r in rows[1:]:
        if len(r) <= max(i_name, i_yomi):
            continue
        name, yomi = r[i_name].strip(), r[i_yomi].strip()
        if name and yomi:
            table[name] = yomi
    return table

def escape_html(s: str) -> str:
    return (
        s.replace("&", "&amp;")
         .replace("<", "&lt;")
         .replace(">", "&gt;")
         .replace('"', "&quot;")
    )

def escape_php(s: str) -> str:
    """PHPの二重引用符文字列リテラル用エスケープ（HTML実体参照にはしない）"""
    return s.replace("\\", "\\\\").replace('"', '\\"')

def parse_date(date_str: str) -> datetime | None:
    for fmt in ("%Y/%m/%d", "%Y-%m-%d", "%Y年%m月%d日"):
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
    return None

def format_date(date_str: str) -> str:
    dt = parse_date(date_str)
    if dt is None:
        return escape_html(date_str)
    return f"{dt.year}年{dt.month}月{dt.day}日"

def calc_age(birthday_str: str, date_str: str) -> int | None:
    """誕生日とイベント日から「何歳の誕生日を祝っているか」を四捨五入で算出。
    誕生日の少し前でも少し後でも、同じ歳に寄せる。"""
    bd = parse_date(birthday_str)
    ev = parse_date(date_str)
    if bd is None or ev is None:
        return None
    return round((ev - bd).days / 365.25)

def build_rows(events: list[dict]) -> str:
    """イベント一覧のtr/tdを生成"""
    lines = []
    row_index = 0
    for ev in events:
        date       = ev.get("date", "").strip()
        start_time = ev.get("startTime", "").strip()
        event_name = escape_html(ev.get("eventName", "").strip())
        venue      = escape_html(ev.get("venueName", "").strip())
        prefecture = escape_html(ev.get("prefectureName", "").strip())
        tomoko_url = ev.get("tomoko_url", "").strip()

        # dateが空の行はスキップ
        if not date:
            continue

        row_class  = "row-even" if row_index % 2 == 0 else ""
        class_attr = f' class="{row_class}"' if row_class else ""
        row_index += 1

        date_cell    = format_date(date)
        time_cell    = escape_html(start_time)
        map_url      = ev.get("_map", "")
        venue_cell   = f"{venue}" if venue else ""
        if venue and map_url:
            venue_cell += f'（<a href="{escape_html(map_url)}" target="_blank">地図</a>）'
        prefecture_cell   = f"{prefecture}" if prefecture else ""
        setlist_cell = (
            f'<a href="{escape_html(tomoko_url)}" target="_blank">Tomoko（セットリスト）</a>'
            if tomoko_url else ""
        )

        lines.append(
            f"<tr{class_attr}>"
            f"<td>{date_cell}</td>"
            f"<td>{time_cell}</td>"
            f"<td>{event_name}</td>"
            f"<td>{venue_cell}</td>"
            f"<td>{prefecture_cell}</td>"
            f"<td>{setlist_cell}</td>"
            "</tr>"
        )
    return "\n".join(lines)

COLUMNS = [
    "member_id", "php_name", "birthday", "member_name", "eventName",
    "date", "startTime", "venueName", "prefectureName", "tomoko_url", "venueID",
]

def get_birthday(events: list[dict]) -> str:
    """メンバーの行のどれかに入っている birthday を返す"""
    for ev in events:
        value = ev.get("birthday", "").strip()
        if value and parse_date(value) is not None:
            return value
    return ""

def build_sections(events: list[dict]) -> str:
    birthday = get_birthday(events)
    dated = [ev for ev in events if ev.get("date", "").strip()]

    # 生年月日が取れないときは、行を捨てずにイベント年で区切って出す
    if not birthday:
        dated.sort(key=lambda x: parse_date(x.get("date", "")) or datetime.min)
        sections = []
        for year, group in groupby(dated, key=lambda x: (parse_date(x.get("date", "")) or datetime.min).year):
            label = f"{year}年" if year != datetime.min.year else "日付不明"
            sections.append(build_table(label, list(group)))
        return "\n".join(sections)

    valid = []
    for ev in dated:
        age = calc_age(birthday, ev.get("date", ""))
        if age is None:
            continue
        valid.append({**ev, "_age": age})

    sections = []
    # 歳で区切り、グループ内はイベント日順
    valid.sort(key=lambda x: (x["_age"], parse_date(x.get("date", "")) or datetime.min))
    for age, group in groupby(valid, key=lambda x: x["_age"]):
        group_list = list(group)
        # その歳の誕生日の暦年（例: 2000年生まれの25歳 → 2025年）
        bd = parse_date(birthday)
        year_label = f"（{bd.year + age}年）" if bd is not None else ""
        sections.append(build_table(f"{age}歳{year_label}", group_list))
    return "\n".join(sections)

def build_table(label: str, group_list: list[dict]) -> str:
    rows = build_rows(group_list)
    return (
        f"{label}\n"
        f"<table class=\"birthday-table\">\n"
        f"<thead>\n<tr>\n"
        f"<th>日付</th>\n<th>開演</th>\n<th>イベント名</th>\n"
        f"<th>会場</th>\n<th>都道府県</th>\n<th>セットリスト</th>\n"
        f"</tr>\n</thead>\n<tbody>\n"
        f"{rows}\n"
        f"</tbody>\n</table>"
    )

def build_php(member_name: str, yomi: str, events: list[dict], generated_date: str) -> str:
    title       = f"{member_name}バースデーイベントまとめ"
    # よみがなはタイトル・見出しに入れず、説明文と description だけに添える
    who         = f"{member_name}（{yomi}）" if yomi else member_name
    description = f"{who}さんのこれまでのバースデーイベントの開催日時・会場をまとめました。セットリストが非公式サイト「Tomoko」に公開されていたものはリンクしています。"
    birthday    = get_birthday(events)
    sections    = build_sections(events)
    valid_count = sum(1 for ev in events if ev.get("date", "").strip())
    return (
        f'<?php\n'
        f'  $title = "{escape_html(title)}";\n'
        f'  $description = "{escape_html(description)}";\n'
        f'  $jsonld_type = "Dataset";\n'
        f'  $about = "{escape_php(member_name)}";\n'
        f'  include $_SERVER[\'DOCUMENT_ROOT\'] . \'/common/header.php\';\n'
        f'?>\n\n'
        f'<main>\n'
        f'<p class="site-title"><a href="/hello-birthday">メンバー一覧に戻る</a></p>\n'
        f'<h1>{escape_html(member_name)}バースデーイベント会場まとめ</h1>\n'
        f'<p>{escape_html(who)}さん{f"（{escape_html(format_date(birthday))}生まれ）" if birthday else ""}のこれまでのバースデーイベントをまとめました。'
        f'非公式サイトのハロプロセトリ検索システム「ToMoKo」にてセットリストが公開されていたものはリンクを貼っています。</p>\n'
        f'{sections}\n\n'
        f'</main>\n'
        f'<?php include $_SERVER[\'DOCUMENT_ROOT\'] . \'/Generated/birthday_generated.php\'; ?>\n'
        f'<?php include $_SERVER[\'DOCUMENT_ROOT\'] . \'/common/birthday_footer.php\'; ?>\n'
    )


def main():
    jst = timezone(timedelta(hours=9))
    today = datetime.now(jst).strftime("%Y/%m/%d")

    print("スプレッドシートを取得中...")
    data = fetch_csv(CSV_URL)

    headers = [h.strip() for h in data[0]]
    missing = [c for c in COLUMNS if c not in headers]
    if missing:
        raise SystemExit(f"CSVに必要な列がありません: {missing}（列: {headers}）")

    venue_maps = fetch_venue_maps(VENUE_CSV_URL)
    yomigana = fetch_yomigana(MASTER_URL)

    # (php_name, member_name) でグループ化
    member_events: dict[tuple, list[dict]] = defaultdict(list)
    for raw in data[1:]:
        if not any(c.strip() for c in raw):
            continue
        raw += [""] * (len(headers) - len(raw))
        row = {headers[i]: raw[i].strip() for i in range(len(headers))}
        php_name    = row.get("php_name", "").strip()
        member_name = row.get("member_name", "").strip()
        if not php_name or not member_name:
            continue
        row["_map"] = venue_maps.get(row.get("venueID", ""), "")
        member_events[(php_name, member_name)].append(row)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    total_members = len(member_events)
    print(f"{total_members}名分のデータを検出、ページ生成中...")

    missing_yomi = sorted({n for _, n in member_events if n not in yomigana})
    if missing_yomi:
        print(f"よみがなマスターに無い名前(よみなしで生成): {', '.join(missing_yomi)}")

    for (php_name, member_name), events in sorted(member_events.items()):
        # テスト用：宮本佳林のみ
        # if php_name != "karin_miyamoto-birth":
        #    continue
        filename = OUTPUT_DIR / f"{php_name}.php"
        php      = build_php(member_name, yomigana.get(member_name, ""), events, today)

        with open(filename, "w", encoding="utf-8") as f:
            f.write(php)

        print(f"  生成: {filename} ({len(events)}件)")

    # main()の中、ページ生成ループの後に追加
    OUTPUT_GENERATED.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_GENERATED, "w", encoding="utf-8") as f:
        f.write(f'<div class="last-update">最終更新日：{today}</div>\n')
        
    print(f"\n完了: {total_members}名 / {sum(len(v) for v in member_events.values())}件処理")


if __name__ == "__main__":
    main()
