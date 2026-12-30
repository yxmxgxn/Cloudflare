#!/usr/bin/env python3
"""
ハロ！ステの「思い出ディクショナリー」のスプレッドシートを読み取り、
50音表(マス目)と一覧表のPHPフラグメントを生成する

  シート : 公開日,ハロ！ステ#,選んだ人,キーワード,頭文字,動画（コーナーの頭）
    頭文字    50音表のどのマスに入れるかを決める(あ〜わ。濁音・小書きは清音で入れてある)
    ハロ！ステ# 空の回は公開日で動画リンクのラベルにする

  50音表 : 右から あ か さ た な は ま や ら わ、上から あ い う え お(縦書きの50音図と同じ並び)。
           HTMLは左から並べるので、列を わ→あ の順に書き出す。
  一覧表 : 頭文字・キーワード・メンバー・動画を公開日の古い順に並べる。

コーナーの更新は止まっているので手動実行。
ローカル確認用にCSVファイルのパスも渡せる:
  python Python/generate_omoide_dictionary.py --csv dict.csv
"""

import argparse
import csv
import html
import io
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from gh_warn import warn
from icons import icon_for_url
from sheets import fetch_text

CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vRz7561uvljVFWp4MIzVkbPsSRvFqXmHKwDp_gbAVW5qPvnBD2uiMk8TvJW2VbMkPwXjqzIXMXV0T80/pub"
    "?gid=1949012607&single=true&output=csv"
)

REPO_ROOT = Path(__file__).resolve().parent.parent  # Python/ の親
OUTPUT_GRID = REPO_ROOT / "Spreadsheet" / "omoide_dictionary_grid.php"
OUTPUT_LIST = REPO_ROOT / "Spreadsheet" / "omoide_dictionary_list.php"

TITLE = "ハロステ"

# 50音表。ROWS が上から、COLS が番組の表と同じく右から左への列順(あ行が右端)。
# 空の文字は番組の表でも空きマス(や行のい・え、わ行のあ以外)。
COLS = ["あ", "か", "さ", "た", "な", "は", "ま", "や", "ら", "わ"]
GRID = {
    "あ": "あいうえお",
    "か": "かきくけこ",
    "さ": "さしすせそ",
    "た": "たちつてと",
    "な": "なにぬねの",
    "は": "はひふへほ",
    "ま": "まみむめも",
    "や": "や　ゆ　よ",
    "ら": "らりるれろ",
    "わ": "わ　　　　",
}

# 番組の表でマスの幅に合わせて折り返されている箇所。シートのキーワードには改行が無いので、
# 画面の見た目に合わせてここで改行位置を決める(無いものは折り返さない)。
BREAKS = {
    "One・Two・Three": ["One・", "Two・", "Three"],
    "初ツアー": ["初", "ツアー"],
    "長野公演": ["長野", "公演"],
    "サイリウム": ["サイ", "リウム"],
    "Mr.Moonlight 〜愛のビッグバンド〜": ["Mr.", "Moonlight", "〜愛のビッグ", "バンド〜"],
    "日本武道館": ["日本", "武道館"],
    "チームワーク": ["チーム", "ワーク"],
    "女子かしまし物語": ["女子", "かしまし", "物語"],
    "イマココカラ": ["イマ", "ココ", "カラ"],
    "ユニット": ["ユニ", "ット"],
    "娘。最高": ["娘。", "最高"],
    "フォーメーションダンス": ["フォー", "メー", "ション", "ダンス"],
    "ぬくもり": ["ぬく", "もり"],
    "つんく♂": ["つん", "く♂"],
    "ステージ": ["ステ", "ージ"],
    "グローバル": ["グロ", "ーバル"],
    "レコーディング": ["レコー", "ディ", "ング"],
    "メンバーカラー": ["メンバー", "カラー"],
    "デビュー": ["デビ", "ュー"],
    "横浜アリーナ": ["横浜", "アリ", "ーナ"],
    "モーニング娘。": ["モー", "ニング", "娘。"],
    "残りの時間": ["残りの", "時間"],
    "そうだ！We're ALIVE": ["そうだ！", "We're", "ALIVE"],
    "音楽の喜怒哀楽": ["音楽の", "喜怒哀楽"],
}


def esc(s: str) -> str:
    return html.escape((s or "").strip(), quote=True)


def val(row: dict, key: str) -> str:
    return (row.get(key) or "").strip()


def fetch_rows(source: str) -> list[dict]:
    path = Path(source)
    text = path.read_text(encoding="utf-8-sig") if path.exists() else fetch_text(source)
    return list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))


def date_key(s: str) -> str:
    for fmt in ("%Y/%m/%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s.strip()


def video_label(row: dict) -> str:
    """動画リンクの表示: ハロステ#xxx、番号が無い回は yyyy/mm/dd"""
    m = re.search(r"\d+", val(row, "ハロ！ステ#"))
    if m:
        return f"{TITLE}#{m.group()}"
    return date_key(val(row, "公開日")).replace("-", "/")


def lines_of(keyword: str) -> list[str]:
    return BREAKS.get(keyword) or [keyword]


def font_scale(lines: list[str]) -> float:
    """マス幅に対する文字サイズの比率。折り返し後の一番長い行と行数に収まる大きさにする"""
    def width(s: str) -> float:
        return sum(1.0 if unicodedata.east_asian_width(c) in "WFA" else 0.55 for c in s)

    longest = max(width(s) for s in lines)
    return round(min(0.40, 0.82 / longest, 0.82 / (len(lines) * 1.15)), 3)


def build_grid(by_kana: dict[str, dict]) -> str:
    rows_html = []
    for r in range(5):
        cells = []
        # 左から わ → あ の順に書き出す(番組の表と同じく、あ行が右端)
        for col in reversed(COLS):
            kana = GRID[col][r]
            row = by_kana.get(kana) if kana != "　" else None
            if not row:
                cells.append('<td><div class="omoide-box"><span class="omoide-cell omoide-empty"></span></div></td>')
                continue
            kw = val(row, "キーワード")
            lines = lines_of(kw)
            text = "<br>".join(esc(s) for s in lines)
            cells.append(
                '<td><div class="omoide-box">'
                f'<button type="button" class="omoide-cell" style="--fs:{font_scale(lines)}"'
                f' data-kana="{esc(kana)}" data-keyword="{esc(kw)}"'
                f' data-member="{esc(val(row, "選んだ人"))}"'
                f' data-url="{esc(val(row, "動画（コーナーの頭）"))}"'
                f' aria-label="{esc(kana)} {esc(kw)}">{text}</button>'
                "</div></td>"
            )
        rows_html.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join(rows_html)


def member_html(members: str) -> str:
    """メンバー欄。「・」の後ろだけで折り返せるよう、名前ごとに折り返し禁止で包む。
    長すぎる名前(モーニング娘。'18など)は包まず、列幅に合わせて折り返させる"""
    names = [n.strip() for n in members.split("・") if n.strip()]
    parts = [
        f'<span class="omoide-nm">{esc(n)}</span>' if len(n) <= 6 else esc(n)
        for n in names
    ]
    return "・<wbr>".join(parts)


def keyword_html(keyword: str) -> str:
    """キーワード欄。スペースの位置でだけ折り返せるようにする(Mr.Moonlight / 〜愛のビッグバンド〜 の2行)"""
    return " ".join(f'<span class="omoide-nm">{esc(w)}</span>' for w in keyword.split())


def build_list(rows: list[dict]) -> str:
    out = []
    for row in rows:
        url = val(row, "動画（コーナーの頭）")
        label = video_label(row)
        link = (
            f'{icon_for_url(url, "ic")}<a href="{esc(url)}" target="_blank">{esc(label)}</a>'
            if url
            else esc(label)
        )
        out.append(
            "<tr>"
            f"<td>{esc(val(row, '頭文字'))}</td>"
            f"<td>{keyword_html(val(row, 'キーワード'))}</td>"
            f"<td>{member_html(val(row, '選んだ人'))}</td>"
            f"<td>{link}</td>"
            "</tr>"
        )
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=CSV_URL)
    args = parser.parse_args()

    rows = [r for r in fetch_rows(args.csv) if val(r, "キーワード")]
    rows.sort(key=lambda r: date_key(val(r, "公開日")))  # 古い順

    by_kana: dict[str, dict] = {}
    for r in rows:
        kana = val(r, "頭文字")
        if kana in by_kana:
            warn(f"頭文字「{kana}」が重複しています: {val(by_kana[kana], 'キーワード')} / {val(r, 'キーワード')}", title="思い出ディクショナリー")
            continue
        if not any(kana in cells for cells in GRID.values()):
            warn(f"頭文字「{kana}」の入るマスがありません（{val(r, 'キーワード')}）", title="思い出ディクショナリー")
            continue
        by_kana[kana] = r

    OUTPUT_GRID.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GRID.write_text(build_grid(by_kana) + "\n", encoding="utf-8")
    OUTPUT_LIST.write_text(build_list(rows) + "\n", encoding="utf-8")
    print(f"生成完了: マス {len(by_kana)} / 一覧 {len(rows)} 件")


if __name__ == "__main__":
    main()
