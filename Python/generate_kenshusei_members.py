#!/usr/bin/env python3
"""
ハロプロ研修生ブログ インデックスの名簿(data/kenshusei-members.json)を、スプレッドシートから書き出す。

  シート: ID,name,yomi,slug,birth,join,finish,group,order
    ID     KS001… 研修生になった年でまとめ、その中を生年月日順に振る。名簿はこの順に並べる
    yomi   カタカナのよみ(「ヨシダ ヒカリ」)
    slug   helloproject.com のプロフィールURLの名前(hikari_yoshida)。ページの ?m= にも使う
    birth  生年月日 / join 研修生になった年月 / finish 研修を終えた日(空ならいまの研修生)
    group  研修を終えて入ったグループ(helloproject.com のディレクトリ名。angerme など)
    order  公式の研修生一覧での並び(確認用。ここでは使わない)

公式プロフィールのURLは、いまの研修生なら helloprokenshusei/{slug}/、グループに入った人なら
{group}/{slug}/。グループに入らずに研修を終えた人は空。

ローカル確認用に CSV のパスも渡せる:
  python Python/generate_kenshusei_members.py --csv members.csv
"""

import argparse
import csv
import io
import json
import sys
import urllib.request
from pathlib import Path

from gh_warn import warn

CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vSYqDr5eT2ajUCH6ujaC4E1BwVF1cAn7Ahy_Oq60o19U7BFm4vz0GQMKQt5jZZ-Cvk2Q1SzucCuMYAI/pub"
    "?gid=0&single=true&output=csv"
)
REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT = REPO_ROOT / "data" / "kenshusei-members.json"
PROFILE = "https://helloproject.com/{dir}/{slug}/"


def fetch_csv(source: str) -> list[dict]:
    path = Path(source)
    if path.exists():
        content = path.read_text(encoding="utf-8-sig")
    else:
        with urllib.request.urlopen(source, timeout=30) as res:
            content = res.read().decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(content)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=CSV_URL)
    a = ap.parse_args()

    rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in fetch_csv(a.csv)]
    rows = [r for r in rows if r.get("ID") and r.get("name")]
    if not rows:
        warn("名簿のシートが1行も読めなかった。前の名簿のまま止める", title="研修生名簿")
        return 1
    rows.sort(key=lambda r: r["ID"])

    members, seen = [], set()
    for r in rows:
        if r["name"] in seen:
            warn(f'{r["ID"]} {r["name"]} が重複している。後の行は使わない', title="研修生名簿")
            continue
        seen.add(r["name"])
        slug, group, active = r.get("slug", ""), r.get("group", ""), not r.get("finish")
        if active and group:
            warn(f'{r["ID"]} {r["name"]} は group があるのに finish が空', title="研修生名簿")
        if active:
            url = PROFILE.format(dir="helloprokenshusei", slug=slug) if slug else ""
        else:
            url = PROFILE.format(dir=group, slug=slug) if slug and group else ""
        members.append({
            "slug": slug, "name": r["name"], "kana": r.get("yomi", ""), "active": active, "url": url,
            "birth": r.get("birth", ""), "join": r.get("join", ""),
            "finish": r.get("finish", ""), "group": group,
        })

    # 1人1行(差分が読みやすいように)
    text = '{"members":[\n' + ",\n".join(json.dumps(m, ensure_ascii=False) for m in members) + "\n]}\n"
    if OUTPUT.exists() and OUTPUT.read_text(encoding="utf-8") == text:
        print(f"変更なし({len(members)}人)")
        return 0
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"{len(members)}人(いまの研修生 {sum(m['active'] for m in members)}人)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
