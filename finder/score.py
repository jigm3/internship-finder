"""Relevance tiers.

A = health/biotech research or health-tech SWE/data/AI (builds both tracks)
B = health-industry business/ops/analytics, global health
C = healthcare finance (healthcare banking/PE/VC/equity research)
X = not relevant (dropped)

With ANTHROPIC_API_KEY set, Claude classifies companies once (cached) and then
scores each candidate listing (cached by id). Without a key, keyword rules run.
"""
import json
import os
import re

MODEL = os.environ.get("FINDER_MODEL", "claude-haiku-5-5")

HEALTH_WORDS = re.compile(
    r"health|clinic|medical|medicine|biomed|pharma|biotech|bioinformatic|computational bio|"
    r"genom|genetic|life science|drug|therapeut|oncolog|cancer|neuro|patient|hospital|"
    r"\bcare\b|nursing|surg|patholog|radiolog|cardio|immun|vaccine|molecular|cell biology|"
    r"protein|biolog|epidemiolog|public health|global health|ehr|payer|medicaid|medicare",
    re.I,
)
FALSE_HEALTH = re.compile(
    r"\behs\b|environment(al)?,? health|health,? (and|&) safety|workplace safety|"
    r"safety training|package health|system health|battery|vehicle|automotive|network health|"
    r"fleet|state of health|structural health|machine health|plant health|soil|crop|"
    r"animal health",
    re.I,
)
TECH_OR_RESEARCH = re.compile(
    r"software|engineer|developer|data|machine learning|\bml\b|\bai\b|artificial intel|"
    r"analytic|computational|bioinformatic|research|scientist|\blab\b|r&d|quantitative|"
    r"algorithm|aiml|ai/ml|informatics|model|platform|cloud|security|product|technical staff|statistic|"
    r"biometric|pharmacolog|discovery|biology|immunolog|oncolog|assay|translational|"
    r"precision medicine|clinical|bioscience|genomic|sequencing",
    re.I,
)
FINANCE_WORDS = re.compile(
    r"investment bank|banking|private equity|venture|equity research|\bm&a\b|capital markets|"
    r"investment|asset management|hedge fund|credit|leveraged finance|corporate finance",
    re.I,
)

# Seed list for the no-API-key fallback (Claude's company classification replaces it).
HEALTH_COMPANIES = re.compile(
    r"genentech|roche|regeneron|pfizer|merck|johnson ?& ?johnson|\bj&j\b|janssen|novartis|"
    r"amgen|gilead|bristol[- ]myers|abbvie|moderna|biogen|vertex|eli lilly|lilly|sanofi|"
    r"astrazeneca|gsk|glaxo|novo nordisk|takeda|bayer|boehringer|organon|zoetis human|"
    r"illumina|tempus|flatiron|epic systems|\bepic\b|cvs|aetna|elevance|anthem|carelon|"
    r"unitedhealth|optum|humana|cigna|evernorth|oscar health|centene|molina|kaiser|"
    r"blue cross|blue shield|bcbs|highmark|independence blue|horizon (blue|bcbs|health)|hinge health|abridge|"
    r"commure|komodo|verily|calico|medtronic|stryker|intuitive surgical|boston scientific|"
    r"becton|\bbd\b|philips|ge ?health|siemens healthineers|cerner|oracle health|athena|"
    r"zocdoc|hims|\bro\b|memorial sloan|\bmsk\b|mount sinai|nyu langone|northwell|"
    r"new ?york[- ]presbyterian|penn medicine|university of pennsylvania health|chop|"
    r"children's hospital|jefferson health|iqvia|veeva|insitro|recursion|10x genomics|"
    r"natera|guardant|grail|danaher|thermo fisher|labcorp|quest diagnostics|exact sciences|"
    r"cardinal health|mckesson|cencora|amerisource|walgreens|vizient|premier inc|"
    r"flagship pioneering|broad institute|dana[- ]farber|mass general|brigham|"
    r"cleveland clinic|mayo clinic|stanford health|ucsf|cedars[- ]sinai|fred hutch|"
    r"seattle children|providence|northwestern medicine|rush university|ann ?& ?robert|"
    r"lurie|abbott|baxter|edwards lifesciences|dexcom|insulet|masimo|resmed|align|"
    r"olympus|hologic|zimmer|smith ?& ?nephew|teleflex|integra\b|globus medical|"
    r"neuralink|butterfly|nuvation|formation bio|benchling|schrodinger|doximity|"
    r"teladoc|amwell|headway|spring health|lyra|cityblock|devoted health|clover health|"
    r"alignment health|included health|carbon health|one medical|forward|color health|"
    r"freenome|caris|foundation medicine|invitae|myriad|nference|pathai|paige|viz\.ai|"
    r"rad ai|nuance|suki|nabla|ambience|tennr|cohere health|infinitus|sword health|absci|"
    r"ascension|cell signaling|biohub|elucid|fortrea|genmd|\bhcsc\b|innovaccer|lila sciences|"
    r"medline|multiply labs|truveta|universal health|^waters$|zoll|ancestry|^intuitive$|"
    r"health|medical|\bbio|pharma|therapeut|genomic|neuro|clinic|\bcare\b|life science|"
    r"diagnostic|\brx\b|surgical|hospital|oncology|\bmed\b",
    re.I,
)


# ------------------------------------------------------------------ rules fallback
def rule_tier(rec, company_cat=None):
    title, company = rec["title"], rec["company"]
    health_co = company_cat == "healthcare" if company_cat else bool(HEALTH_COMPANIES.search(company))
    finance_co = company_cat == "finance" if company_cat else False
    title_health = bool(HEALTH_WORDS.search(title)) and not FALSE_HEALTH.search(title)
    if FALSE_HEALTH.search(title):
        return "X", ""
    if (title_health or health_co) and (finance_co or FINANCE_WORDS.search(title)) and not health_co:
        return "C", "Healthcare-focused finance role"
    if health_co and TECH_OR_RESEARCH.search(title):
        return "A", "Tech/research role at a health company"
    if title_health and TECH_OR_RESEARCH.search(title):
        return "A", "Health-focused tech/research role"
    if health_co or title_health:
        return "B", "Health-industry role"
    return "X", ""


# ------------------------------------------------------------------ Claude scoring
def _client():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        return None
    return anthropic.Anthropic()


def _ask_json(client, prompt, max_tokens=4000):
    msg = client.messages.create(
        model=MODEL, max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
    return json.loads(m.group(1)) if m else None


def classify_companies(client, names, cache):
    todo = sorted({n for n in names if n and n not in cache})
    for i in range(0, len(todo), 120):
        batch = todo[i:i + 120]
        prompt = (
            "Classify each company by its main industry. Answer with one JSON object mapping "
            "each exact company name to one of: \"healthcare\" (hospitals and health systems, "
            "insurers/payers, pharma, biotech, medical devices, diagnostics, health-tech, "
            "health research institutes), \"finance\" (banks, investment banks, private equity, "
            "venture capital, asset managers, hedge funds), or \"other\". If unsure, use "
            "\"other\". JSON only.\n\n" + "\n".join(batch)
        )
        try:
            res = _ask_json(client, prompt) or {}
        except Exception as e:  # keep the run going; uncached names retry next run
            print("company classification failed:", e)
            continue
        for n in batch:
            if n in res:
                cache[n] = res[n]


def score_listings(client, recs, profile, cache):
    todo = [r for r in recs if r["id"] not in cache]
    for i in range(0, len(todo), 30):
        batch = todo[i:i + 30]
        items = [{"id": r["id"], "company": r["company"], "title": r["title"],
                  "location": ", ".join(r["locations"][:3])} for r in batch]
        prompt = (
            "You are screening internship listings for one student. Student profile:\n"
            f"{profile}\n\n"
            "Give each listing a tier:\n"
            "A = health/biotech/clinical research, or software/data/AI work in healthcare or "
            "life sciences. Builds both his CS and premed tracks.\n"
            "B = other roles in the health industry: business, operations, analytics, policy, "
            "global health.\n"
            "C = finance roles focused on healthcare (healthcare banking, healthcare PE/VC, "
            "biotech equity research).\n"
            "X = not related to human health or medicine (including 'health' meaning workplace "
            "safety, system/battery/vehicle health, animal or crop health), or not open to an "
            "undergraduate.\n"
            "For A/B/C, add a reason of at most 14 words on why it fits him. Answer with a JSON "
            "array of {\"id\", \"tier\", \"why\"}. JSON only.\n\n"
            + json.dumps(items)
        )
        try:
            res = _ask_json(client, prompt) or []
        except Exception as e:
            print("listing scoring failed:", e)
            continue
        for row in res:
            if isinstance(row, dict) and row.get("id") in {r["id"] for r in batch}:
                tier = str(row.get("tier", "X")).upper()[:1]
                cache[row["id"]] = {"tier": tier if tier in "ABCX" else "X",
                                    "why": str(row.get("why", ""))[:140]}


def score_all(recs, profile, cache):
    """Attach rec['tier'] and rec['why']. cache = {'companies': {}, 'listings': {}}."""
    client = _client()
    companies = cache.setdefault("companies", {})
    listings = cache.setdefault("listings", {})
    if client:
        classify_companies(client, [r["company"] for r in recs], companies)
    candidates = []
    for r in recs:
        cat = companies.get(r["company"]) if client else None
        tier, why = rule_tier(r, cat)
        r["tier"], r["why"] = tier, why
        # Send anything plausibly relevant to Claude, including finance firms with a
        # health keyword (tier C) and health companies' non-obvious roles.
        plausible = (cat in ("healthcare",) or tier != "X"
                     or (cat == "finance" and HEALTH_WORDS.search(r["title"])))
        if client and plausible:
            candidates.append(r)
    if client and candidates:
        score_listings(client, candidates, profile, listings)
        for r in candidates:
            hit = listings.get(r["id"])
            if hit:
                r["tier"], r["why"] = hit["tier"], hit["why"]
    return bool(client)
