"""Eligibility rules: location (target metros), degree level, term, and flags."""
import re

# ---------------------------------------------------------------- locations
OUR_STATES = {
    "new york": "NY", "new jersey": "NJ", "pennsylvania": "PA", "california": "CA",
    "massachusetts": "MA", "illinois": "IL", "washington": "WA", "delaware": "DE",
    "connecticut": "CT",
}
ABBR_RE = re.compile(r"(?<![A-Z])(NY|NJ|PA|CA|MA|IL|WA|DE|CT)(?![A-Z])")
FOREIGN_RE = re.compile(
    r"canada|\buk\b|united kingdom|london|ireland|india|germany|france|spain|japan|china|"
    r"singapore|israel|mexico|brazil|netherlands|poland|australia|korea|taiwan|switzerland|"
    r"\bqc\b|\bon\b,|ontario|toronto|vancouver, bc|\bbc\b",
    re.I,
)
DC_RE = re.compile(r"washington,?\s*d\.?c|district of columbia|\bdc\b", re.I)

# Cities that identify a metro without a state attached.
BARE_CITY = {
    "nyc": "NYC", "new york": "NYC", "new york city": "NYC", "manhattan": "NYC",
    "brooklyn": "NYC", "queens": "NYC", "bronx": "NYC",
    "sf": "California", "south sf": "California", "san francisco": "California",
    "bay area": "California", "los angeles": "California", "san diego": "California",
    "silicon valley": "California", "palo alto": "California",
    "seattle": "Seattle", "boston": "Boston", "chicago": "Chicago",
    "philadelphia": "Philly", "philly": "Philly",
}
NY_UPSTATE = {
    "albany", "buffalo", "rochester", "syracuse", "ithaca", "binghamton", "schenectady",
    "troy", "utica", "poughkeepsie", "kingston", "saratoga springs", "plattsburgh", "corning",
    "latham", "endicott", "fishkill", "hopewell junction", "east fishkill", "watertown",
    "malta", "niskayuna", "rome", "glens falls", "jamestown", "elmira", "oneonta", "cortland",
    "oswego", "potsdam", "canton", "geneva", "batavia", "lockport", "niagara falls",
    "amherst", "tonawanda", "cheektowaga", "henrietta", "webster", "pittsford", "victor",
    "liverpool", "clifton park", "east syracuse", "owego", "johnson city", "vestal",
}
CT_NYC = {"stamford", "greenwich", "norwalk", "darien", "westport", "new canaan", "danbury"}
PHILLY = {
    "philadelphia", "bala cynwyd", "conshohocken", "west conshohocken", "king of prussia",
    "wayne", "radnor", "malvern", "plymouth meeting", "blue bell", "horsham",
    "fort washington", "exton", "west chester", "ardmore", "bryn mawr", "media",
    "chesterbrook", "berwyn", "collegeville", "norristown", "lansdale", "newtown square",
    "spring house", "chalfont", "doylestown", "warminster", "trevose", "bensalem", "newtown",
    "yardley", "willow grove", "jenkintown", "abington", "wynnewood", "villanova", "paoli",
    "devon", "audubon", "oaks", "phoenixville", "glen mills", "chester", "upper gwynedd",
    "north wales", "ambler", "montgomeryville", "langhorne", "levittown", "feasterville",
    "upper providence", "gwynedd", "fort washington", "east norriton", "lafayette hill",
    "wilmington", "newark",  # Delaware side of the metro
}
MA_FAR = {
    "springfield", "worcester", "amherst", "pittsfield", "northampton", "holyoke", "westfield",
    "chicopee", "fitchburg", "leominster", "north adams", "williamstown", "great barrington",
    "greenfield", "sturbridge", "shrewsbury",
}
IL_FAR = {
    "champaign", "urbana", "peoria", "springfield", "rockford", "bloomington", "normal",
    "decatur", "carbondale", "moline", "rock island", "quincy", "galesburg", "danville",
    "effingham", "mattoon", "kankakee",
}
WA_FAR = {
    "spokane", "richland", "kennewick", "pasco", "pullman", "yakima", "vancouver",
    "wenatchee", "walla walla", "bellingham", "mount vernon", "longview", "moses lake",
    "quincy", "ellensburg",
}


def _city_part(loc, state_token):
    s = loc
    if state_token:
        s = re.sub(re.escape(state_token), " ", s, flags=re.I)
    s = re.sub(r"\b(usa|us|united states)\b", " ", s, flags=re.I)
    s = re.sub(r"[,\-–()/|]", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def metro(loc):
    """Map one location string to a target metro label, or None if outside them."""
    if not loc:
        return None
    low = loc.lower()
    if "remote" in low:
        return None if FOREIGN_RE.search(low) else "Remote"
    if FOREIGN_RE.search(loc) or DC_RE.search(loc):
        return None

    state, token = None, None
    for name, abbr in OUR_STATES.items():
        if re.search(rf"\b{name}\b", low):
            # "New York" alone is the city; "New York, NY" also lands as NY.
            state, token = abbr, name
            break
    if not state:
        m = ABBR_RE.search(loc.upper())
        if m:
            state, token = m.group(1), m.group(1)

    if not state:
        return BARE_CITY.get(re.sub(r"[^a-z ]", "", low).strip())

    city = _city_part(loc, token)
    if token == "new york" and not city:
        return "NYC"
    if state == "NY":
        return None if city in NY_UPSTATE else "NYC"
    if state == "NJ":
        return "NJ"
    if state == "CT":
        return "NYC" if city in CT_NYC else None
    if state in ("PA", "DE"):
        if state == "DE":
            return "Philly" if city in {"wilmington", "newark", "new castle", ""} else None
        return "Philly" if city in PHILLY else None
    if state == "CA":
        return "California"
    if state == "MA":
        return None if city in MA_FAR else "Boston"
    if state == "IL":
        return None if city in IL_FAR else "Chicago"
    if state == "WA":
        return None if city in WA_FAR else "Seattle"
    return None


def metros(locations):
    seen = []
    for loc in locations:
        m = metro(loc)
        if m and m not in seen:
            seen.append(m)
    return seen


# ---------------------------------------------------------------- eligibility
# Jigme graduates May 2028: Spring 2027 through Spring 2028 are all in school.
OK_TERMS = {"Spring 2027", "Summer 2027", "Fall 2027", "Winter 2027", "Spring 2028",
            "Winter 2028"}
NOT_UNDERGRAD = re.compile(
    r"\bph\.?\s?d\b|\bmba\b|\bpharm\.?\s?d\b|\bmaster'?s\b|\bgraduate\b|\bgrad intern|"
    r"\bpostdoc|\bdoctoral|\bresidency\b|\bmedical student|\bm\.?d\.? student|\blaw clerk|"
    r"\bj\.?d\.?\b|pharmacy grad|\bhigh school\b|\bfellowship\b.*\bgraduate|\bms student",
    re.I,
)
UNDERCLASS = re.compile(
    r"freshm|sophomore|first[- ]year|second[- ]year|underclass|\bexplore\b|\bstep\b", re.I
)
COOP = re.compile(r"\bco-?op\b", re.I)
MAX_AGE_NO_TERM = 150 * 86400  # listings with no stated term must be fairly recent


def check(rec, now):
    """Return (eligible, flags, metros)."""
    flags = []
    ms = metros(rec["locations"])
    if not ms:
        return False, flags, ms
    degrees = rec.get("degrees") or []
    if degrees and "Bachelor's" not in degrees:
        return False, flags, ms
    if NOT_UNDERGRAD.search(rec["title"]):
        return False, flags, ms
    terms = rec.get("terms") or []
    if terms:
        if not any(t in OK_TERMS for t in terms):
            return False, flags, ms
    else:
        if rec.get("posted") and now - rec["posted"] > MAX_AGE_NO_TERM:
            return False, flags, ms
        flags.append("Term not stated")
    if UNDERCLASS.search(rec["title"]):
        flags.append("May be for freshmen/sophomores")
    if COOP.search(rec["title"]):
        flags.append("Co-op: may be full-time during a semester")
    return True, flags, ms
