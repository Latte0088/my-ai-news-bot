"""page_generator.py のユニットテスト（描画・ハイライト・エスケープ・著作権ガード）。"""

from page_generator import render_day, render_index, render_weekly

SENTINEL = "SENTINEL_BODY_TEXT_DO_NOT_RENDER"


def _item(title, importance, **overrides):
    base = {
        "title": title,
        "url": f"https://example.com/{abs(hash(title)) % 10000}",
        "source": "Zenn",
        "category": "AI",
        "summary": f"{title}の要約です",
        "importance": importance,
    }
    base.update(overrides)
    return base


def _day():
    return {
        "date": "2026-11-15",
        "tech": [
            _item("重大な技術ニュース", 5, body=SENTINEL),
            _item("普通の技術ニュース", 3),
        ],
        "interest": [
            _item("注目の関心ニュース", 4),
            _item("軽い関心ニュース", 2),
        ],
    }


def test_render_index_contains_titles_and_summaries():
    html = render_index(_day(), ["2026-11-15", "2026-11-14"])
    for title in ("重大な技術ニュース", "普通の技術ニュース", "注目の関心ニュース", "軽い関心ニュース"):
        assert title in html
        assert f"{title}の要約です" in html
    assert "2026-11-15" in html
    # 過去ニュースは日付ごとのリンク（最新日はトップ自体なので含まない）
    assert 'href="archive/2026-11-14.html"' in html
    assert 'href="archive/2026-11-15.html"' not in html


def test_summary_rendered_as_bullets():
    day = _day()
    day["tech"] = [_item("箇条書きニュース", 3, summary="要点の1つ目です\n・要点の2つ目です\n要点の3つ目です")]
    html = render_index(day, [])
    assert html.count("<li>") == 3
    assert "<li>要点の1つ目です</li>" in html
    # 行頭の箇条書き記号は除去される
    assert "<li>・要点の2つ目です</li>" not in html
    assert "<li>要点の2つ目です</li>" in html


def test_tip_box_rendered_when_present():
    day = _day()
    day["interest"] = [_item("実践ニュース", 3, tip="今日から試せる具体的な行動です")]
    html = render_index(day, [])
    assert "今日から試せること" in html
    assert "今日から試せる具体的な行動です" in html
    assert 'class="tip"' in html


def test_summary_single_line_stays_paragraph():
    html = render_index(_day(), [])
    assert "<li>" not in html


def test_article_links_open_in_new_tab():
    html = render_index(_day(), ["2026-11-15"])
    # 記事リンクは新しいタブで開く（サイト内リンクには付けない）
    assert 'target="_blank" rel="noopener noreferrer"' in html
    assert '<a href="dashboard/" target=' not in html


def test_render_index_highlight_section():
    html = render_index(_day(), ["2026-11"])
    start = html.index('<section id="highlight">')
    end = html.index("</section>", start)
    highlight = html[start:end]
    # 重要度4以上だけがハイライトに入る
    assert "重大な技術ニュース" in highlight
    assert "注目の関心ニュース" in highlight
    assert "普通の技術ニュース" not in highlight
    assert "軽い関心ニュース" not in highlight


def test_render_index_no_duplicate_items():
    # 注目のニュース（重要度4以上）に載った記事が下のセクションで重複しないこと
    day = {
        "date": "2026-11-15",
        "tech": [
            _item("技術A", 5, url="https://example.com/tech-a"),
            _item("技術B", 3, url="https://example.com/tech-b"),
        ],
        "interest": [
            _item("関心A", 4, url="https://example.com/int-a"),
            _item("関心B", 2, url="https://example.com/int-b"),
        ],
    }
    html = render_index(day, [])
    for url in ("https://example.com/tech-a", "https://example.com/tech-b",
                "https://example.com/int-a", "https://example.com/int-b"):
        assert html.count(url) == 1


def test_render_index_escapes_html():
    day = _day()
    day["tech"] = [_item('<script>alert("x")</script>', 5)]
    html = render_index(day, [])
    assert '<script>alert("x")</script>' not in html
    assert "&lt;script&gt;" in html


def test_render_index_empty_state():
    html = render_index(None, [])
    assert "まだニュースがありません" in html


def test_render_weekly_collects_highlights_only():
    days = [
        ("2026-11-15", _day()),
        ("2026-11-14", {"date": "2026-11-14", "tech": [_item("前日の注目ニュース", 4)], "interest": []}),
    ]
    html = render_weekly("2026-W46", days)
    # 重要度4以上だけが集約される
    assert "重大な技術ニュース" in html
    assert "注目の関心ニュース" in html
    assert "前日の注目ニュース" in html
    assert "普通の技術ニュース" not in html
    assert "軽い関心ニュース" not in html
    # 期間ラベルと著作権ガード
    assert "2026年11月9日" in html
    assert SENTINEL not in html


def test_render_index_weekly_nav():
    html = render_index(_day(), ["2026-11-15"], weeks=[("2026-W46", "11/9〜11/15")])
    assert 'href="weekly/2026-W46.html"' in html
    assert "週まとめ" in html


def _weekly_section(html: str) -> str:
    start = html.index('<section id="weekly">')
    end = html.index("</section>", start)
    return html[start:end]


def test_weekly_archive_grouped_by_year_and_month():
    # 週まとめも年→月の階層になり、年・月とも新しい順に並ぶ
    weeks = [
        ("2026-W51", "12/14〜12/20"),
        ("2026-W50", "12/7〜12/13"),
        ("2026-W46", "11/9〜11/15"),
        ("2025-W52", "12/22〜12/28"),
    ]
    html = render_index(_day(), ["2026-12-20"], weeks=weeks)
    section = _weekly_section(html)
    assert "<h2>🗓 週まとめ</h2>" in section
    # 年セクションは新しい順
    assert section.index("<summary>2026年</summary>") < section.index("<summary>2025年</summary>")
    # 月セクションのラベル（週数つき）。2026年内では12月→11月の順
    assert "12月（2週分）" in section
    assert "11月（1週分）" in section
    assert "12月（1週分）" in section  # 2025年12月
    assert section.index("12月（2週分）") < section.index("11月（1週分）")
    # 全ての週リンクと期間ラベルが残っている
    for key, label in weeks:
        assert f'href="weekly/{key}.html"' in section
        assert f"{key}（{label}）" in section
    # 同じ月の中では週が新しい順に並ぶ
    assert section.index('href="weekly/2026-W51.html"') < section.index('href="weekly/2026-W50.html"')


def test_weekly_archive_closed_by_default():
    # 年セクションは常に閉じ、開いているのは直近の月だけ（過去アーカイブと同じ方針）
    weeks = [("2026-W51", "12/14〜12/20"), ("2026-W46", "11/9〜11/15"), ("2025-W52", "12/22〜12/28")]
    html = render_index(_day(), ["2026-12-20"], weeks=weeks)
    section = _weekly_section(html)
    for year in ("2026", "2025"):
        assert f"<details>\n<summary>{year}年</summary>" in section
    assert "<details open>\n<summary>" not in section
    assert section.count("<details open>") == 1
    # 開いているのは直近（2026年12月）の月セクション
    assert section.index("<details open>") < section.index("12月（1週分）")
    assert section.index("12月（1週分）") < section.index("11月（1週分）")


def test_weekly_archive_no_next_year_placeholder():
    # 週まとめには翌年の空セクションを作らない（実績のある週だけの階層）
    html = render_index(_day(), ["2026-12-20"], weeks=[("2026-W51", "12/14〜12/20")])
    section = _weekly_section(html)
    assert "<summary>2027年</summary>" not in section
    assert "まだ記事がありません" not in section


def test_weekly_archive_absent_without_weeks():
    html = render_index(_day(), ["2026-11-15"])
    assert '<section id="weekly">' not in html


def test_past_archive_grouped_by_year_and_month():
    # 年をまたぐデータ: 年セクション→月セクションの階層になり、年・月とも新しい順
    day = dict(_day(), date="2026-01-05")
    dates = ["2026-01-05", "2026-01-03", "2025-12-20", "2025-12-01", "2025-11-15"]
    html = render_index(day, dates)
    assert '<section id="archive">' in html
    assert "<h2>🗂 過去のニュース</h2>" in html
    # 年セクションは新しい順（先に用意した翌年2027が先頭）
    assert html.index("<summary>2027年</summary>") < html.index("<summary>2026年</summary>")
    assert html.index("<summary>2026年</summary>") < html.index("<summary>2025年</summary>")
    # 月セクションのラベル（件数つき）。2025年内では12月→11月の順
    assert "1月（1日分）" in html
    assert "12月（2日分）" in html
    assert "11月（1日分）" in html
    assert html.index("12月（2日分）") < html.index("11月（1日分）")
    # 2026年セクションが2025年セクションより前にある
    assert html.index("1月（1日分）") < html.index("12月（2日分）")
    # 全ての過去日のリンクがあり、最新日は含まれない
    for d in ("2026-01-03", "2025-12-20", "2025-12-01", "2025-11-15"):
        assert f'href="archive/{d}.html"' in html
    assert 'href="archive/2026-01-05.html"' not in html


def test_past_archive_month_days_descending():
    # 同じ月の中では日付が新しい順に並ぶ
    day = dict(_day(), date="2026-12-04")
    html = render_index(day, ["2026-12-04", "2026-12-01", "2026-12-03", "2026-12-02"])
    positions = [html.index(f'href="archive/2026-12-0{d}.html"') for d in (3, 2, 1)]
    assert positions == sorted(positions)


def test_past_archive_only_latest_month_open():
    # detailsは直近の月だけ open で、年セクションも含めそれ以外は畳まれている
    day = dict(_day(), date="2026-01-05")
    html = render_index(day, ["2026-01-05", "2026-01-03", "2025-12-20"])
    start = html.index('<section id="archive">')
    end = html.index("</section>", start)
    archive = html[start:end]
    assert archive.count("<details open>") == 1
    # 閉じた details は年3つ（2027・2026・2025）と2025年12月の計4つ
    assert archive.count("<details>") == 4
    # 開いているのは直近（2026年1月）のセクション
    assert archive.index("<details open>") < archive.index("1月（1日分）")
    assert archive.index("1月（1日分）") < archive.index("12月（1日分）")


def test_past_archive_year_sections_closed_by_default():
    # 年セクションは details で、常に閉じた状態（openなし）で描画される
    day = dict(_day(), date="2026-01-05")
    html = render_index(day, ["2026-01-05", "2026-01-03", "2025-12-20"])
    start = html.index('<section id="archive">')
    end = html.index("</section>", start)
    archive = html[start:end]
    for year in ("2027", "2026", "2025"):
        assert f"<details>\n<summary>{year}年</summary>" in archive
    assert "<details open>\n<summary>" not in archive


def test_past_archive_next_year_placeholder():
    # 最新日の翌年（2027年）の階層が、記事が無くても先に表示される
    day = dict(_day(), date="2026-12-21")
    html = render_index(day, ["2026-12-21", "2026-12-20"])
    start = html.index('<section id="archive">')
    end = html.index("</section>", start)
    archive = html[start:end]
    assert "<summary>2027年</summary>" in archive
    assert "まだ記事がありません" in archive
    # 翌年セクションは年リストの先頭（2026年より前）に来る
    assert archive.index("<summary>2027年</summary>") < archive.index("<summary>2026年</summary>")
    # 2027年側には月のリンクが無い
    assert 'href="archive/2027-' not in archive


def test_past_archive_next_year_with_articles():
    # 翌年の記事が実際にある場合はプレースホルダではなく月セクションになる
    day = dict(_day(), date="2027-01-10")
    html = render_index(day, ["2027-01-10", "2027-01-03", "2026-12-20"])
    start = html.index('<section id="archive">')
    end = html.index("</section>", start)
    archive = html[start:end]
    assert "<summary>2027年</summary>" in archive
    # プレースホルダはさらに翌年（2028年）分だけに出る
    assert archive.count("まだ記事がありません") == 1
    assert 'href="archive/2027-01-03.html"' in archive
    # 直近の月（2027年1月）だけが open
    assert archive.count("<details open>") == 1
    assert archive.index("<details open>") < archive.index("1月（1日分）")


def test_past_archive_absent_when_no_past_dates():
    html = render_index(_day(), ["2026-11-15"])
    assert '<section id="archive">' not in html
    assert "過去のニュース" not in html


def test_render_day_page():
    html = render_day("2026-11-15", _day(), "2026-11-14", None)
    assert "2026-11-15" in html
    assert "重大な技術ニュース" in html
    assert 'href="../index.html"' in html
    # 前の日へのリンクがあり、次の日（None）は出ない
    assert 'href="2026-11-14.html"' in html
    assert "→" not in html


def test_copyright_guardrail_extra_fields_not_rendered():
    # 許可フィールド以外のデータ（本文など）は生成ページに出力されない
    html = render_index(_day(), ["2026-11-15"])
    assert SENTINEL not in html

    day_html = render_day("2026-11-15", _day(), None, None)
    assert SENTINEL not in day_html
    assert "重大な技術ニュース" in day_html
