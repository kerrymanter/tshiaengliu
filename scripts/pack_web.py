#!/usr/bin/env python3
"""Packager for the Gemini Web App 4-register skill ZIP (tshiaengliu-web)."""

import argparse
import csv
import io
import re
import sys
import zipfile
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from check_skill import (
    MAX_WEB_BYTES,
    MAX_WEB_FILES,
    MAX_WEB_NESTING,
    MAX_WEB_SKILL_BYTES,
    ROOT,
    check_toc_anchors,
    extract_local_paths,
    is_clean_allusion,
    replace_once,
)

RAW_EXEMPLAR_RE = re.compile(r"`(raw/[^`]+\.md)`")


def _extract_section(text: str, heading: str, next_heading: str | None = None) -> str:
    if heading not in text:
        raise ValueError(f"missing section heading: {heading}")
    body = text.split(heading, 1)[1]
    if next_heading is not None:
        if next_heading not in body:
            raise ValueError(f"missing following heading: {next_heading}")
        body = body.split(next_heading, 1)[0]
    return body


def _resolve_source_dir(root: Path, target_dir: str | None) -> str:
    if target_dir is not None:
        return target_dir
    return "distilled" if (root / "distilled/風格DNA.md").is_file() else "prebuilt"


def _extract_web_exemplar_groups(skill_text: str, ext_text: str) -> list[list[str]]:
    sec1 = _extract_section(skill_text, "## 一、", "## 二、")
    core_blocks = re.split(r"(?m)^\d+\.\s+", sec1)[1:]
    if len(core_blocks) < 3:
        raise ValueError(f"could not parse core register blocks from SKILL.md (got {len(core_blocks)})")
    ext_s2 = _extract_section(ext_text, "## 二、", "## 三、")
    ext_s3 = _extract_section(ext_text, "## 三、")
    g_lunshi = RAW_EXEMPLAR_RE.findall(ext_s2)
    g_sixdyn = RAW_EXEMPLAR_RE.findall(ext_s3)
    lunshi_set = set(g_lunshi)
    g_ldy = RAW_EXEMPLAR_RE.findall(core_blocks[0])
    g_siliu = [p for p in RAW_EXEMPLAR_RE.findall(core_blocks[2]) if p not in lunshi_set]
    groups = [g_ldy, g_siliu, g_lunshi, g_sixdyn]
    if not all(groups):
        raise ValueError(f"missing exemplars in one of the 4 web registers: {[len(g) for g in groups]}")
    return groups


def _build_web_core_guide(core_text: str, exemplar_count: int) -> str:
    web_core = core_text
    web_core, n_toc1 = re.subn(
        r"(?m)^-\s*\[一、[^\]]+\]\(#[^)]+\)\s*$",
        "- [一、核心語體與優先序](#一核心語體與優先序)",
        web_core,
        count=1,
    )
    if n_toc1 != 1:
        raise ValueError(f"expected 1 first-section TOC line, updated {n_toc1}")
    web_core, n_toc = re.subn(r"(?m)^-\s*\[三、駢散兼行[^\n]*\n", "", web_core)
    if n_toc != 1:
        raise ValueError(f"expected 1 駢散兼行 TOC line, removed {n_toc}")
    web_core = replace_once(web_core, "- [四、四六駢文", "- [三、四六駢文")
    web_core = replace_once(web_core, "(#四四六駢文", "(#三四六駢文")
    web_core, n_rows = re.subn(r"(?m)^\|[^\n]*駢散兼行[^\n]*\n", "", web_core)
    if n_rows != 1:
        raise ValueError(f"expected 1 駢散兼行 routing row, removed {n_rows}")
    web_core, n_secs = re.subn(
        r"\n---\n\n## [一二三四五六七八九十]+、[^\n]*駢散兼行.*?(?=\n---\n\n## |\Z)",
        "",
        web_core,
        flags=re.S,
    )
    if n_secs != 1:
        raise ValueError(f"expected 1 駢散兼行 section, removed {n_secs}")
    web_core = replace_once(
        web_core,
        "本指南整合自 `raw/` 歷代唐與六朝語料",
        f"本指南為網頁端精簡包（內附 {exemplar_count} 篇實操範文），統計基準整合自全庫唐與六朝語料",
    )
    web_core, n_h1 = re.subn(r"(?m)^## 一、(?:三|四)體路由與優先序$", "## 一、核心語體與優先序", web_core, count=1)
    if n_h1 != 1:
        raise ValueError(f"expected 1 routing heading, updated {n_h1}")
    web_core = replace_once(web_core, "**中古口語公牘**與**駢散兼行**屬實務與論辨體", "**中古口語公牘**屬日常實務體")
    web_core = replace_once(web_core, "**四六駢文**屬禮儀文辭體", "**四六駢文**（含禮辭與論事）及**六朝駢論**屬典雅文辭體")
    web_core = replace_once(web_core, "對照偏駢散／文言傾向", "對照偏文言傾向")
    web_core = replace_once(web_core, "| 相較駢散／文言傾向 |", "| 相較文言傾向 |")
    web_core = replace_once(web_core, "## 四、四六駢文", "## 三、四六駢文")
    web_core = replace_once(
        web_core,
        "讀 `allusions/INDEX.md` 按主題取對應分片 CSV，本機環境亦可執行 `python3 scripts/check_skill.py --allusion <關鍵詞>` 跨片檢索。",
        "讀 `allusions/INDEX.md` 按主題取對應分片 CSV 核對出處原文。",
    )
    if "陸贄" in web_core or "駢散" in web_core or "scripts/" in web_core:
        raise ValueError("web core guide still contains stripped Lu Zhi or local script references")
    broken = check_toc_anchors(web_core)
    if broken:
        raise ValueError(f"web core guide has broken TOC anchors: {broken}")
    return web_core


def _build_web_ext_guide(ext_text: str) -> str:
    web_ext, _ = re.subn(r"(?m)^\|[^\n]*駢散兼行[^\n]*\n", "", ext_text)
    web_ext = web_ext.replace("，深度論辨用「駢散兼行」", "")
    web_ext = web_ext.replace("（含駢散兼行之全庫路由見 `prebuilt/風格DNA.md`）", "")
    if "陸贄" in web_ext or "駢散" in web_ext or "scripts/" in web_ext:
        raise ValueError("web ext guide still contains stripped Lu Zhi or local script references")
    return web_ext


def pack_web(out_zip: str, root: Path = ROOT, target_dir: str | None = None) -> list[str]:
    errors: list[str] = []
    src_dir = _resolve_source_dir(root, target_dir)
    skill_text = (root / "SKILL.md").read_text(encoding="utf-8")
    core_guide = root / src_dir / "風格DNA.md"
    ext_guide = root / src_dir / "擴充語體.md"
    if not ext_guide.is_file():
        ext_guide = root / "prebuilt/擴充語體.md"
    if not core_guide.is_file():
        return [f"missing {core_guide.relative_to(root)}"]
    if not ext_guide.is_file():
        return [f"missing {ext_guide.relative_to(root)}"]
    ext_text = ext_guide.read_text(encoding="utf-8")

    try:
        groups = _extract_web_exemplar_groups(skill_text, ext_text)
    except ValueError as exc:
        return [str(exc)]
    exemplars = list(dict.fromkeys(p for g in groups for p in g))

    try:
        web_core = _build_web_core_guide(core_guide.read_text(encoding="utf-8"), len(exemplars))
        web_ext = _build_web_ext_guide(ext_text)
    except ValueError as exc:
        return [f"web guide transform failed: {exc}"]

    web_allusions: dict[str, bytes] = {}
    web_index = (root / "allusions/INDEX.md").read_text(encoding="utf-8")
    web_pair_count = 0
    for shard in sorted((root / "allusions").glob("*.csv")):
        with shard.open(encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        if not rows or rows[0] != ["allusion", "source_text1", "source_text2"]:
            errors.append(f"bad allusion CSV header in {shard.name}")
            continue
        clean_rows = []
        for row_num, r in enumerate(rows[1:], start=2):
            if len(r) != 3:
                errors.append(f"malformed row in {shard.name}:{row_num} (expected 3 columns, got {len(r)})")
                continue
            if is_clean_allusion(r[1].strip(), r[2].strip()):
                clean_rows.append(r)
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows([rows[0], *clean_rows])
        web_allusions[f"allusions/{shard.name}"] = buf.getvalue().encode("utf-8")
        web_pair_count += len(clean_rows)
        web_index, n_idx = re.subn(
            rf"(?m)^(\|\s*`allusions/{re.escape(shard.name)}`\s*\|[^|]+\|\s*)\d+(\s*\|)$",
            rf"\g<1>{len(clean_rows)}\g<2>",
            web_index,
        )
        if n_idx != 1:
            errors.append(f"failed to update web INDEX.md count for {shard.name}")
    web_index, n_hdr = re.subn(r"全庫\s*[\d,]+\s*組事對", f"全庫 {web_pair_count:,} 組完整事對", web_index, count=1)
    if n_hdr != 1:
        errors.append("failed to update web INDEX.md header total count")

    fmt_list = lambda paths: "\n".join(f"     - `{p}`" for p in paths)
    name = "tshiaengliu"
    desc = (
        "賦予對話與寫作唐代及六朝四體語體（預設李德裕中古口語公牘，禮辭賀讓用四六駢文，"
        "分析論事與陳情用崔致遠與李商隱四六，哲理世情長論用六朝駢論，並附《初學記》典故庫）。"
        "用戶會話伊始輸入漢語時預設啟用並持續保持，對話與預設產物語言一致（除非用戶另有指定）；"
        "審計本技能或非漢語對話時不啟用。"
    )
    compat = "純文本指南、範文與典故表，無外部腳本依賴。"
    if len(name) > 64 or len(desc) > 1024:
        errors.append(f"web frontmatter exceeds limits: name={len(name)}, desc={len(desc)}")

    web_skill = (
        f"---\nname: {name}\ndescription: {desc}\ncompatibility: {compat}\n---\n\n"
        "# 清流話風（tshiaengliu 網頁端四體本）\n\n"
        "## 一、啟用與按需載入\n\n"
        "用戶會話伊始輸入漢語時即預設啟用並全程保持（審計本技能或用戶另有指定時除外），對話與所生成的報告、文章、說明預設皆採本風格。按當前場合載入對應指南與實操範文：\n\n"
        f"1. **日常啟用（預設：中古口語公牘，李德裕密狀 {len(groups[0])} 篇）**：\n"
        "   - 讀取 `prebuilt/風格DNA.md` 與 `prebuilt/擴充語體.md`（掌握四體路由與各檔分際）。\n"
        "   - 讀取以下李德裕密狀校準短句節奏、文白比例與條疏體例：\n"
        f"{fmt_list(groups[0])}\n"
        f"2. **切換為四六駢文·禮辭（賀慶頌功、辭讓薦賢、隆重總結，{len(groups[1])} 篇）**：\n"
        "   - 補讀以下四六禮辭原文：\n"
        f"{fmt_list(groups[1])}\n"
        "   - 查核典故：先讀 `allusions/INDEX.md`，再按主題讀對應分片 CSV 核對出處原文，以純粹典雅漢語化入四六句格。\n"
        f"3. **切換為四六駢文·論事陳情（分析論證、形勢利害權衡、婉諫或陳情，{len(groups[2])} 篇）**：\n"
        "   - 依 `prebuilt/擴充語體.md` 第二節補讀以下原文：\n"
        f"{fmt_list(groups[2])}\n"
        "   - 查核典故：同依 `allusions/INDEX.md` 按主題取分片 CSV 核對原文，以純粹典雅漢語成文。\n"
        f"4. **切換為六朝駢論（哲理思辨、世情批評、制度文化宏觀長論，{len(groups[3])} 篇）**：\n"
        "   - 依 `prebuilt/擴充語體.md` 第三節補讀以下原文：\n"
        f"{fmt_list(groups[3])}\n"
        "   - 不帶朝堂表套，善用設客問答、分類條舉與高密虛詞排比；用典可依 `allusions/INDEX.md` 查核原文。\n\n"
        "## 二、底線與長對話節奏\n\n"
        "- 日常實務回覆（中古口語公牘）中，程式碼、命令、檔案路徑、錯誤碼與數據原樣保留。\n"
        "- 禮辭、四六論事與六朝駢論以純粹典雅漢語成文，以實事化入句格。\n"
        "- 長對話撰寫較長（約 150 字以上）日常公牘前，留意短句節奏與單／雙音步，將長條件或長定語拆作連續短句。\n\n"
        "## 三、包內目錄速覽\n\n"
        "- `prebuilt/風格DNA.md`：日常口語公牘與四六禮辭指南。\n"
        "- `prebuilt/擴充語體.md`：四體路由表與增補二體指南（四六論事陳情、六朝駢論）。\n"
        f"- `raw/`：四體實操精選範文共 {len(exemplars)} 篇。\n"
        f"- `allusions/`：《初學記》`INDEX.md` 與 34 個主題分片 CSV（{web_pair_count:,} 組完整事對）。\n"
    )
    if len(web_skill.encode("utf-8")) > MAX_WEB_SKILL_BYTES:
        errors.append("web SKILL.md exceeds size limit")

    payload: dict[str, bytes] = {
        "SKILL.md": web_skill.encode("utf-8"),
        "prebuilt/風格DNA.md": web_core.encode("utf-8"),
        "prebuilt/擴充語體.md": web_ext.encode("utf-8"),
    }
    for rel in exemplars:
        p = root / rel
        if not p.is_file():
            errors.append(f"missing exemplar {rel}")
            continue
        payload[rel] = p.read_bytes()
    payload["allusions/INDEX.md"] = web_index.encode("utf-8")
    payload.update(web_allusions)

    if len(payload) > MAX_WEB_FILES:
        errors.append(f"web zip exceeds {MAX_WEB_FILES}-file limit: {len(payload)}")
    if any("陸贄" in k for k in payload):
        errors.append("Lu Zhi exemplar leaked into web zip")
    raw_bytes = sum(len(b) for b in payload.values())
    if raw_bytes > MAX_WEB_BYTES:
        errors.append(f"web zip uncompressed size too large: {raw_bytes}")
    for arc in payload:
        parts = Path(arc).parts
        if len(parts) - 1 > MAX_WEB_NESTING:
            errors.append(f"nesting too deep: {arc}")
        if not arc.endswith((".md", ".csv")):
            errors.append(f"unsupported extension in web zip: {arc}")
        if any(part.startswith(".") or part == ".." for part in parts):
            errors.append(f"bad path: {arc}")
    for doc_arc in ("SKILL.md", "prebuilt/風格DNA.md", "prebuilt/擴充語體.md"):
        for ref in extract_local_paths(payload[doc_arc].decode("utf-8")):
            if ref not in payload:
                errors.append(f"missing reference {ref} in web zip (cited by {doc_arc})")
    if errors:
        return errors

    out_path = Path(out_zip)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for arc in sorted(payload):
            zi = zipfile.ZipInfo(arc, date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, payload[arc])
    zip_size = out_path.stat().st_size
    if zip_size > MAX_WEB_BYTES:
        return [f"web zip compressed size too large: {zip_size}"]
    print(
        f"PACKED {out_path} ({src_dir}): {len(payload)} files ({len(exemplars)} exemplars, "
        f"{web_pair_count} clean allusion pairs), "
        f"{zip_size / 1024:.1f} KB zip / {raw_bytes / 1024:.1f} KB raw."
    )
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build Gemini Web App 4-register skill ZIP.")
    parser.add_argument("out_zip", nargs="?", default="dist/tshiaengliu-web.zip", help="Output ZIP path")
    parser.add_argument("--target", default=None, help="Source directory (default: distilled if present, else prebuilt)")
    args = parser.parse_args(argv)
    errs = pack_web(args.out_zip, target_dir=args.target)
    for err in errs:
        print(f"ERROR: {err}", file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
