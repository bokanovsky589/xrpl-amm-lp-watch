"""OpenDART (Korea FSS electronic disclosure) client with English output.

Each user supplies their own free OpenDART API key: the OpenDART terms (article 19-2)
say a member must not let a third party use their key, so this tool never ships one.
"""
import io
import json
import re
import time
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, timedelta

BASE = "https://opendart.fss.or.kr/api/"

STATUS = {
    "000": "ok", "010": "unregistered API key", "011": "API key not allowed", "012": "IP not allowed",
    "013": "no data", "014": "file not found", "020": "request limit exceeded", "021": "too many companies",
    "100": "invalid field value", "101": "inappropriate access", "800": "system maintenance", "900": "undefined error",
    "901": "API key expired (personal info retention period ended)",
}

REPORT_CODES = {"annual": "11011", "half": "11012", "q1": "11013", "q3": "11014"}

# Common filing titles, Korean -> English. Matched after removing brackets and spaces.
REPORT_EN = {
    "사업보고서": "Annual report",
    "반기보고서": "Half-year report",
    "분기보고서": "Quarterly report",
    "감사보고서제출": "Audit report submitted",
    "주요사항보고서": "Material event report",
    "임원ㆍ주요주주특정증권등소유상황보고서": "Insider / major shareholder ownership report",
    "주식등의대량보유상황보고서": "Large shareholding report (5% rule)",
    "기업설명회(IR)개최": "Investor relations (IR) session",
    "현금ㆍ현물배당결정": "Cash / in-kind dividend decision",
    "단일판매ㆍ공급계약체결": "Single sales / supply contract",
    "유상증자결정": "Paid-in capital increase decision",
    "무상증자결정": "Bonus issue decision",
    "자기주식취득결정": "Treasury share purchase decision",
    "자기주식처분결정": "Treasury share disposal decision",
    "자기주식소각결정": "Treasury share cancellation decision",
    "연결재무제표기준영업(잠정)실적(공정공시)": "Preliminary operating results, consolidated (fair disclosure)",
    "영업(잠정)실적(공정공시)": "Preliminary operating results (fair disclosure)",
    "타법인주식및출자증권취득결정": "Acquisition of shares in another company",
    "최대주주변경": "Change of largest shareholder",
    "전환사채권발행결정": "Convertible bond issue decision",
    "주주총회소집결의": "Shareholders' meeting convocation",
    "정기주주총회결과": "Annual shareholders' meeting results",
    "증권신고서(지분증권)": "Securities registration statement (equity)",
    "투자설명서": "Prospectus",
    "기타경영사항(자율공시)": "Other management matters (voluntary)",
}
PREFIX_EN = {"기재정정": "Amended", "첨부정정": "Attachment amended", "첨부추가": "Attachment added",
             "변경등록": "Change registration", "연장결정": "Extension", "발행조건확정": "Terms fixed", "정정명령부과": "Correction ordered"}

ACCOUNT_EN = {
    "유동자산": "current_assets", "비유동자산": "non_current_assets", "자산총계": "total_assets",
    "유동부채": "current_liabilities", "비유동부채": "non_current_liabilities", "부채총계": "total_liabilities",
    "자본금": "share_capital", "이익잉여금": "retained_earnings", "자본총계": "total_equity",
    "매출액": "revenue", "영업수익": "revenue", "영업이익": "operating_income", "영업이익(손실)": "operating_income",
    "법인세차감전순이익": "profit_before_tax", "법인세비용차감전순이익": "profit_before_tax",
    "법인세차감전순이익(손실)": "profit_before_tax", "법인세비용차감전순이익(손실)": "profit_before_tax",
    "당기순이익": "net_income", "당기순이익(손실)": "net_income",
}


class DartError(Exception):
    pass


def _get(path, params, raw=False):
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    last = ""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                body = r.read()
        except Exception as e:
            last = str(e)
            time.sleep(2 + 3 * attempt)
            continue
        if raw:
            if body[:2] == b"PK":
                return body
            body_json = json.loads(body.decode("utf-8", "ignore") or "{}") if body.strip().startswith(b"{") else {}
            st = body_json.get("status") or _xml_status(body)
            raise DartError(f"{st}: {STATUS.get(st, body_json.get('message', 'unknown'))}")
        d = json.loads(body)
        st = d.get("status")
        if st == "013":
            return None
        if st == "020":
            raise DartError("020: request limit exceeded for this API key")
        if st != "000":
            raise DartError(f"{st}: {STATUS.get(st, d.get('message', 'unknown'))}")
        return d
    raise DartError(f"OpenDART did not answer: {last}")


def _xml_status(body):
    m = re.search(rb"<status>(\d+)</status>", body)
    return m.group(1).decode() if m else "900"


def translate_report(name):
    """'[기재정정]사업보고서 (2025.12)' -> 'Amended: Annual report (2025.12)'; None when unknown."""
    tags = re.findall(r"\[([^\]]+)\]", name)
    core = re.sub(r"\[[^\]]+\]", "", name)
    period = re.search(r"\(\d{4}\.\d{2}\)", core)
    key = re.sub(r"\(\d{4}\.\d{2}\)", "", core).replace(" ", "")
    en = REPORT_EN.get(key)
    if en is None:
        return None
    pre = ", ".join(PREFIX_EN.get(t.replace(" ", ""), t) for t in tags)
    return (pre + ": " if pre else "") + en + (" " + period.group(0) if period else "")


def load_corp_codes(key):
    """All registered companies: list of dicts with corp_code, name_ko, name_en, stock_code."""
    z = zipfile.ZipFile(io.BytesIO(_get("corpCode.xml", {"crtfc_key": key}, raw=True)))
    root = ET.fromstring(z.read(z.namelist()[0]))
    out = []
    for el in root.iter("list"):
        g = lambda t: (el.findtext(t) or "").strip()
        out.append({"corp_code": g("corp_code"), "name_ko": g("corp_name"), "name_en": g("corp_eng_name"),
                    "stock_code": g("stock_code")})
    return out


def find_company(corps, query):
    """Match a 6-digit stock code, an 8-digit corp code, or a Korean/English name (exact, then contains;
    listed companies first)."""
    q = query.strip()
    if re.fullmatch(r"\d{6}", q):
        hits = [c for c in corps if c["stock_code"] == q]
    elif re.fullmatch(r"\d{8}", q):
        hits = [c for c in corps if c["corp_code"] == q]
    else:
        ql = q.lower().replace(" ", "")
        norm = lambda s: s.lower().replace(" ", "")
        hits = [c for c in corps if ql in (norm(c["name_ko"]), norm(c["name_en"]))]
        if not hits:
            hits = [c for c in corps if ql in norm(c["name_ko"]) or (c["name_en"] and ql in norm(c["name_en"]))]
    hits.sort(key=lambda c: (c["stock_code"] == "", len(c["name_ko"])))
    return hits[0] if hits else None


def company_profile(key, corp_code):
    d = _get("company.json", {"crtfc_key": key, "corp_code": corp_code})
    if d is None:
        return None
    cls = {"Y": "KOSPI", "K": "KOSDAQ", "N": "KONEX", "E": "Other"}
    return {"name_ko": d.get("corp_name"), "name_en": d.get("corp_name_eng"), "stock_code": d.get("stock_code"),
            "market": cls.get(d.get("corp_cls"), d.get("corp_cls")), "ceo": d.get("ceo_nm"),
            "industry_code": d.get("induty_code"), "established": d.get("est_dt"),
            "fiscal_year_end_month": d.get("acc_mt"), "website": d.get("hm_url"), "address_ko": d.get("adres")}


def recent_filings(key, corp_code, days=30, limit=50):
    end = date.today()
    d = _get("list.json", {"crtfc_key": key, "corp_code": corp_code, "bgn_de": (end - timedelta(days=days)).strftime("%Y%m%d"),
                           "end_de": end.strftime("%Y%m%d"), "page_count": min(limit, 100)})
    if d is None:
        return []
    return [{"date": f["rcept_dt"][:4] + "-" + f["rcept_dt"][4:6] + "-" + f["rcept_dt"][6:],
             "title_ko": f["report_nm"].strip(), "title_en": translate_report(f["report_nm"]),
             "filer": f.get("flr_nm"), "receipt_no": f["rcept_no"],
             "url": "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=" + f["rcept_no"]} for f in d.get("list", [])]


def _num(s):
    s = (s or "").replace(",", "").strip()
    try:
        return int(s)
    except ValueError:
        return None


def key_financials(key, corp_code, year, report="annual"):
    """Main accounts; consolidated (CFS) when available, else separate (OFS). Amounts in KRW."""
    d = _get("fnlttSinglAcnt.json", {"crtfc_key": key, "corp_code": corp_code, "bsns_year": str(year),
                                     "reprt_code": REPORT_CODES[report]})
    if d is None:
        return None
    rows = d.get("list", [])
    basis = "CFS" if any(r.get("fs_div") == "CFS" for r in rows) else "OFS"
    cur, prev = {}, {}
    for r in rows:
        if r.get("fs_div") != basis:
            continue
        en = ACCOUNT_EN.get((r.get("account_nm") or "").replace(" ", ""))
        if en and en not in cur:
            cur[en], prev[en] = _num(r.get("thstrm_amount")), _num(r.get("frmtrm_amount"))
    return {"year": int(year), "report": report, "basis": "consolidated" if basis == "CFS" else "separate",
            "currency": rows[0].get("currency", "KRW") if rows else "KRW", "current": cur, "previous_period": prev}
