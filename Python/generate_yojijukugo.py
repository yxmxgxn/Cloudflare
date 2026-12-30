#!/usr/bin/env python3
"""
ハロ！ステの「四字熟語」コーナーのスプレッドシートを読み取り、
PHPインクルード用のカードフラグメントを生成する

  シート : ハロ！ステ#,公開日,先生,生徒,問数,四字熟語1,四字熟語2,読み1,読み2,
           辞書1,辞書2,動画（コーナーの頭）,備考
    動画  コーナーの頭の時刻付きURL(&t=)。「ハロステ#xxx」のリンク先にする
    辞書  Weblioへのリンク。四字熟語のリンク先にする
    備考  先生・生徒が空の回(#74)だけ、MCの表記に使う

コーナーは終了していて更新は無いので手動実行(1回きり)。
ローカル確認用にCSVファイルのパスも渡せる:
  python Python/generate_yojijukugo.py --csv yoji.csv
"""

import argparse
import csv
import html
import io
import re
from datetime import datetime
from pathlib import Path

from gh_warn import warn
from icons import icon_for_url
from sheets import fetch_text

CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vRz7561uvljVFWp4MIzVkbPsSRvFqXmHKwDp_gbAVW5qPvnBD2uiMk8TvJW2VbMkPwXjqzIXMXV0T80/pub"
    "?gid=0&single=true&output=csv"
)

REPO_ROOT = Path(__file__).resolve().parent.parent  # Python/ の親
OUTPUT_CARDS = REPO_ROOT / "Spreadsheet" / "yojijukugo_cards.php"

TITLE = "ハロステ"


def esc(s: str) -> str:
    return html.escape((s or "").strip())


def val(row: dict, key: str) -> str:
    return (row.get(key) or "").strip()


def fetch_rows(source: str) -> list[dict]:
    """URLでもローカルのCSVパスでも読める"""
    path = Path(source)
    text = path.read_text(encoding="utf-8-sig") if path.exists() else fetch_text(source)
    return list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))


def format_date(s: str) -> str:
    """2014/07/09 → 2014年7月9日"""
    for fmt in ("%Y/%m/%d", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s.strip(), fmt)
            return f"{dt.year}年{dt.month}月{dt.day}日"
        except ValueError:
            continue
    return s.strip()


def episode_no(row: dict) -> int:
    m = re.search(r"\d+", val(row, "ハロ！ステ#"))
    return int(m.group()) if m else 0


def build_pair(row: dict) -> str:
    """先生と生徒を1行に。先生・生徒が空の回は備考のMC表記を出す"""
    teacher, student = val(row, "先生"), val(row, "生徒")
    if teacher or student:
        return (
            f'<span class="yoji-role">先生</span>{esc(teacher)}'
            f'<span class="yoji-sep">／</span>'
            f'<span class="yoji-role">生徒</span>{esc(student)}'
        )
    # 備考「MC 鈴木愛理・譜久村聖（先生・生徒の形式は…）」の括弧書きは落とす
    mc = re.sub(r"[（(].*?[）)]", "", val(row, "備考")).strip()
    if not mc:
        warn(f"#{episode_no(row)} に先生・生徒もMCもありません", title="ハロステ四字熟語")
    return esc(mc)


def build_words(row: dict) -> str:
    items = []
    for n in ("1", "2"):
        word, url, yomi = val(row, f"四字熟語{n}"), val(row, f"辞書{n}"), val(row, f"読み{n}")
        if not word:
            continue
        if url:
            link = f'<a href="{esc(url)}" target="_blank">{esc(word)}</a>'
        else:
            warn(f"#{episode_no(row)} の「{word}」に辞書リンクがありません", title="ハロステ四字熟語")
            link = esc(word)
        if not yomi:
            warn(f"#{episode_no(row)} の「{word}」に読みがありません", title="ハロステ四字熟語")
        # 四字熟語（よみがな）。リンクは四字熟語だけにかける
        reading = f'<span class="yoji-yomi">（{esc(yomi)}）</span>' if yomi else ""
        items.append(f"<li>{link}{reading}</li>")
    return f'<ul class="yoji-words">{"".join(items)}</ul>'


def build_card(row: dict) -> str:
    no = episode_no(row)
    url = val(row, "動画（コーナーの頭）")
    label = f"{TITLE}#{no}"
    if url:
        head = f'{icon_for_url(url, "ic")}<a href="{esc(url)}" target="_blank">{esc(label)}</a>'
    else:
        warn(f"#{no} に動画リンクがありません", title="ハロステ四字熟語")
        head = esc(label)
    return (
        '<div class="card yoji-card">'
        f'<p class="yoji-head">{head}'
        f'<span class="yoji-date">{esc(format_date(val(row, "公開日")))}</span></p>'
        f'<p class="yoji-pair">{build_pair(row)}</p>'
        f"{build_words(row)}"
        "</div>"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=CSV_URL)
    args = parser.parse_args()

    rows = [r for r in fetch_rows(args.csv) if val(r, "ハロ！ステ#")]
    # 古い順。先生・生徒の形式になる前のMC回(#74)だけ特別枠として最後に置く
    rows.sort(key=lambda r: (not (val(r, "先生") or val(r, "生徒")), episode_no(r)))

    body = "\n".join(build_card(r) for r in rows)
    OUTPUT_CARDS.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_CARDS.write_text(body + "\n", encoding="utf-8")
    print(f"生成完了: {OUTPUT_CARDS} ({len(rows)} 回)")


if __name__ == "__main__":
    main()
