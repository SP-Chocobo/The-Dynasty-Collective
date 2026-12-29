"""Read a KeepTradeCut export whose PDF carries NO TEXT LAYER (`#472`).

`data_merger.parse_keeptradecut_pdf` works off `extract_text` and is still the right reader for
an export that has text. The owner's 2026-12-29 captures do not: measured on them, **0
text-showing operators against 24,521 path operators, and no `/Font` resources at all** --
every glyph is drawn as Bezier curves. pypdf extracts nothing and poppler's `pdftotext`
extracts four characters from a four-page file. So that parser cannot read a single row, and
this module exists for exactly that case. It needs `pdftoppm` and `tesseract` on PATH.

HOW: render at 300dpi, OCR to word boxes, and rebuild the table from COLUMN GEOMETRY rather
than from line breaks -- OCR splits one visual row across two baselines whenever a name sits a
pixel off its digits, which happened on 6 of the first 14 rows.

EVERY ROW IS VALIDATED, because an OCR digit error is precisely the "plausible number about
something else" this repo refuses. A row is kept only if its rank, its position rank and its
value all agree with each other and with the row before it. Anything else is REPORTED with a
reason, never guessed at. Three defects found while building it, each of which produced a
clean-looking file:

  * The POS column boundary sat at x=1300. "WR98" starts at 1306 but the wider "WR100" starts
    at 1298, so every three-digit rank read as a blank position and was rejected -- the WR file
    looked like it stopped at rank 98 when it ran to 186.
  * Tesseract reads "TE1" as "TEL", which dropped Brock Bowers, the most valuable tight end on
    the board. `normalised_pos` resolves such glyphs AGAINST THE RANK COLUMN and rejects the
    row when they disagree, so it corrects rather than guesses.
  * The rookie badge R sits inside the name column and was being glued on ("Fernando Mendoza
    R"), which silently renamed 7 of the committed top 100 into absence.

WHAT IT CANNOT RECOVER: the owner's print loses about two rows at every page break -- ranks
23, 24, 56 and 57 are absent from all five files at the same spots, clipped at the paper edge.
Those are named in `missing_ranks`, not interpolated.
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

#: x-ranges at 300dpi. THE POS BOUNDARY IS 1250, NOT 1300, AND THAT MATTERS: a two-digit
#: "WR98" starts at x=1306, but a three-digit "WR100" is wider and starts at x=1298 -- eight
#: pixels the other side of a 1300 boundary. With it there, every row from WR100 to WR186 had
#: its position read as empty and was rejected, and the file looked like it stopped at 98.
#: Names end around x=900 at their longest, so 1250 clears them with room to spare.
COLUMNS = {"rank": (260, 400), "name": (400, 1250), "pos": (1250, 1500),
           "tier": (1500, 1800), "trend": (1800, 2100), "value": (2100, 2400)}
ROW_TOLERANCE = 30       # px; row pitch is ~95
POS_RE = re.compile(r"^(QB|RB|WR|TE|PICK)(\d+)$", re.I)

#: Glyphs tesseract confuses with digits in this font. Applied ONLY to the numeric tail of the
#: POS cell, and ONLY where the result then equals the row's own rank -- so this resolves an
#: ambiguous glyph against an independent signal rather than guessing at it. A wrong guess
#: fails that equality and the row is rejected exactly as before. Brock Bowers, TE1 and the
#: most valuable tight end on the board, was being dropped because his position read "TEL".
OCR_DIGITS = str.maketrans({"L": "1", "l": "1", "I": "1", "i": "1", "|": "1",
                            "O": "0", "o": "0", "D": "0", "S": "5", "s": "5",
                            "B": "8", "Z": "2", "z": "2", "G": "6", "q": "9", "Q": "9",
                            "T": "7", "A": "4", "g": "9", "b": "6"})


def normalised_pos(cell: str) -> str:
    """"TEL" -> "TE1". Position letters kept as-is; only the tail is translated."""
    cell = cell.replace(" ", "")
    m = re.match(r"^(QB|RB|WR|TE|PICK)(.*)$", cell, re.I)
    if not m:
        return cell
    return m.group(1).upper() + m.group(2).translate(OCR_DIGITS)



def tier_of(cell: str):
    """"Tier 12" -> 12. Absent stays absent -- never 0 (`#187`).

    DOES NOT RUN THE GLYPH MAP OVER THE WHOLE CELL. The first version did, and the map turns
    the word "Tier" itself into "71er" (T->7, i->1), so every row in the file came out at tier
    71 -- a plausible number, uniform enough to look deliberate, and wrong. The digits live at
    the END of the cell; the label in front of them is never numeric.
    """
    m = re.search(r"(\d+)\s*$", (cell or "").strip())
    return int(m.group(1)) if m else ""


def trend_of(cell: str):
    """KTC paints a direction arrow plus a magnitude; OCR renders the arrow as a stray letter
    ("v3", "a5", "A2"). The committed export already carries the MAGNITUDE only -- 499 of 499
    values are unsigned -- so the digit is the whole quantity and the arrow is discarded here
    exactly as it was there. No digit means no reading, not a zero."""
    m = re.search(r"(\d+)", (cell or ""))
    return int(m.group(1)) if m else ""


def ocr_words(pdf: Path, workdir: Path) -> list[dict]:
    workdir.mkdir(parents=True, exist_ok=True)
    stem = workdir / pdf.stem
    subprocess.run(["pdftoppm", "-r", "300", "-png", str(pdf), str(stem)], check=True)
    words = []
    for page_no, png in enumerate(sorted(workdir.glob(f"{pdf.stem}-*.png")), start=1):
        out = png.with_suffix("")
        subprocess.run(["tesseract", str(png), str(out), "tsv"],
                       check=True, capture_output=True)
        with open(out.with_suffix(".tsv"), newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE):
                text = (row.get("text") or "").strip()
                if not text:
                    continue
                words.append({"page": page_no, "x": int(row["left"]), "y": int(row["top"]),
                              "w": int(row["width"]), "conf": float(row["conf"]), "text": text})
    return words


def header_facts(words: list[dict]) -> dict:
    """The format metadata, read off the page rather than taken from the filename.

    The filename is the OWNER's label; this is the PAGE's own claim. Trusting the filename
    would let a mis-saved export blend 1QB values into a superflex file silently.
    """
    top = " ".join(w["text"] for w in sorted(
        (w for w in words if w["page"] == 1 and w["y"] < 400), key=lambda w: (w["y"], w["x"])))
    fmt = re.search(r"(Superflex|1QB|1\s*QB)\s*/\s*\.?5?\s*PPR", top, re.I)
    tep = re.search(r"TEP|TE\s*Premium", top, re.I)
    return {"header_text": top[:220],
            "format": fmt.group(0) if fmt else None,
            "superflex": bool(re.search(r"SUPERFLEX", top, re.I)),
            "te_premium": bool(tep),
            "crowdsourced": bool(re.search(r"CROWDSOURCED", top, re.I)),
            "updated": (m.group(1).strip() if (m := re.search(r"updated ([^|]{0,22}ago)", top)) else None)}


def rows_from(words: list[dict]) -> list[dict]:
    body = [w for w in words if w["y"] > 1050 or w["page"] > 1]
    clusters: list[list[dict]] = []
    for w in sorted(body, key=lambda w: (w["page"], w["y"])):
        if clusters and clusters[-1][0]["page"] == w["page"] \
                and abs(w["y"] - clusters[-1][0]["y"]) <= ROW_TOLERANCE:
            clusters[-1].append(w)
        else:
            clusters.append([w])
    out = []
    for cluster in clusters:
        cell = {k: [] for k in COLUMNS}
        for w in sorted(cluster, key=lambda w: w["x"]):
            for col, (lo, hi) in COLUMNS.items():
                if lo <= w["x"] < hi:
                    cell[col].append(w)
                    break
        out.append({"page": cluster[0]["page"], "y": cluster[0]["y"],
                    **{k: " ".join(w["text"] for w in v) for k, v in cell.items()},
                    "min_conf": min((w["conf"] for w in cluster if w["conf"] >= 0), default=-1)})
    return out


def validate(raw: list[dict], expected_start: int = 1) -> dict:
    """Turn OCR'd cells into rows, or into rejections that say why.

    SEPARATE FROM `parse` ON PURPOSE. All the judgement lives here and none of the IO does, so
    the rules can be tested against word boxes built by hand -- no `pdftoppm`, no `tesseract`,
    and no dependency on the owner's uploads still being on disk.
    """
    kept, rejected, missing = [], [], []
    expected = expected_start
    previous_value = None
    for r in raw:
        rank_txt, pos_txt, val_txt = r["rank"].strip(), r["pos"].strip(), r["value"].strip()
        if not (rank_txt or pos_txt or val_txt):
            continue
        why = None
        pos_match = POS_RE.match(normalised_pos(pos_txt))
        if not rank_txt.isdigit():
            why = f"rank {rank_txt!r} is not a number"
        elif not pos_match:
            why = f"position {pos_txt!r} does not read as POSn"
        elif not val_txt.isdigit():
            why = f"value {val_txt!r} is not a number"
        elif int(pos_match.group(2)) != int(rank_txt):
            # The row's two independent statements of its own position must agree. THIS is what
            # makes an OCR digit error detectable rather than plausible, and it is also what
            # makes `normalised_pos` a correction rather than a guess: a wrong normalisation
            # fails here and the row is rejected exactly as it would have been (`#56`).
            why = f"{pos_txt} disagrees with rank {rank_txt}"
        elif previous_value is not None and int(val_txt) > previous_value:
            why = f"value {val_txt} rises above the row above it ({previous_value})"
        if why:
            rejected.append({**r, "why": why, "expected_rank": expected})
            continue
        # A GAP IS RECORDED AND RESYNCED, NOT TREATED AS CORRUPTION. The owner's export loses
        # ~2 rows at every page break (page 1 ends at 22, shows a clipped 23, page 2 opens at
        # 25), so refusing everything after the first gap would throw away the whole file to
        # report one flaw. The missing ranks are named instead (`#187`).
        if int(rank_txt) != expected:
            missing.extend(range(expected, int(rank_txt)))
            expected = int(rank_txt)
        # THE ROOKIE BADGE IS NOT PART OF THE NAME. KTC paints a superscript R beside a
        # rookie, and it falls inside the name column's x-range, so OCR glues it on:
        # "Fernando Mendoza R". That silently renamed 7 of the committed top 100 and made
        # them read as absent. The committed schema carries `rookie` as its own column --
        # one fact, one field (`#126`).
        raw_name = r["name"].strip()
        is_rookie = bool(re.search(r"\s+R$", raw_name))
        clean_name = re.sub(r"\s+R$", "", raw_name).strip()
        kept.append({"rookie": is_rookie, "rank": int(rank_txt), "name": clean_name,
                     "position": pos_match.group(1).upper(),
                     "pos_rank": int(pos_match.group(2)),
                     "tier": tier_of(r["tier"]), "trend_30d": trend_of(r["trend"]),
                     "value": int(val_txt),
                     "min_conf": r.get("min_conf", -1), "page": r.get("page", 1)})
        previous_value = int(val_txt)
        expected += 1
    return {"rows": kept, "rejected": rejected, "missing_ranks": missing}


def parse(pdf: Path, workdir: Path) -> dict:
    """Render, OCR, and validate one export. IO here; judgement in `validate`."""
    words = ocr_words(pdf, workdir)
    raw = rows_from(words)
    result = validate(raw)
    return {"file": pdf.name, "facts": header_facts(words), "clusters": len(raw), **result}


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        pdf = Path(arg)
        result = parse(pdf, Path("/tmp/ktc-render") / pdf.stem)
        f = result["facts"]
        print(f"=== {pdf.name} ===")
        print(f"   superflex={f['superflex']} te_premium={f['te_premium']} "
              f"crowdsourced={f['crowdsourced']}")
        print(f"   kept {len(result['rows'])}, rejected {len(result['rejected'])}, "
              f"absent from the PDF {result['missing_ranks']}")
