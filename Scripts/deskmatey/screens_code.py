"""Code snippets for rendered code screens, written for this project (no copied code).

Each snippet: language, file, project, code, error (line, message), test failure lines, build lines, help lines.
"""
import html
import re

SNIPPETS = [
    dict(id="py_inventory", lang="python", ext="py", file="inventory.py", project="shelf-tracker",
         code='''from dataclasses import dataclass, field


@dataclass
class Item:
    name: str
    qty: int = 0
    tags: list[str] = field(default_factory=list)


class Inventory:
    def __init__(self):
        self.items: dict[str, Item] = {}

    def add(self, name: str, qty: int = 1) -> Item:
        item = self.items.setdefault(name, Item(name))
        item.qty += qty
        return item

    def remove(self, name: str, qty: int = 1) -> None:
        item = self.items[name]
        if item.qty < qty:
            raise ValueError(f"only {item.qty} {name} left")
        item.qty -= qty

    def low_stock(self, limit: int = 3) -> list[Item]:
        return [i for i in self.items.values() if i.qty <= limit]
''',
         error=(22, "KeyError: 'lamp'"),
         test=["FAILED tests/test_inventory.py::test_remove_more_than_stock - ValueError: only 2 lamp left",
               "FAILED tests/test_inventory.py::test_low_stock_default - AssertionError: assert 1 == 2",
               "========= 2 failed, 14 passed in 0.38s ========="],
         test_cmd="pytest -q",
         build=["Collecting requirements", "Building wheel for shelf-tracker (pyproject.toml) ...", "  copying src/shelf_tracker/inventory.py", "  running build_py"],
         build_cmd="pip install -e .",
         help=["usage: shelf [-h] [--db PATH] {add,remove,list} ...", "", "positional arguments:", "  {add,remove,list}", "    add       add items", "    remove    remove items",
               "", "options:", "  -h, --help  show this help message and exit", "  --db PATH   path to the database file"],
         help_cmd="shelf --help"),
    dict(id="py_weather", lang="python", ext="py", file="parse_readings.py", project="weather-log",
         code='''import csv
from statistics import mean
from pathlib import Path


def load(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def daily_average(rows: list[dict]) -> dict[str, float]:
    by_day: dict[str, list[float]] = {}
    for row in rows:
        day = row["time"][:10]
        by_day.setdefault(day, []).append(float(row["temp_c"]))
    return {day: round(mean(v), 1) for day, v in by_day.items()}


if __name__ == "__main__":
    rows = load(Path("data/readings.csv"))
    for day, avg in daily_average(rows).items():
        print(f"{day}  {avg:5.1f} C")
''',
         error=(15, "ValueError: could not convert string to float: 'n/a'"),
         test=["FAILED tests/test_parse.py::test_daily_average_skips_missing - ValueError: could not convert string to float: 'n/a'",
               "========= 1 failed, 6 passed in 0.12s ========="],
         test_cmd="pytest",
         build=["Resolving dependencies...", "Installing weather-log (0.4.0)", "  - Building wheel"],
         build_cmd="poetry install",
         help=["Help on function daily_average in module parse_readings:", "", "daily_average(rows: list[dict]) -> dict[str, float]", "    Average temperature per day, rounded to 0.1 C."],
         help_cmd="python -c \"help('parse_readings.daily_average')\""),
    dict(id="js_debounce", lang="javascript", ext="js", file="search-box.js", project="recipe-finder",
         code='''export function debounce(fn, wait = 250) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

export function setupSearch(input, list, fetchRecipes) {
  const render = (recipes) => {
    list.innerHTML = "";
    for (const r of recipes) {
      const li = document.createElement("li");
      li.textContent = `${r.title} (${r.minutes} min)`;
      list.appendChild(li);
    }
  };

  input.addEventListener("input", debounce(async (e) => {
    const q = e.target.value.trim();
    if (q.length < 2) return render([]);
    const recipes = await fetchRecipes(q);
    render(recipes.slice(0, 20));
  }));
}
''',
         error=(13, "TypeError: Cannot read properties of undefined (reading 'title')"),
         test=["FAIL  test/search-box.test.js", "  x renders at most 20 results (12 ms)", "    Expected length: 20", "    Received length: 0",
               "Tests:       1 failed, 9 passed, 10 total"],
         test_cmd="npm test",
         build=["> recipe-finder@1.3.0 build", "> bundler build src --out dist", "  transforming (124) src/search-box.js", "  rendering chunks..."],
         build_cmd="npm run build",
         help=["Usage: npm <command>", "", "npm install        install all the dependencies in your project", "npm install <foo>  add the <foo> dependency to your project",
               "npm test           run this project's tests", "npm run <foo>      run the script named <foo>"],
         help_cmd="npm help"),
    dict(id="ts_cart", lang="typescript", ext="ts", file="cart.ts", project="corner-shop",
         code='''export interface LineItem {
  sku: string;
  price: number;
  qty: number;
}

export class Cart {
  private items = new Map<string, LineItem>();

  add(item: LineItem): void {
    const prev = this.items.get(item.sku);
    if (prev) {
      prev.qty += item.qty;
    } else {
      this.items.set(item.sku, { ...item });
    }
  }

  total(discount = 0): number {
    let sum = 0;
    for (const { price, qty } of this.items.values()) {
      sum += price * qty;
    }
    return Math.round(sum * (1 - discount) * 100) / 100;
  }
}
''',
         error=(21, "error TS2345: Argument of type 'string' is not assignable to parameter of type 'number'."),
         test=["FAIL  src/cart.test.ts > Cart > applies discount", "AssertionError: expected 17.99 to be 18", " Test Files  1 failed | 4 passed (5)"],
         test_cmd="npx testrunner run",
         build=["$ tsc -p tsconfig.json", "src/cart.ts: compiled", "src/checkout.ts: compiling..."],
         build_cmd="npm run build",
         help=["Version 5.x", "Syntax:   tsc [options] [file...]", "", "COMMON COMMANDS", "  tsc        Compiles the current project", "  tsc --init Creates a tsconfig.json"],
         help_cmd="tsc --help"),
    dict(id="rs_tally", lang="rust", ext="rs", file="main.rs", project="word-tally",
         code='''use std::collections::HashMap;
use std::io::{self, Read};

fn tally(text: &str) -> Vec<(String, usize)> {
    let mut counts: HashMap<String, usize> = HashMap::new();
    for word in text.split_whitespace() {
        let w = word.trim_matches(|c: char| !c.is_alphanumeric()).to_lowercase();
        if !w.is_empty() {
            *counts.entry(w).or_insert(0) += 1;
        }
    }
    let mut out: Vec<_> = counts.into_iter().collect();
    out.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    out
}

fn main() -> io::Result<()> {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input)?;
    for (word, n) in tally(&input).iter().take(10) {
        println!("{n:>6}  {word}");
    }
    Ok(())
}
''',
         error=(19, "error[E0502]: cannot borrow `input` as mutable because it is also borrowed as immutable"),
         test=["test tests::counts_mixed_case ... ok", "test tests::ignores_punctuation ... FAILED", "", "failures:", "---- tests::ignores_punctuation stdout ----",
               "assertion `left == right` failed", "  left: 3", " right: 2", "test result: FAILED. 5 passed; 1 failed; 0 ignored"],
         test_cmd="cargo test",
         build=["   Compiling libc v0.2.150", "   Compiling memchr v2.6.4", "   Compiling word-tally v0.1.0", "    Building [=======>          ] 41/97: regex-syntax"],
         build_cmd="cargo build --release",
         help=["Rust's package manager", "", "Usage: cargo [OPTIONS] [COMMAND]", "", "Commands:", "    build, b    Compile the current package", "    check, c    Analyze the current package and report errors",
               "    test, t     Run the tests", "    run, r      Run a binary or example of the local package"],
         help_cmd="cargo --help"),
    dict(id="go_health", lang="go", ext="go", file="health.go", project="tiny-status",
         code='''package main

import (
	"encoding/json"
	"net/http"
	"time"
)

type Status struct {
	Service string        `json:"service"`
	Up      bool          `json:"up"`
	Latency time.Duration `json:"latency_ms"`
}

func check(url string) Status {
	start := time.Now()
	resp, err := http.Get(url)
	if err != nil {
		return Status{Service: url, Up: false}
	}
	defer resp.Body.Close()
	return Status{Service: url, Up: resp.StatusCode < 500, Latency: time.Since(start)}
}

func handler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(check("http://localhost:8081/ping"))
}
''',
         error=(16, "./health.go:16:2: declared and not used: start"),
         test=["--- FAIL: TestCheckDown (0.00s)", "    health_test.go:21: expected Up=false, got true", "FAIL", "FAIL\ttiny-status\t0.014s"],
         test_cmd="go test ./...",
         build=["go: downloading module dependencies", "tiny-status", "# building for windows/amd64"],
         build_cmd="go build -v ./...",
         help=["Go is a tool for managing Go source code.", "", "Usage:", "", "\tgo <command> [arguments]", "", "The commands are:", "", "\tbuild       compile packages and dependencies",
               "\ttest        test packages", "\tvet         report likely mistakes in packages"],
         help_cmd="go help"),
    dict(id="java_queue", lang="java", ext="java", file="TaskQueue.java", project="chore-board",
         code='''package board;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Optional;

public class TaskQueue {
    private final Deque<String> tasks = new ArrayDeque<>();
    private final int capacity;

    public TaskQueue(int capacity) {
        this.capacity = capacity;
    }

    public boolean push(String task) {
        if (tasks.size() >= capacity) {
            return false;
        }
        tasks.addLast(task);
        return true;
    }

    public Optional<String> next() {
        return Optional.ofNullable(tasks.pollFirst());
    }

    public int size() {
        return tasks.size();
    }
}
''',
         error=(24, "error: incompatible types: Optional<String> cannot be converted to String"),
         test=["TaskQueueTest > pushRespectsCapacity() FAILED", "    org.opentest4j.AssertionFailedError: expected: <false> but was: <true>", "3 tests completed, 1 failed",
               "BUILD FAILED in 4s"],
         test_cmd="./gradlew test",
         build=["> Task :compileJava", "> Task :processResources NO-SOURCE", "> Task :classes", "<============-> 85% EXECUTING [6s]"],
         build_cmd="./gradlew build",
         help=["Usage: javac <options> <source files>", "where possible options include:", "  -d <directory>   Specify where to place generated class files",
               "  -g               Generate all debugging info", "  --release <release>  Compile for the specified Java SE release"],
         help_cmd="javac --help"),
    dict(id="cpp_grid", lang="cpp", ext="cpp", file="grid.cpp", project="life-sim",
         code='''#include <vector>
#include <cstdio>

struct Grid {
    int w, h;
    std::vector<char> cells;

    Grid(int w, int h) : w(w), h(h), cells(w * h, 0) {}

    char at(int x, int y) const {
        x = (x + w) % w;
        y = (y + h) % h;
        return cells[y * w + x];
    }

    int neighbours(int x, int y) const {
        int n = 0;
        for (int dy = -1; dy <= 1; ++dy)
            for (int dx = -1; dx <= 1; ++dx)
                if (dx || dy) n += at(x + dx, y + dy);
        return n;
    }

    Grid step() const {
        Grid next(w, h);
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x) {
                int n = neighbours(x, y);
                next.cells[y * w + x] = n == 3 || (n == 2 && at(x, y));
            }
        return next;
    }
};
''',
         error=(22, "grid.cpp:22:26: error: 'nieghbours' was not declared in this scope"),
         test=["[ RUN      ] GridTest.BlinkerOscillates", "grid_test.cpp:31: Failure", "Expected equality of these values:", "  g.at(1, 0)", "    Which is: 0", "  1",
               "[  FAILED  ] GridTest.BlinkerOscillates (0 ms)", "[  FAILED  ] 1 test, listed below:"],
         test_cmd="ctest --output-on-failure",
         build=["[ 12%] Building CXX object CMakeFiles/life.dir/grid.cpp.obj", "[ 25%] Building CXX object CMakeFiles/life.dir/main.cpp.obj", "[ 37%] Building CXX object CMakeFiles/life.dir/render.cpp.obj"],
         build_cmd="cmake --build build",
         help=["Usage", "  cmake --build <dir> [<options>] [-- <build-tool-options>]", "", "Options", "  <dir>          = Project binary directory to be built.",
               "  --parallel [<jobs>], -j [<jobs>]", "                 = Build in parallel using the given number of jobs."],
         help_cmd="cmake --build --help"),
]

KW = {
    "python": "def class return if else elif for in while import from as with raise try except finally not and or is None True False self lambda yield pass break continue",
    "javascript": "export function const let var return if else for of in while async await new class import from typeof null undefined true false this",
    "typescript": "export function const let var return if else for of in while async await new class import from interface type private public readonly number string boolean void null true false this",
    "rust": "use fn let mut pub struct impl for in if else match return Ok Err Some None self Self mod as move ref where",
    "go": "package import func type struct return if else for range var const defer go nil true false err",
    "java": "package import public private protected final class new return if else for while static void int boolean this null true false extends implements",
    "cpp": "include struct class int char bool const return if else for while auto void std this true false public private",
}
TOKEN = re.compile(r'(?P<com>#(?!include).*|//.*)|(?P<str>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`[^`]*`)|(?P<num>\b\d+(?:\.\d+)?\b)|(?P<id>[A-Za-z_]\w*)|(?P<other>.)')

PALETTES = {
    "dark": dict(bg="#1e1f22", fg="#d4d4d4", kw="#c586c0", str="#ce9178", com="#6a9955", num="#b5cea8", fn="#dcdcaa", type="#4ec9b0", ln="#6e7681"),
    "dark2": dict(bg="#282c34", fg="#abb2bf", kw="#c678dd", str="#98c379", com="#7f848e", num="#d19a66", fn="#61afef", type="#e5c07b", ln="#636d83"),
    "light": dict(bg="#ffffff", fg="#24292f", kw="#cf222e", str="#0a3069", com="#6e7781", num="#0550ae", fn="#8250df", type="#953800", ln="#8c959f"),
}


def highlight(line, lang, pal):
    kws = set(KW.get(lang, "").split())
    py_comment = lang == "python"
    outp = []
    for m in TOKEN.finditer(line):
        k, s = m.lastgroup, m.group()
        es = html.escape(s)
        if k == "com":
            if s.startswith("#") and not py_comment:
                outp.append(es)
                continue
            outp.append(f'<span style="color:{pal["com"]}">{es}</span>')
        elif k == "str":
            outp.append(f'<span style="color:{pal["str"]}">{es}</span>')
        elif k == "num":
            outp.append(f'<span style="color:{pal["num"]}">{es}</span>')
        elif k == "id":
            rest = line[m.end():m.end() + 1]
            if s in kws:
                outp.append(f'<span style="color:{pal["kw"]}">{es}</span>')
            elif rest == "(":
                outp.append(f'<span style="color:{pal["fn"]}">{es}</span>')
            elif s[:1].isupper():
                outp.append(f'<span style="color:{pal["type"]}">{es}</span>')
            else:
                outp.append(es)
        else:
            outp.append(es)
    return "".join(outp)
