"""Extract the <script> block from v3.html and run structural checks:
   - balanced (), [], {}
   - no unterminated string / template / comment
   - every function referenced in drawScene / init actually exists
   - no leftover HTML we accidentally pasted into JS
"""
import re, sys, pathlib

HTML = pathlib.Path(r"C:\Users\rocky\Documents\computing_files\practice_files\doolmaking\v\v3.html")
src = HTML.read_text(encoding="utf-8")

m = re.search(r"<script>(.*?)</script>", src, re.S)
if not m:
    print("FAIL: no <script> block"); sys.exit(1)
js = m.group(1)
print(f"script chars: {len(js)}")

# ---------- 1. tokenizer: strip comments + strings, keep positions ----------
out = []
i, n = 0, len(js)
line = 1
errors = []
while i < n:
    ch = js[i]
    if ch == "\n":
        line += 1; out.append(ch); i += 1; continue
    # comments
    if ch == "/" and i + 1 < n and js[i+1] == "/":
        while i < n and js[i] != "\n":
            i += 1
        continue
    if ch == "/" and i + 1 < n and js[i+1] == "*":
        j = js.find("*/", i + 2)
        if j == -1:
            errors.append(f"line {line}: unterminated block comment"); break
        line += js.count("\n", i, j)
        i = j + 2
        continue
    # strings
    if ch in "\"'`":
        q = ch
        start_line = line
        i += 1
        closed = False
        while i < n:
            if js[i] == "\\":
                i += 2; continue
            if js[i] == "\n":
                line += 1
            if js[i] == q:
                closed = True; i += 1; break
            i += 1
        if not closed:
            errors.append(f"line {start_line}: unterminated {q} string")
        out.append("S")
        continue
    out.append(ch)
    i += 1

if errors:
    print("FAIL strings/comments:")
    for e in errors: print("  ", e)
    sys.exit(1)

code = "".join(out)

# ---------- 2. balanced delimiters ----------
stack = []
pairs = {")": "(", "]": "[", "}": "{"}
ln = 1
for idx, ch in enumerate(code):
    if ch == "\n":
        ln += 1
    elif ch in "([{":
        stack.append((ch, ln))
    elif ch in ")]}":
        if not stack:
            print(f"FAIL: stray {ch!r} at line {ln}"); sys.exit(1)
        op, ol = stack.pop()
        if op != pairs[ch]:
            print(f"FAIL: {op!r} opened line {ol} closed by {ch!r} at line {ln}"); sys.exit(1)
if stack:
    print("FAIL: unclosed delimiters:", stack[:5]); sys.exit(1)
print("OK  balanced (), [], {}")

# ---------- 3. leftover HTML/JSX ----------
for pat, label in [(r"</(div|span|canvas|script)\b", "closing HTML tag"),
                   (r"data-style\s*=", "leftover data-style attr"),
                   (r"\bhtml2canvas\b", "html2canvas reference")]:
    hits = [(code[:mm.start()].count("\n") + 1) for mm in re.finditer(pat, code)]
    if hits:
        print(f"WARN {label} on lines {hits[:6]}")

# ---------- 4. declared vs called functions ----------
declared = set(re.findall(r"function\s+([A-Za-z_$][\w$]*)\s*\(", code))
declared |= set(re.findall(r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:function|\()", code))
called = set(re.findall(r"(?<![\w.$])([a-z][\w$]*)\s*\(", code))
builtins = {
    "if","for","while","switch","catch","function","return","typeof","new","else","do",
    "requestAnimationFrame","setTimeout","clearTimeout","parseInt","parseFloat","isNaN",
    "String","Number","Boolean","Array","Object","Math","JSON","Date","console","fetch",
    "alert","performance","URL","Blob","Image","Element","Node","RegExp","Error","Promise",
    "getElementById","createElement","getContext","addEventListener","removeEventListener",
    "querySelectorAll","querySelector","appendChild","setAttribute","getAttribute","toBlob",
    "toDataURL","createObjectURL","revokeObjectURL","click","remove","includes","forEach",
    "filter","map","join","push","test","replace","trim","split","slice","substring","render",
}
missing = sorted(c for c in called - declared - builtins if not c.startswith("_"))
# only report names that look like our own helpers (declared elsewhere in file, camelCase)
unknown = []
for name in missing:
    if re.search(r"function\s+" + re.escape(name) + r"\b", code) is None and len(name) > 3:
        unknown.append(name)
print("declared fns:", len(declared))
print("called-but-not-declared:", sorted(called - declared - builtins))

# ---------- 5. required helpers present ----------
need = ["torsoPath","yarn","ball","scallops","scallopRing","cableKnit","CC","ell","rr","trap",
        "drawScene","drawTorso","drawLegs","drawShoes","drawArms","drawHands","drawHead",
        "drawFace","drawHairBack","drawHairFront","drawBangs","drawSideLocks","drawHat",
        "drawTop","drawPuffSleeves","drawBottom","drawStraps","drawApron","drawGroundShadow",
        "computePalette","topVisible","buildTexture","render","renderAll","fitPad","drawThumb",
        "refreshThumbs","scheduleThumbs","exportPNG","randomize","resetAll","toast","init",
        "buildPresets","buildHair","buildHat","buildTop","buildBottom","buildExtra","buildColors",
        "syncUI","makeOpt","snapshot","applyState","shade","rgba","hex2rgb","rng","legCenters"]
absent = [f for f in need if f not in declared]
if absent:
    print("FAIL missing helpers:", absent); sys.exit(1)
print("OK  all", len(need), "required helpers declared")

# ---------- 6. style options referenced by draw fns exist in OPTIONS ----------
import json
def block(name):
    mm = re.search(r"const\s+" + name + r"\s*=\s*\[(.*?)\n\];", code, re.S)
    return mm.group(1) if mm else ""
for group in ["hair","hat","top","bottom"]:
    keys = re.findall(r'\[\s*"([\w-]+)"\s*,', block("OPTIONS") if group=="hair" else "")
# simpler: pull each group separately
def group_keys(g):
    mm = re.search(r"\b" + g + r":\s*\[(.*?)\n\s*\](?=,|\s*\n)", code, re.S)
    return re.findall(r'\[\s*"([\w-]+)"\s*,', mm.group(1)) if mm else []
for g in ["hair","hat","top","bottom"]:
    ks = group_keys(g)
    print(f"OPTIONS.{g}: {len(ks)} -> {ks}")
    # each key must be handled somewhere in the draw code
    for k in ks:
        if f'"{k}"' not in code.replace(f'["{k}"', ""):
            print(f"  WARN option {g}/{k} never referenced in drawing code")

# ---------- 7. color slots ----------
slots = re.findall(r'\[\s*"(\w+)"\s*,\s*"[^"]+"\s*,\s*"(#[0-9a-fA-F]{6})"\s*\]', code)
print("color slots:", len(slots), [s[0] for s in slots])
pat = re.findall(r'\[\s*"(skin|eye|mouth|blush|hair|hat|trim|top|bottom|apron)"\s*,\s*"[^"]+"\s*,\s*"(#[0-9a-fA-F]{6})"\s*\]', code)
if len(pat) != 10:
    print("FAIL expected 10 color slots, got", len(pat)); sys.exit(1)
print("OK  10 color slots")

# ---------- 8. no CDN ----------
if re.search(r"https?://", src):
    for mm in re.finditer(r"https?://[^\s\"'<>]+", src):
        print("WARN external URL:", mm.group(0))
else:
    print("OK  zero external URLs (fully offline)")

print("\nall structural checks passed")
