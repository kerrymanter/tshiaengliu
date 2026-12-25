#!/usr/bin/env python3
"""Deterministic unit tests for scripts/check_skill.py and scripts/pack_web.py."""

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_skill as cs
import pack_web as pw


class RhythmMetricsTests(unittest.TestCase):
    def test_pure_english_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            cs.rhythm_metrics("Hello world, this is English only.")

    def test_markdown_bullets_headings_and_rules_do_not_inflate_han(self) -> None:
        sample = "# 標題\n---\n右，改動如下。\n- 修正逾時\n- 補齊測試\n未審。\n"
        metrics = cs.rhythm_metrics(sample)
        self.assertEqual(metrics["han"], 17)
        self.assertEqual(metrics["colon_headers"], 0)

    def test_tilde_and_four_backtick_fences_are_stripped(self) -> None:
        tilde_doc = (
            "右，今試改動。\n"
            "~~~python\n"
            "# 此處多用分號；不應計入正文；亦不計長句。\n"
            "x = 1\n"
            "~~~\n"
            "事皆穩便，未審。\n"
        )
        m_tilde = cs.rhythm_metrics(tilde_doc)
        self.assertEqual(m_tilde["semi_per_1k"], 0.0)
        self.assertEqual(m_tilde["han"], 11)

        four_tick_doc = (
            "右，附範例於後。\n"
            "````markdown\n"
            "```python\n"
            "# 內層三反引號後；不應洩漏分號；亦不應膨脹字數。\n"
            "```\n"
            "````\n"
            "今已核畢，未審。\n"
        )
        m_four = cs.rhythm_metrics(four_tick_doc)
        self.assertEqual(m_four["semi_per_1k"], 0.0)
        self.assertEqual(m_four["han"], 12)

    def test_double_backtick_inline_span_and_semicolon_isolation(self) -> None:
        sample = "右，已核 ``a; b; `c`；d``，並無差誤。未審。"
        m = cs.rhythm_metrics(sample)
        self.assertEqual(m["semi_per_1k"], 0.0)
        self.assertEqual(m["han"], 11)

    def test_colon_header_detection(self) -> None:
        for bad in (
            "一、改動明細：今已核畢。\n未審。",
            "一、**改動明細**：今已核畢。\n未審。",
            "一、逾時處理: 今已核畢。\n未審。",
            "一、認證模組超時重試邏輯調整事項：今已核畢。\n未審。",
        ):
            with self.subTest(bad=bad):
                self.assertEqual(cs.rhythm_metrics(bad)["colon_headers"], 1)

        for good in (
            "一、議狀云：「選將練卒，未甚得人。」今且依此施行。\n未審。",
            "一、臣問高文端：「賊中誰人作急？」高文端云：「潞州城內即有郭誼。」",
        ):
            with self.subTest(good=good):
                self.assertEqual(cs.rhythm_metrics(good)["colon_headers"], 0)

    def test_short_draft_semicolon_tolerance(self) -> None:
        one_semi = cs.rhythm_metrics("右，前項已修，無所妨礙；後項待驗，容即續報。未審。")
        two_semi = cs.rhythm_metrics("右，前項已修；次項待驗；後項容即續報。未審。")
        self.assertFalse(cs.semi_exceeds_limit(one_semi, 2.0))
        self.assertTrue(cs.semi_exceeds_limit(two_semi, 2.0))


class AllusionFilterTests(unittest.TestCase):
    def test_rejects_cross_references_and_empty_s1(self) -> None:
        bad_pairs = [
            ("", "《禮記》曰：「完整引文。」"),
            ("「得符事」已見「趙符」注。", "「昌容」事已見「蓬蔂」注。"),
            ("麻衣見曹衣注。", "《漢書》曰：「……」"),
            ("上見圈稱陳留《風俗通》。", "《漢武帝故事》曰：「武帝葬茂陵。」"),
            ("見《論語》。", ""),
            ("「雉尾」具敘事。", "《廣志》曰：「……」"),
            ("並見敘事中。", ""),
            ("同上。", "《周禮》曰：「……」"),
            ("並如前。", ""),
            ("上見屏風事對中。", "下見「合人心」注。"),
            ("《禮記》曰：「世子齒於學。」", "又曰：「凡入學以齒。」「問豎」見「三至」注。"),
            ("衛恆《四體書勢》曰：「字有六義，其義見六書注中。」", "鮑昭《飛白書勢》曰：「超工八法，盡奇六文。」"),
            ("《漢書》曰：「白衣尚書。」", "時人號曰：「白衣尚書。『文劍』已見上。」"),
        ]
        for s1, s2 in bad_pairs:
            with self.subTest(s1=s1, s2=s2):
                self.assertFalse(cs.is_clean_allusion(s1, s2))

    def test_accepts_complete_classical_allusions_including_narrative_jian_and_trailing_notes(self) -> None:
        good_pairs = [
            (
                "《漢書》曰：「伏見吏部尚書，清直守法。」",
                "《禮記》曰：「規矩誠設，不可欺以方圓。」",
            ),
            (
                "《神仙傳》曰：「衛叔卿常乘雲，駕白鹿。見漢武帝，將臣之。」",
                "《列仙傳》曰：「呼子先者，漢中關下卜師。」",
            ),
            (
                "《左傳》曰：「趙宣子田於首山，舍翳桑。見靈轍餓，食之。」",
                "《左傳》曰：「鳥獸之肉，不登於俎。」",
            ),
            (
                "《漢書》曰：「東方朔為郎，伏日詔賜諸郎肉。」",
                "《史記》曰：「張子房始所見下邳圯上老父與太公書者，後十三年，果見穀城山下黃石。」",
            ),
            (
                "范曄《後漢書》曰：「尚書陳忠上疏薦劉愷曰：『伏見前司徒劉愷，頻歷二司，舉動得禮。』」",
                "《晉中興書》曰：「桓溫上疏薦譙秀曰：『九服知化。』」",
            ),
            (
                "《管子》曰：「市者，貨之準也，是故百貨賤則百利得。」已見敘事。",
                "左思《蜀都賦》曰：「市廛所會，萬商之川。」",
            ),
            (
                "《吳越春秋》曰：「燭曰：『善哉！銜金鐵之英，吐銀錫之精。』」已見上。",
                "曹植《七啟》曰：「錯以荊山之玉。」",
            ),
            (
                "《毛詩》曰：「葛屨五兩，冠緌雙止。」",
                "《漢書》：「江充召見上，衣紗縠單衣，冠禪纚步搖冠。」",
            ),
        ]
        for s1, s2 in good_pairs:
            with self.subTest(s1=s1):
                self.assertTrue(cs.is_clean_allusion(s1, s2))


class RepoAndCLITests(unittest.TestCase):
    def test_check_repo_passes_on_live_repo(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            errs = cs.check_repo("prebuilt")
        self.assertEqual(errs, [])
        self.assertIn("OK (prebuilt)", buf.getvalue())

    def test_check_repo_catches_injected_defects_under_optimized_python(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp) / "repo"
            tmp_root.mkdir()
            for rel in ("SKILL.md", "README.md", "prebuilt", "references", "docs", "allusions", "raw", "scripts", "agents"):
                src = ROOT / rel
                dst = tmp_root / rel
                if src.is_dir():
                    shutil.copytree(src, dst)
                else:
                    shutil.copy2(src, dst)
            # Inject defects: stale char_count, missing TOC, broken anchor, stale guide stats, fabricated quote
            idx_path = tmp_root / "prebuilt/_meta/corpus_index.json"
            idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
            idx_data[0]["char_count"] = 999999
            idx_path.write_text(json.dumps(idx_data, ensure_ascii=False, indent=2), encoding="utf-8")

            guide_path = tmp_root / "prebuilt/風格DNA.md"
            guide_text = guide_path.read_text(encoding="utf-8")
            guide_text = guide_text.replace("(#一四體路由與優先序)", "(#不存在的錨點)", 1)
            guide_text = guide_text.replace("100 篇 / 21,930 字", "99 篇 / 99,999 字", 1)
            guide_text = guide_text.replace("「令早滅卻殘虜」", "「此句絕非李德裕原文」", 1)
            guide_path.write_text(guide_text, encoding="utf-8")

            proc = subprocess.run(
                [
                    sys.executable,
                    "-O",
                    "-c",
                    (
                        "import sys; from pathlib import Path; "
                        f"sys.path.insert(0, {str(SCRIPTS_DIR)!r}); "
                        "import check_skill as cs; "
                        f"errs = cs.check_repo('prebuilt', root=Path({str(tmp_root)!r})); "
                        "print('\\n'.join(errs)); "
                        "sys.exit(1 if errs else 0)"
                    ),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("stale char_count", proc.stdout)
            self.assertIn("broken TOC anchor", proc.stdout)
            self.assertIn("stale stats in prebuilt/風格DNA.md", proc.stdout)
            self.assertIn("table quote not found verbatim", proc.stdout)

    def test_check_style_handles_missing_file_and_stdin(self) -> None:
        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            rc = cs.check_style("/nonexistent/path/tshiaengliu_missing.txt")
        self.assertEqual(rc, 2)
        self.assertIn("cannot read", err_buf.getvalue())

        good_proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "check_skill.py"), "--style", "-"],
            input="右，今已查明此事，並無差誤。望便依此施行，即得穩便。未審。",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(good_proc.returncode, 0)
        self.assertIn("avg_clause=", good_proc.stdout)

        ldy_quote_proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "check_skill.py"),
                "--style",
                str(ROOT / "raw/李德裕/公卿集議須便施行其中有未盡處須更令分析聞奏謹具一一如後狀.md"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ldy_quote_proc.returncode, 0)
        self.assertIn("colon_headers=0", ldy_quote_proc.stdout)

        bad_proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "check_skill.py"), "--style", "-"],
            input="一、詳情如下：此段故意連寫極長無停頓之現代長句並夾帶多處分號；再連寫另一極長無停頓之現代長句；終致節奏全面超標。",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(bad_proc.returncode, 1)

    def test_search_allusion_validation(self) -> None:
        for bad_kw, bad_limit in (("", 5), ("   ", 5), ("規矩", 0)):
            with self.subTest(kw=bad_kw, limit=bad_limit):
                err_buf = io.StringIO()
                with contextlib.redirect_stderr(err_buf):
                    rc = cs.search_allusion(bad_kw, limit=bad_limit)
                self.assertEqual(rc, 2)

        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf):
            rc = cs.search_allusion("規矩", limit=3)
        self.assertEqual(rc, 0)
        self.assertIn("clean matches for '規矩'", out_buf.getvalue())

    def test_stats_excludes_flagged_appendix_and_uses_sliding_bigrams(self) -> None:
        groups, warnings = cs.load_index_groups(ROOT / "prebuilt/_meta/corpus_index.json", include_excluded=False)
        self.assertEqual(warnings, [])
        all_rels = {rel for docs in groups.values() for rel, _ in docs}
        self.assertNotIn("李德裕/李靖傳事狀.md", all_rels)
        self.assertEqual(set(groups.keys()), set(cs.VALID_REGISTERS))

        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf):
            cs.print_stats("prebuilt")
        stats_out = out_buf.getvalue()
        self.assertIn("=== 六朝駢論 (3 篇", stats_out)
        self.assertIn("=== 子類：四六駢文·論事陳情 (5 篇", stats_out)
        self.assertIn("臣等:", stats_out)
        self.assertNotIn("李德裕/進任畹李丕與臣狀共三道密狀.md", stats_out)
        self.assertNotIn("崔致遠/奏李楷已下參軍等狀.md", stats_out)


class PackWebTests(unittest.TestCase):
    def test_pack_web_creates_clean_four_register_zip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / "tshiaengliu-web.zip"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                errs = pw.pack_web(str(zip_path), root=ROOT)
            self.assertEqual(errs, [])
            self.assertTrue(zip_path.is_file())

            with zipfile.ZipFile(zip_path, "r") as zf:
                names = zf.namelist()
                self.assertLessEqual(len(names), cs.MAX_WEB_FILES)
                self.assertFalse(any("陸贄" in name for name in names))
                web_skill = zf.read("SKILL.md").decode("utf-8")
                web_core = zf.read("prebuilt/風格DNA.md").decode("utf-8")
                web_ext = zf.read("prebuilt/擴充語體.md").decode("utf-8")
                self.assertIn("name: tshiaengliu", web_skill)
                self.assertIn("compatibility:", web_skill)
                self.assertNotIn("陸贄", web_core)
                self.assertNotIn("駢散", web_core)
                self.assertNotIn("scripts/", web_core)
                self.assertNotIn("陸贄", web_ext)
                self.assertNotIn("駢散", web_ext)
                self.assertIn("- [一、核心語體與優先序](#一核心語體與優先序)", web_core)
                self.assertIn("- [三、四六駢文", web_core)
                self.assertIn("(#三四六駢文", web_core)
                self.assertTrue(cs.has_toc_near_top(web_core))
                self.assertEqual(cs.check_toc_anchors(web_core), [])

                for doc_name in ("SKILL.md", "prebuilt/風格DNA.md", "prebuilt/擴充語體.md"):
                    doc_text = zf.read(doc_name).decode("utf-8")
                    for ref in cs.extract_local_paths(doc_text):
                        self.assertIn(ref, names, f"{doc_name} references missing file {ref}")

    def test_pack_web_prefers_distilled_and_validates_malformed_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp) / "repo"
            tmp_root.mkdir()
            for rel in ("SKILL.md", "prebuilt", "allusions", "raw"):
                src = ROOT / rel
                dst = tmp_root / rel
                if src.is_dir():
                    shutil.copytree(src, dst)
                else:
                    shutil.copy2(src, dst)
            shutil.copytree(tmp_root / "prebuilt", tmp_root / "distilled")
            dist_guide = tmp_root / "distilled/風格DNA.md"
            dist_guide.write_text(
                dist_guide.read_text(encoding="utf-8").replace("軍機便箋", "重蒸餾便箋", 1),
                encoding="utf-8",
            )
            zip_path = Path(tmp) / "web-distilled.zip"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                errs = pw.pack_web(str(zip_path), root=tmp_root)
            self.assertEqual(errs, [])
            self.assertIn("(distilled)", buf.getvalue())
            with zipfile.ZipFile(zip_path, "r") as zf:
                self.assertIn("重蒸餾便箋", zf.read("prebuilt/風格DNA.md").decode("utf-8"))

            # Malformed 2-column CSV row returns error cleanly without crashing
            bad_csv = tmp_root / "allusions/01_天象日月.csv"
            bad_csv.write_text(bad_csv.read_text(encoding="utf-8") + "【殘列】,\n", encoding="utf-8")
            errs_bad = pw.pack_web(str(Path(tmp) / "web-bad.zip"), root=tmp_root)
            self.assertTrue(any("malformed row" in e for e in errs_bad))


if __name__ == "__main__":
    unittest.main()
