#!/usr/bin/env python3
"""Integrity validator, corpus profiler (--stats), allusion search, style checker, and Web ZIP packer for tshiaengliu."""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VALID_REGISTERS = ("中古口語公牘", "駢散兼行", "四六駢文", "六朝駢論")

# Thresholds and packaging limits
MAX_SHARD_BYTES = 42_000
MAX_WEB_FILES = 100
MAX_WEB_BYTES = 100 * 1024 * 1024
MAX_WEB_SKILL_BYTES = 500_000
MAX_WEB_NESTING = 10
EXEMPLAR_MIN_HAN = 120
EXEMPLAR_MAX_HAN = 450
TOC_LINE_THRESHOLD = 100
TOC_SCAN_LINES = 40
DEFAULT_ALLUSION_LIMIT = 10

# Dynamic style thresholds for 中古口語公牘 (margin above measured corpus baseline)
LDY_FALLBACK_BASELINE = (5.6, 0.9, 11.5)
LDY_AVG_MARGIN = 1.5
LDY_SEMI_FLOOR = 2.0
LDY_SEMI_MULT = 2.0
LDY_SHORT_SEMI_HAN = 500
LDY_SHORT_SEMI_MAX = 1
LDY_LONG_MARGIN = 15.0
LDY_LONG_CAP = 30.0

FUNC_CHARS = tuple("之於以而則便即須緣望得卻合要恐只並皆未既與自亦且更兼仍也矣焉乎哉耳")
HAN_RE = re.compile(r"[^\u4e00-\u9fff\u3400-\u4dbf\U00020000-\U0002ffff]")
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
TECH_TOKEN_RE = re.compile(r"[A-Za-z0-9_./@#<>:-]*[A-Za-z0-9][A-Za-z0-9_./@#<>:-]*")
TOC_HEADING_RE = re.compile(r"^#{1,6}\s*(?:目錄|目录|目次|(?:table\s+of\s+contents|contents|toc)\b)", re.IGNORECASE)
TRAILING_PROVENANCE_RE = re.compile(
    r"(?:(?<=[。！？]」)|(?<=[。！？]』」))(?:(?:事)?(?:已?見(?:上|前|後|下|敘事|前敘事中|「[^」]{1,12}」注中?|[^，。！？「」]{1,8}注中?)|(?:並|已)?(?:具|見)(?:在)?敘事中?)[。]?)\s*$"
    r"|(?<=，)(?:已?見敘事|並見敘事|已具敘事)[。]?\s*$"
)
XREF_IN_QUOTE_RE = re.compile(
    r"(?:^|[，。；])[「『][^「」『』]{1,10}[」』](?:事)?(?:已)?見"
    r"|(?:[，。；])[^，。；「」『』]{1,8}見(?:上|前|後|下|敘事|[^，。；「」『』]{1,6}注中?)"
)
XREF_RE = re.compile(
    r"(?:^|[。；」』])(?:已?上|已?下|並|事)見"
    r"|^見《"
    r"|(?:已?上|已?下|並|已|事)?見(?:上|前|後|下|敘事|「[^」]{1,12}」|[^，。！？「」]{1,8}(?:注|門|篇|事對|卷))"
    r"|同上|同前|同下|並如前|(?:已)?具(?:在)?敘事"
)
FLAW_NOTE_RE = re.compile(r"含#|疑誤併|含缺字|含括號|文末含|篇首含|含云云|物色|缺前目|校勘瑕疵|標點瑕疵|原檔含|同狀誤拆")

REGISTER_CONTRAST = (
    (
        "條件承接",
        ("苟", ("儻/倘", r"[儻倘]"), "則"),
        (
            ("如(假設)", r"(?<![不何猶譬只且])如(?![此何前後今故是斯茲初舊常一二三四五六七八九十])"),
            "便",
            "即",
            ("如/若/雖是", r"[如若雖]是"),
        ),
    ),
    ("原因結果", ("故", "是以", "所以"), ("緣", "只緣", "因此")),
    ("請求處置", ("伏乞", "乞"), ("望", "伏望", "仍望", "處分", "差", ("准/準", r"[准準]"), "指揮", "排比", "計會", "制置", "勒")),
    (
        "動介補語",
        ("以",),
        (
            (
                "將(處置/工具)",
                r"(?<![上中下左右大邊軍主副十小猛健武漢蕃偏驍良名叛賊舊新諸牙裨别別節遣選擇宿降兵老精勇都先後本他明必亦行是恐且又馭好突弈郎之子約])"
                r"將(?!(?:兵(?:馬|遠)?|一萬|一二十))(?:其|此|彼|精|官|馬|步|衣|人|書|狀|詔|密|銀|錢|糧|物|意|江|河|朝|弘|言|義|大|何|[兩三四五六七八九十百千萬])",
            ),
            ("卻+V(副)", r"(?<!自)(?<![滅了抽放取置])[卻却](?![，。；？！：、\n])"),
            ("V+卻(補)", r"(?<=[滅了抽放取置])[卻却]"),
            "被",
            "即得",
            "即免",
        ),
    ),
    (
        "限定與語氣",
        ("唯", "惟", "非"),
        ("只", ("並/皆/必/即是", r"[並皆必即]是"), "只是", ("並不/無/未", r"並[不無未]"), ("都不/未/無", r"(?<!鴻)都[不無未]"), "不妨"),
    ),
    ("助動與禁止", ("欲", "宜", "勿", "莫"), ("須", ("不得+VP", r"不得(?![，。；？！不]|便宜)"), "只合", "不合", "不要", "切要", "且要", "堪", "肯")),
    ("總括旁指累加", ("凡", "咸", "悉", "復"), ("皆", "盡", "並", ("別(副/旁)", r"(?<!分)別(?![嫌居])"), "更", "仍", "兼")),
    ("程度時間方式介詞", ("甚", "尤", "嘗", "猶", "尚"), ("稍", "最", ("轉(程度)", r"轉(?![相問差])"), "已", "且", "向後", "各", "依", "據", "就")),
    ("預判與言說", ("懼", "曰", "言", "遽"), ("恐", "必恐", "深慮", "云", "說", "速", "早", "商量", "穩便")),
)

COURT_RE = re.compile(
    r"屏營|兢皇|兢惶|兢越|皇迫之至|頓首|懇切之至|感切之至|懇願之至|伏聽敕|俯伏待罪|不勝懇|不任懇|丹懇|謹奉表"
)
KO_RE = re.compile(
    r"只緣|只是|只可|只合|(?<!自)[卻却]|(?<!鴻)都不|都未|商量|未審|穩便|處分|便須|即須|(?<!一)切須"
    r"|便令|即令|伏望|仍望|望付|望令|並無|並不|並未|更無|不要|切要|且要|不合|排比|計會|勾當|委知|指揮|向後|每度|因此|不妨|必恐|堪|留中不出"
)
ARG_RE = re.compile(r"是以|然則|何則|何者|豈不|豈敢|敢不|安可|安得|乎[？。]|也[，。]|矣[，。]|焉[，。]|哉[？！。]")


def _mask_allusion_quotes(text: str) -> str:
    def _repl(match: re.Match[str]) -> str:
        inner = match.group(0)
        if len(inner) < 10 and not any(p in inner for p in "，。；？！："):
            return inner
        if XREF_IN_QUOTE_RE.search(inner):
            return inner
        return "「…」"

    return re.sub(r"「[^」]*」", _repl, text)


def is_clean_allusion(s1: str, s2: str) -> bool:
    if not s1.strip():
        return False
    for raw in (s1.strip(), s2.strip()):
        if not raw:
            continue
        cleaned = TRAILING_PROVENANCE_RE.sub("", raw) if "「" in raw else raw
        if XREF_RE.search(_mask_allusion_quotes(cleaned)):
            return False
    return True


def replace_once(text: str, old: str, new: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f"expected unique anchor (found {count}): {old!r}")
    return text.replace(old, new, 1)


def strip_fenced_code_blocks(text: str) -> str:
    out_lines: list[str] = []
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        if fence_char:
            stripped = line.strip()
            if len(stripped) >= fence_len and set(stripped) == {fence_char}:
                fence_char = ""
                fence_len = 0
            continue
        match = FENCE_RE.match(line)
        if match:
            token, trailing = match.group(1), match.group(2)
            if token[0] == "`" and "`" in trailing:
                out_lines.append(line)
                continue
            fence_char = token[0]
            fence_len = len(token)
            continue
        out_lines.append(line)
    return "\n".join(out_lines)


def strip_inline_code_spans(text: str, placeholder: str = "\x00") -> str:
    out: list[str] = []
    idx = 0
    n = len(text)
    while idx < n:
        if text[idx] == "`":
            end = idx
            while end < n and text[end] == "`":
                end += 1
            ticks = end - idx
            pos = end
            close = -1
            while pos < n:
                if text[pos] == "`":
                    c_end = pos
                    while c_end < n and text[c_end] == "`":
                        c_end += 1
                    if c_end - pos == ticks:
                        close = c_end
                        break
                    pos = c_end
                else:
                    pos += 1
            if close != -1:
                out.append(placeholder)
                idx = close
                continue
        out.append(text[idx])
        idx += 1
    return "".join(out)


def clean_markdown_prose(text: str) -> str:
    no_fences = strip_fenced_code_blocks(text)
    cleaned_lines: list[str] = []
    for line in no_fences.splitlines():
        if re.match(r"^\s*\|[\s:|-]+\|\s*$", line) or re.match(r"^\s*(?:---+|\*\*\*+|___+)\s*$", line):
            continue
        line = re.sub(r"^\s*#{1,6}\s+", "", line)
        line = re.sub(r"^\s*(?:>\s*)+", "", line)
        line = re.sub(r"^\s*[-*+]\s+", "", line)
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def exact_han_count(text: str) -> int:
    prose = clean_markdown_prose(text)
    no_code = strip_inline_code_spans(prose, placeholder="")
    return len(HAN_RE.sub("", no_code))


def rhythm_metrics(text: str) -> dict:
    prose = clean_markdown_prose(text)
    no_code = strip_inline_code_spans(prose, placeholder="\x00")
    if not HAN_RE.sub("", no_code):
        raise ValueError("no Chinese text to measure")
    norm = TECH_TOKEN_RE.sub("某某", no_code).replace("\x00", "某某")
    han = HAN_RE.sub("", norm)
    clauses = [len(HAN_RE.sub("", p)) for p in re.split(r"[，。；？！：、|\n]+", norm)]
    clauses = [c for c in clauses if c > 0]
    clauses_sorted = sorted(clauses)
    colon_headers = len(re.findall(r"(?m)^[一二三四五六七八九十]+、[^，。！？\n「」『』]{1,20}[：:](?![「『])", prose))
    semi_count = no_code.count("；")
    return {
        "han": len(han),
        "clauses": len(clauses),
        "avg_clause": sum(clauses) / len(clauses),
        "p90_clause": clauses_sorted[int(0.9 * (len(clauses_sorted) - 1))],
        "pct_4_6": sum(1 for c in clauses if c in (4, 6)) * 100 / len(clauses),
        "pct_9p": sum(1 for c in clauses if c >= 9) * 100 / len(clauses),
        "comma_1k": no_code.count("，") * 1000 / len(han),
        "period_1k": no_code.count("。") * 1000 / len(han),
        "semi_count": semi_count,
        "semi_per_1k": semi_count * 1000 / len(han),
        "quest_1k": no_code.count("？") * 1000 / len(han),
        "dun_1k": no_code.count("、") * 1000 / len(han),
        "colon_headers": colon_headers,
    }


def semi_exceeds_limit(metrics: dict, max_semi: float) -> bool:
    if metrics["han"] < LDY_SHORT_SEMI_HAN:
        return metrics["semi_count"] > LDY_SHORT_SEMI_MAX
    return metrics["semi_per_1k"] > max_semi


def load_index_groups(
    index_path: Path, include_excluded: bool = False, root: Path = ROOT
) -> tuple[dict[str, list[tuple[str, str]]], list[str]]:
    raw_map = {(p.parent.name, p.stem): p for p in sorted((root / "raw").rglob("*.md"))}
    if not index_path.is_file():
        groups: dict[str, list[tuple[str, str]]] = {}
        for (grp, title), p in raw_map.items():
            groups.setdefault(grp, []).append((f"{grp}/{title}.md", p.read_text(encoding="utf-8")))
        return groups, ["no corpus_index.json found; grouped by raw/ folder"]

    index = json.loads(index_path.read_text(encoding="utf-8"))
    groups = {}
    seen = set()
    warnings = []
    for d in index:
        key = (d["source_group"], d["title"])
        if key not in raw_map:
            warnings.append(f"orphan index entry: {key[0]}/{key[1]}.md")
            continue
        seen.add(key)
        if d.get("exclude_from_stats") and not include_excluded:
            continue
        groups.setdefault(d["register"], []).append(
            (f"{key[0]}/{key[1]}.md", raw_map[key].read_text(encoding="utf-8"))
        )
    for missing in sorted(set(raw_map) - seen):
        warnings.append(f"unindexed raw file: {missing[0]}/{missing[1]}.md")
    return groups, warnings


def print_stats(target_dir: str) -> None:
    index_path = ROOT / target_dir / "_meta/corpus_index.json"
    groups, warnings = load_index_groups(index_path, include_excluded=False)
    for w in warnings:
        print(f"WARN: {w}")
    notable_map: dict[str, str] = {}
    subreg_groups: dict[str, list[tuple[str, str]]] = {}
    if index_path.is_file():
        raw_map = {(p.parent.name, p.stem): p for p in sorted((ROOT / "raw").rglob("*.md"))}
        for d in json.loads(index_path.read_text(encoding="utf-8")):
            rel = f"{d['source_group']}/{d['title']}.md"
            notable_map[rel] = d.get("notable", "")
            sub = d.get("subregister")
            key = (d["source_group"], d["title"])
            if sub and not d.get("exclude_from_stats") and key in raw_map:
                subreg_groups.setdefault(f"{d['register']}·{sub}", []).append(
                    (rel, raw_map[key].read_text(encoding="utf-8"))
                )

    ordered = [g for g in VALID_REGISTERS if g in groups] + [g for g in groups if g not in VALID_REGISTERS]
    reg_unquoted: dict[str, tuple[str, int]] = {}
    for reg in ordered:
        docs = groups[reg]
        joined = "\n".join(t for _, t in docs)
        m = rhythm_metrics(joined)
        unquoted_docs = [(rel, re.sub(r"「[^」]*」", "", clean_markdown_prose(t))) for rel, t in docs]
        unquoted_blob = "\n".join(u for _, u in unquoted_docs)
        unquoted_han = max(1, len(HAN_RE.sub("", unquoted_blob)))
        reg_unquoted[reg] = (unquoted_blob, unquoted_han)
        modal_1k = len(re.findall(r"[也矣焉乎哉耳歟](?=[，。；？！：、\n])", joined)) * 1000 / m["han"]

        print(
            f"\n=== {reg} ({len(docs)} 篇, {m['han']} 漢字) ===\n"
            f"句律: 均分句 {m['avg_clause']:.1f} 字 | P90 {m['p90_clause']} 字 | "
            f"四六句 {m['pct_4_6']:.1f}% | ≥9字 {m['pct_9p']:.1f}%\n"
            f"標點/千字: ，{m['comma_1k']:.1f} 。{m['period_1k']:.1f} ；{m['semi_per_1k']:.1f} "
            f"？{m['quest_1k']:.1f} 、{m['dun_1k']:.1f} | 句末語氣詞/千字: {modal_1k:.1f}"
        )
        opens = Counter(
            clean_markdown_prose(t).lstrip()[:2]
            for _, t in docs
            if len(clean_markdown_prose(t).lstrip()) >= 2
        )
        closes = Counter(
            re.sub(r"[。？！\s]+$", "", clean_markdown_prose(t).rstrip())[-2:]
            for _, t in docs
            if clean_markdown_prose(t).strip()
        )
        fn_top = sorted(
            ((ch, unquoted_blob.count(ch) * 1000 / unquoted_han) for ch in FUNC_CHARS),
            key=lambda x: -x[1],
        )[:10]
        bg_docs: Counter = Counter()
        for _, u in unquoted_docs:
            bg_docs.update(set(re.findall(r"(?=([\u4e00-\u9fff]{2}))", u)))
        bg_top = [(w, c) for w, c in bg_docs.most_common(12) if c >= max(3, len(docs) // 6)]
        print("高頻開頭(篇數):", ", ".join(f"{k}:{v}" for k, v in opens.most_common(6)))
        print("高頻收尾(篇數):", ", ".join(f"{k}:{v}" for k, v in closes.most_common(6)))
        print("高頻虛詞(/千字,去引語):", ", ".join(f"{k}:{v:.1f}" for k, v in fn_top))
        print("高頻雙字(涵蓋篇數,去引語):", ", ".join(f"{k}:{v}/{len(docs)}" for k, v in bg_top[:10]))

        scored = []
        fallback_scored = []
        outliers = []
        for (rel, t), (_, u) in zip(docs, unquoted_docs):
            dm = rhythm_metrics(t)
            is_outlier = False
            if reg == "中古口語公牘" and (
                COURT_RE.search(u) or (len(ARG_RE.findall(u)) >= 4 and len(KO_RE.findall(u)) <= 2)
            ):
                outliers.append(f"{rel} (court={len(COURT_RE.findall(u))}, arg={len(ARG_RE.findall(u))})")
                is_outlier = True
            elif reg == "駢散兼行" and len(KO_RE.findall(u)) >= 4 and len(ARG_RE.findall(u)) <= 1 and not COURT_RE.search(u):
                outliers.append(f"{rel} (ko={len(KO_RE.findall(u))}, arg={len(ARG_RE.findall(u))})")
                is_outlier = True
            elif reg == "四六駢文" and len(KO_RE.findall(u)) >= 3 and not COURT_RE.search(u):
                outliers.append(f"{rel} (ko={len(KO_RE.findall(u))}, court=0)")
                is_outlier = True

            if not is_outlier and "□" not in t and "云云" not in t and not re.search(r"(?m)^#", t):
                dist = abs(dm["avg_clause"] - m["avg_clause"]) + abs(dm["semi_per_1k"] - m["semi_per_1k"]) / 3
                entry = (dist, rel, dm["han"], dm["avg_clause"])
                has_flaw = bool(FLAW_NOTE_RE.search(notable_map.get(rel, "")))
                if not has_flaw and EXEMPLAR_MIN_HAN <= dm["han"] <= EXEMPLAR_MAX_HAN:
                    scored.append(entry)
                else:
                    fallback_scored.append((has_flaw, *entry))
        candidates = sorted(scored) if scored else [(d, r, h, a) for _, d, r, h, a in sorted(fallback_scored)]
        print("潔淨範文候選:", ", ".join(f"{rel}({h}字,均{a:.1f})" for _, rel, h, a in candidates[:5]))
        if outliers:
            print("疑似跨體邊界篇(須複核):", "; ".join(outliers[:8]))

    for sub_name, docs in sorted(subreg_groups.items()):
        joined = "\n".join(t for _, t in docs)
        m = rhythm_metrics(joined)
        modal_1k = len(re.findall(r"[也矣焉乎哉耳歟](?=[，。；？！：、\n])", joined)) * 1000 / m["han"]
        print(
            f"\n=== 子類：{sub_name} ({len(docs)} 篇, {m['han']} 漢字) ===\n"
            f"句律: 均分句 {m['avg_clause']:.1f} 字 | P90 {m['p90_clause']} 字 | "
            f"四六句 {m['pct_4_6']:.1f}% | ≥9字 {m['pct_9p']:.1f}% | "
            f"；{m['semi_per_1k']:.1f} ？{m['quest_1k']:.1f} | 句末語氣詞/千字: {modal_1k:.1f}"
        )

    if len(ordered) >= 2:
        hdr = " / ".join(ordered)
        print(f"\n=== 跨體語體傾向對照（/千字，去引語，序：{hdr}） ===")

        def count_term(blob: str, term: str | tuple[str, str]) -> int:
            return len(re.findall(term[1], blob)) if isinstance(term, tuple) else blob.count(term)

        for label, lit_terms, col_terms in REGISTER_CONTRAST:
            fmt = lambda terms: " ".join(
                f"{t[0] if isinstance(t, tuple) else t}({'/'.join(f'{count_term(reg_unquoted[r][0], t) * 1000 / reg_unquoted[r][1]:.1f}' for r in ordered)})"
                for t in terms
                if any(count_term(reg_unquoted[r][0], t) for r in ordered)
            )
            print(f"{label}: 偏文[{fmt(lit_terms)}] ↔ 偏口語公牘[{fmt(col_terms)}]")


def heading_slug(title: str) -> str:
    slug = re.sub(r"\s+", "-", title.strip().lower())
    return re.sub(r"[^\w-]", "", slug)


def check_toc_anchors(text: str) -> list[str]:
    no_fences = strip_fenced_code_blocks(text)
    headings = {heading_slug(m.group(1)) for m in re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", no_fences)}
    broken: list[str] = []
    in_toc = False
    for line in no_fences.splitlines():
        if TOC_HEADING_RE.match(line):
            in_toc = True
            continue
        if in_toc:
            if line.startswith("#") or re.match(r"^\s*---+\s*$", line):
                break
            for anchor in re.findall(r"\]\(#([^)]+)\)", line):
                if anchor not in headings:
                    broken.append(anchor)
    return broken


def has_toc_near_top(text: str) -> bool:
    for line in strip_fenced_code_blocks(text).splitlines()[:TOC_SCAN_LINES]:
        if TOC_HEADING_RE.match(line):
            return True
    return False


def extract_local_paths(text: str) -> list[str]:
    no_fences = strip_fenced_code_blocks(text)
    pat = r"(?:raw|prebuilt|distilled|allusions|scripts|references|docs|agents)/[^`\s)>\"']+?\.(?:md|json|csv|py|yaml|yml)"
    found = re.findall(rf"`({pat})`", no_fences)
    found.extend(re.findall(rf"\]\(({pat})(?:#[^)]*)?\)", no_fences))
    return found


def check_repo(target_dir: str, root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    guide_path = root / target_dir / "風格DNA.md"
    ext_path = root / target_dir / "擴充語體.md"
    index_path = root / target_dir / "_meta/corpus_index.json"

    if not guide_path.is_file():
        errors.append(f"missing {guide_path.relative_to(root)}")
    if not index_path.is_file():
        errors.append(f"missing {index_path.relative_to(root)}")
    if target_dir == "prebuilt" and not ext_path.is_file():
        errors.append(f"missing {ext_path.relative_to(root)}")
    if errors:
        return errors

    # 1. Local file paths cited in active docs exist on disk.
    docs_to_check = [
        root / "SKILL.md",
        root / "README.md",
        guide_path,
        *sorted((root / "docs").glob("*.md")),
        *sorted((root / "references").glob("*.md")),
    ]
    if ext_path.is_file():
        docs_to_check.append(ext_path)
    for doc in docs_to_check:
        if not doc.is_file():
            continue
        doc_text = doc.read_text(encoding="utf-8")
        for rel in extract_local_paths(doc_text):
            if target_dir == "prebuilt" and rel.startswith("distilled/"):
                continue
            if not (root / rel).is_file():
                errors.append(f"missing path {rel} referenced in {doc.relative_to(root)}")

    # 1b. Long reference guides (> 100 lines) must have a top-level TOC within first 40 lines, and all TOC anchors must resolve.
    for ref_doc in (guide_path, ext_path, *sorted((root / "references").glob("*.md"))):
        if ref_doc.is_file():
            ref_text = ref_doc.read_text(encoding="utf-8")
            if len(ref_text.splitlines()) > TOC_LINE_THRESHOLD and not has_toc_near_top(ref_text):
                errors.append(f"long reference {ref_doc.relative_to(root)} (> {TOC_LINE_THRESHOLD} lines) lacks TOC in first {TOC_SCAN_LINES} lines")
            for bad_anchor in check_toc_anchors(ref_text):
                errors.append(f"broken TOC anchor '#{bad_anchor}' in {ref_doc.relative_to(root)}")

    # 2. corpus_index.json matches raw/**/*.md 1:1 with valid registers and accurate char_count.
    raw_files = sorted((root / "raw").rglob("*.md"))
    raw_map = {(p.parent.name, p.stem): p for p in raw_files}
    index = json.loads(index_path.read_text(encoding="utf-8"))
    idx_keys = {(d["source_group"], d["title"]) for d in index}
    if len(index) != len(idx_keys) or idx_keys != set(raw_map):
        errors.append(f"corpus_index mismatch: len={len(index)}, unique={len(idx_keys)}, raw={len(raw_map)}, diff={idx_keys ^ set(raw_map)}")
    ldy_ko_texts: list[str] = []
    reg_totals: dict[str, list[int]] = {}
    sub_totals: dict[str, list[int]] = {}
    for d in index:
        if d["register"] not in VALID_REGISTERS:
            errors.append(f"bad register in corpus_index: {d['source_group']}/{d['title']}: {d['register']}")
        key = (d["source_group"], d["title"])
        if key in raw_map:
            raw_text = raw_map[key].read_text(encoding="utf-8")
            actual_han = exact_han_count(raw_text)
            if d.get("char_count") != actual_han:
                errors.append(f"stale char_count for {key[0]}/{key[1]}.md: index={d.get('char_count')}, actual={actual_han}")
            if not d.get("exclude_from_stats"):
                pair = reg_totals.setdefault(d["register"], [0, 0])
                pair[0] += 1
                pair[1] += actual_han
                if d.get("subregister"):
                    sp = sub_totals.setdefault(f"{d['register']}·{d['subregister']}", [0, 0])
                    sp[0] += 1
                    sp[1] += actual_han
                if d["register"] == "中古口語公牘":
                    ldy_ko_texts.append(raw_text)

    # 2b. Embedded corpus totals in 風格DNA.md and 擴充語體.md stay synchronized with corpus_index.json.
    guide_text = guide_path.read_text(encoding="utf-8")
    for reg, (exp_docs, exp_han) in reg_totals.items():
        m_row = re.search(rf"\*\*{re.escape(reg)}\*\*[^\n]*?\|\s*(\d+)\s*篇\s*/\s*([\d,]+)\s*字", guide_text)
        if m_row:
            got_docs, got_han = int(m_row.group(1)), int(m_row.group(2).replace(",", ""))
            if (got_docs, got_han) != (exp_docs, exp_han):
                errors.append(
                    f"stale stats in {guide_path.relative_to(root)} for {reg}: "
                    f"doc={got_docs}篇/{got_han}字, actual={exp_docs}篇/{exp_han}字"
                )
    if ext_path.is_file():
        ext_text = ext_path.read_text(encoding="utf-8")
        for label, (exp_docs, exp_han) in {**reg_totals, **sub_totals}.items():
            m_ext = re.search(rf"## [一二三四五六七八九十]+、{re.escape(label)}(?:（|\s|$)[\s\S]{{0,240}}?（(\d+)\s*篇\s*([\d,]+)\s*字實測）", ext_text)
            if m_ext:
                got_docs, got_han = int(m_ext.group(1)), int(m_ext.group(2).replace(",", ""))
                if (got_docs, got_han) != (exp_docs, exp_han):
                    errors.append(
                        f"stale stats in {ext_path.relative_to(root)} for {label}: "
                        f"doc={got_docs}篇/{got_han}字, actual={exp_docs}篇/{exp_han}字"
                    )

    # 3. allusions/INDEX.md and thematic CSV shards parse cleanly, match counts, have unique keys, and stay under MAX_SHARD_BYTES.
    allusion_index = root / "allusions/INDEX.md"
    shards = sorted((root / "allusions").glob("*.csv"))
    if not allusion_index.is_file():
        errors.append("missing allusions/INDEX.md")
    if not shards:
        errors.append("no allusion CSV shards found")
    pair_count = 0
    if allusion_index.is_file() and shards:
        idx_md = allusion_index.read_text(encoding="utf-8")
        indexed_rows = dict(re.findall(r"(?m)^\|\s*`(allusions/[^`]+\.csv)`\s*\|[^|]+\|\s*(\d+)\s*\|$", idx_md))
        disk_shards = {f"allusions/{p.name}" for p in shards}
        if set(indexed_rows) != disk_shards:
            errors.append(f"allusions/INDEX.md shard mismatch: {set(indexed_rows) ^ disk_shards}")
        seen_allusions: dict[str, str] = {}
        for p in shards:
            if p.stat().st_size > MAX_SHARD_BYTES:
                errors.append(f"allusion shard too large ({p.stat().st_size}B > {MAX_SHARD_BYTES}B): {p.name}")
            with p.open(encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
            if not rows or rows[0] != ["allusion", "source_text1", "source_text2"]:
                errors.append(f"bad header in {p.name}: {rows[0] if rows else 'empty'}")
                continue
            shard_rel = f"allusions/{p.name}"
            if shard_rel in indexed_rows and int(indexed_rows[shard_rel]) != len(rows) - 1:
                errors.append(f"INDEX.md count mismatch for {p.name}: index={indexed_rows[shard_rel]}, actual={len(rows) - 1}")
            for row_num, r in enumerate(rows[1:], start=2):
                if len(r) != 3:
                    errors.append(f"malformed row in {p.name}:{row_num}")
                    continue
                a, s1, s2 = r
                if a in seen_allusions:
                    errors.append(f"duplicate allusion '{a}' in {p.name}:{row_num} (first in {seen_allusions[a]})")
                else:
                    seen_allusions[a] = f"{p.name}:{row_num}"
                if any(ch in a + s1 + s2 for ch in ("｛", "｝", "〔", "〕", "\ufffd", "♀", "♂")):
                    errors.append(f"unclean markup or replacement char in {p.name}:{row_num}: {a}")
            pair_count += len(rows) - 1
        m_total = re.search(r"全庫\s*([\d,]+)\s*組事對", idx_md)
        if not m_total or int(m_total.group(1).replace(",", "")) != pair_count:
            errors.append(f"allusions/INDEX.md total count mismatch: header={m_total.group(1) if m_total else None}, actual={pair_count}")

    # 4. All verbatim corpus quotes in the quote column of 風格DNA.md tables exist verbatim in 中古口語公牘.
    ldy_blob = "\n".join(ldy_ko_texts)
    table_quotes: list[str] = []
    for line in guide_text.splitlines():
        if not line.startswith("|") or "「" not in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells:
            continue
        for q in re.findall(r"「([^」]+)」", cells[-1]):
            if "…" not in q:
                table_quotes.append(q)
    for q in table_quotes:
        if q not in ldy_blob:
            errors.append(f"table quote not found verbatim in 中古口語公牘: 「{q}」")

    # 5. Embedded golden examples satisfy dynamically measured baseline rhythm of 中古口語公牘.
    max_avg, max_semi, max_9p = ldy_limits(index_path, root=root)
    examples = re.findall(r"```example-ldy\n(.*?)\n```", guide_text, flags=re.S)
    if len(examples) < 3:
        errors.append(f"expected at least 3 example-ldy blocks, found {len(examples)}")
    for i, ex in enumerate(examples, 1):
        try:
            m = rhythm_metrics(ex)
        except ValueError as exc:
            errors.append(f"example {i} rhythm error: {exc}")
            continue
        if m["avg_clause"] > max_avg:
            errors.append(f"example {i} avg_clause {m['avg_clause']:.1f} > {max_avg}")
        if semi_exceeds_limit(m, max_semi):
            errors.append(f"example {i} semi/1k {m['semi_per_1k']:.1f} (count={m['semi_count']}) exceeds limit")
        if m["pct_9p"] > max_9p:
            errors.append(f"example {i} >=9-char ratio {m['pct_9p']:.1f}% > {max_9p}%")
        if m["colon_headers"] != 0:
            errors.append(f"example {i} uses colon-header list")

    if not errors:
        print(
            f"OK ({target_dir}): {len(raw_map)} raw docs, {len(shards)} allusion shards ({pair_count} pairs), "
            f"{len(table_quotes)} verbatim quotes, {len(examples)} golden examples "
            f"(limits: avg<={max_avg}, >=9<={max_9p}%, semi/1k<={max_semi})."
        )
    return errors


def ldy_limits(index_path: Path, root: Path = ROOT) -> tuple[float, float, float]:
    groups, _ = load_index_groups(index_path, include_excluded=False, root=root)
    base_avg, base_semi, base_9p = LDY_FALLBACK_BASELINE
    if "中古口語公牘" in groups:
        bm = rhythm_metrics("\n".join(t for _, t in groups["中古口語公牘"]))
        base_avg, base_semi, base_9p = bm["avg_clause"], bm["semi_per_1k"], bm["pct_9p"]
    return (
        round(base_avg + LDY_AVG_MARGIN, 1),
        round(max(LDY_SEMI_FLOOR, base_semi * LDY_SEMI_MULT), 1),
        round(min(LDY_LONG_CAP, base_9p + LDY_LONG_MARGIN), 1),
    )


def check_style(target: str) -> int:
    try:
        text = sys.stdin.read() if target == "-" else Path(target).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"ERROR: cannot read '{target}': {exc}", file=sys.stderr)
        return 2
    try:
        m = rhythm_metrics(text)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    idx_dir = "distilled" if (ROOT / "distilled/_meta/corpus_index.json").is_file() else "prebuilt"
    max_avg, max_semi, max_9p = ldy_limits(ROOT / idx_dir / "_meta/corpus_index.json")
    semi_rule = f"count<={LDY_SHORT_SEMI_MAX}" if m["han"] < LDY_SHORT_SEMI_HAN else f"<={max_semi}"
    print(
        f"han={m['han']} avg_clause={m['avg_clause']:.1f} (<={max_avg}) "
        f">=9={m['pct_9p']:.1f}% (<={max_9p}%) p90={m['p90_clause']} "
        f"semi/1k={m['semi_per_1k']:.1f} (count={m['semi_count']}, {semi_rule}) colon_headers={m['colon_headers']}"
    )
    if m["avg_clause"] > max_avg or semi_exceeds_limit(m, max_semi) or m["pct_9p"] > max_9p or m["colon_headers"] > 0:
        return 1
    return 0


def search_allusion(keyword: str, limit: int = DEFAULT_ALLUSION_LIMIT) -> int:
    if not keyword.strip():
        print("ERROR: --allusion keyword must be non-empty", file=sys.stderr)
        return 2
    if limit <= 0:
        print("ERROR: --limit must be positive", file=sys.stderr)
        return 2
    hits = []
    for p in sorted((ROOT / "allusions").glob("*.csv")):
        with p.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                s1, s2 = r["source_text1"].strip(), r["source_text2"].strip()
                if not is_clean_allusion(s1, s2):
                    continue
                if keyword in r["allusion"] or keyword in s1 or keyword in s2:
                    hits.append((p.name, r["allusion"], s1, s2))
    for fname, name, s1, s2 in hits[:limit]:
        body = f"  1: {s1}\n  2: {s2}" if s2 else f"  1: {s1}"
        print(f"[{fname}] {name}\n{body}")
    print(f"({min(len(hits), limit)}/{len(hits)} clean matches for '{keyword}')")
    return 0


def pack_web(out_zip: str, root: Path = ROOT, target_dir: str | None = None) -> list[str]:
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    import pack_web as pack_web_mod

    return pack_web_mod.pack_web(out_zip, root=root, target_dir=target_dir)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validation, corpus stats, allusion search, rhythm check, and web packaging for tshiaengliu.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stats", action="store_true", help="Print objective corpus metrics and register contrast")
    mode.add_argument("--style", metavar="FILE_OR_STDIN", help="Check draft prose rhythm from file path or '-' for stdin")
    mode.add_argument("--allusion", metavar="KEYWORD", help="Search clean allusions across all CSV shards")
    mode.add_argument("--pack-web", nargs="?", const="dist/tshiaengliu-web.zip", metavar="OUT_ZIP", help="Build Gemini Web App 4-register ZIP")
    parser.add_argument("--target", default="prebuilt", help="Target directory for validation or --stats (default: prebuilt)")
    parser.add_argument("--limit", type=int, default=DEFAULT_ALLUSION_LIMIT, help="Max results for --allusion (default: 10)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.stats:
        print_stats(args.target)
        return 0
    if args.style is not None:
        return check_style(args.style)
    if args.allusion is not None:
        return search_allusion(args.allusion, limit=args.limit)
    if args.pack_web is not None:
        pack_target = args.target if "--target" in (argv if argv is not None else sys.argv[1:]) else None
        errs = pack_web(args.pack_web, target_dir=pack_target)
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1 if errs else 0
    errs = check_repo(args.target)
    for e in errs:
        print(f"ERROR: {e}", file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
