"""Dev Python Import Graph Analyzer."""
import ast, argparse, sys
from dataclasses import dataclass, field

def print_header(title):
    """Print a clear section header."""
    line = "=" * max(40, len(title) + 4)
    print(line); print(f"  {title}"); print(line)

def format_table(headers, rows):
    """Return an aligned plain-text table."""
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    def fmt(row):
        return " | ".join(str(c).ljust(widths[i]) for i, c in enumerate(row))
    sep = "-+-".join("-" * w for w in widths)
    return "\n".join([fmt(headers), sep] + [fmt(r) for r in rows])

def bar(value, maximum, width=24):
    """Return a text progress bar."""
    if maximum <= 0:
        return "[" + "-" * width + "]"
    filled = int(round(width * min(value, maximum) / maximum))
    return "[" + "#" * filled + "-" * (width - filled) + "]"

def clamp(value, low, high):
    return max(low, min(high, value))

def mean(values):
    return sum(values)/len(values) if values else 0.0

def median(values):
    if not values: return 0.0
    s=sorted(values); n=len(s)
    return s[n//2] if n%2 else (s[n//2-1]+s[n//2])/2

def percentage(part, whole):
    return round(100*part/whole,1) if whole else 0.0

def chunked(items, size):
    """Yield successive chunks of a sequence."""
    for i in range(0, len(items), size):
        yield items[i:i+size]

def dedupe(items):
    """Remove duplicates while preserving order."""
    seen=set(); out=[]
    for item in items:
        if item not in seen:
            seen.add(item); out.append(item)
    return out

def word_wrap(text, width=72):
    """Wrap text to a maximum width without breaking words."""
    lines=[]; current=""
    for word in text.split():
        if len(current)+len(word)+1>width and current:
            lines.append(current); current=word
        else:
            current=(current+" "+word).strip()
    if current: lines.append(current)
    return lines

def pluralise(count, singular, plural=None):
    return singular if count==1 else (plural or singular+"s")

def safe_divide(a, b, default=0.0):
    return a/b if b else default

def summarise_numbers(values):
    """Return count/min/max/mean/median for a numeric list."""
    if not values: return {"count":0}
    return {"count":len(values),"min":min(values),"max":max(values),
            "mean":round(mean(values),2),"median":median(values)}

STDLIB=set(sys.stdlib_module_names) if hasattr(sys,"stdlib_module_names") else {"os","sys","re","json"}

@dataclass
class ModuleInfo:
    name:str; imports:set=field(default_factory=set); used:set=field(default_factory=set)
    @property
    def unused(self): return sorted(self.imports-self.used)

def analyse_source(source,name="module"):
    tree=ast.parse(source); info=ModuleInfo(name)
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            for a in node.names: info.imports.add((a.asname or a.name).split(".")[0])
        elif isinstance(node,ast.ImportFrom):
            for a in node.names: info.imports.add(a.asname or a.name)
        elif isinstance(node,ast.Name): info.used.add(node.id)
        elif isinstance(node,ast.Attribute) and isinstance(node.value,ast.Name): info.used.add(node.value.id)
    return info

def classify(module,local):
    if module in local: return "local"
    if module in STDLIB: return "stdlib"
    return "third-party"

def find_cycles(graph):
    cycles=[]; visited=set(); stack=[]
    def dfs(node):
        visited.add(node); stack.append(node)
        for nxt in graph.get(node,[]):
            if nxt in stack: cycles.append(stack[stack.index(nxt):]+[nxt])
            elif nxt not in visited and nxt in graph: dfs(nxt)
        stack.pop()
    for n in graph:
        if n not in visited: dfs(n)
    return cycles

SOURCES={
 "app":"import os, json\nfrom utils import helper\nimport requests\nprint(os.getcwd(), json.dumps({}), helper())\n",
 "utils":"import re\nfrom models import User\ndef helper(): return re.sub('a','b','a')\n",
 "models":"from utils import helper\nclass User: pass\nprint(helper)\n",
 "clean":"import math\nprint(math.sqrt(16))\n",
}

# --- Reporting helpers ---------------------------------------------------
def to_markdown_table(headers, rows):
    """Render rows as a GitHub-flavoured Markdown table."""
    head = "| " + " | ".join(str(h) for h in headers) + " |"
    sep = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join([head, sep] + body)

def bullet_list(items, marker="-"):
    """Return items as a simple bullet list."""
    return "\n".join(f"{marker} {item}" for item in items)

def numbered_list(items):
    """Return items as a numbered list."""
    return "\n".join(f"{i}. {item}" for i, item in enumerate(items, 1))

def truncate(text, width=60, suffix="..."):
    """Shorten text to width characters, adding a suffix if cut."""
    text = str(text)
    if len(text) <= width:
        return text
    return text[: max(0, width - len(suffix))].rstrip() + suffix

def rating_label(score, maximum=100):
    """Convert a numeric score into a short quality label."""
    pct = percentage(score, maximum)
    if pct >= 90:
        return "excellent"
    if pct >= 75:
        return "good"
    if pct >= 55:
        return "fair"
    return "needs work"

def demo():
    print_header("Dev Python Import Graph Analyzer")
    local=set(SOURCES); graph={}
    for name,src in SOURCES.items():
        info=analyse_source(src,name)
        # map imported names back to local modules where possible
        graph[name]=[i for i in info.imports if i in local]
        kinds=", ".join(f"{i}({classify(i,local)})" for i in sorted(info.imports))
        print(f"\n{name}.py imports: {kinds}")
        print("  unused:",info.unused or "none")
    print("\nLocal graph:",graph)
    cycles=find_cycles(graph)
    print("Cycles:",cycles or "none")
    for c in cycles: print("  !"," -> ".join(c))
    print("\nTip: break cycles by moving shared code into a third module.")
def main():
    p=argparse.ArgumentParser(); p.add_argument("--file"); a=p.parse_args()
    if a.file: print(analyse_source(open(a.file).read(),a.file))
    else: demo()
if __name__=="__main__": main()
