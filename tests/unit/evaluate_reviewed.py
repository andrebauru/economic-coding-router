"""Run only after human review of every generated source file. Local development harness."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from benchmark import OUT
from quality_check import inspect

TOOLS = Path(".venv/quality").resolve()
PHP = """
import { PhpNode } from 'php-wasm/PhpNode';
import fs from 'node:fs';
const p=new PhpNode();
p.addEventListener('output',ev=>process.stdout.write(ev.detail.join('')));
await p.run(fs.readFileSync(0,'utf8'));
"""


def run(cmd, src, cwd):
    return subprocess.run(cmd, input=src, text=True, encoding="utf8", capture_output=True, cwd=cwd,
                          timeout=35, check=True).stdout


def check(task, src, folder, *, visual=False):
    if src.strip().startswith("```") and src.strip().endswith("```"):
        src = "\n".join(src.strip().splitlines()[1:-1])
    with tempfile.TemporaryDirectory() as tmp:
        if task == "python":
            run([sys.executable, "-I", "-S", "-"], src + r'''
for v,n in [('0',0),('-0.1',-10),('01.10',110),('0.29',29),('9'*40,int('9'*40)*100),('-1.05',-105)]:
    assert cents(v)==n
for s in (' 2','1.','+.5','2.003','١','2\n','','1e2'):
    try: cents(s)
    except ValueError: continue
    raise AssertionError()
''', tmp)
        elif task == "rust":
            import wasmtime
            target = Path(tmp)/"out.wasm"
            rustc = next((TOOLS/"rust/toolchains").glob("*/bin/rustc.exe"))
            run([rustc, "--target", "wasm32-wasip1", "-o", target, "-"], src + '''
fn main() {
    assert_eq!(head(""),"");
    assert_eq!(head("ab"),"ab");
    assert_eq!(head("é"),"é");
    assert_eq!(head("猫☀🐈"),"猫☀🐈");
    assert_eq!(head("café"),"caf");
    assert_eq!(head("猫☀🐈z"),"猫☀🐈");
}
''', tmp)
            engine = wasmtime.Engine()
            store = wasmtime.Store(engine)
            linker = wasmtime.Linker(engine)
            linker.define_wasi()
            store.set_wasi(wasmtime.WasiConfig())
            obj = linker.instantiate(store, wasmtime.Module.from_file(engine, str(target)))
            obj.exports(store)["_start"](store)
        elif task == "javascript":
            result = run(["node", "-e", """
const vm = require('node:vm');
const src = require('node:fs').readFileSync(0, 'utf8');
const ctx = vm.createContext({}, {codeGeneration:{strings:false, wasm:false}});
console.log(vm.runInContext(src + `
const data = Object.freeze([
  {id:'__proto__', time:3, value:'a'}, {id:'',time:0,value:'b'},
  {id:'1',time:7,value:'c'}, {id:'__proto__',time:3,value:'d'},
  {id:'1',time:2,value:'e'}, {id:'',time:4,value:'f'}
].map(Object.freeze));
JSON.stringify([compact([]), compact(data)])`,ctx,{timeout:1000}));
"""], src, tmp)
            assert json.loads(result) == [[], [
                dict(id="__proto__", time=3, value="d"), dict(id="", time=4, value="f"),
                dict(id="1", time=7, value="c")]]
        elif task == "ts":
            script = Path(tmp) / "answer.ts"
            script.write_text(src, "utf8")
            run(["node", TOOLS/"node_modules/typescript/bin/tsc", "--strict", "--noEmit",
                 "--skipLibCheck", "--target", "es2020", script], "", tmp)
            result = run(["node", "--input-type=module", "-e", """
import ts from 'typescript';import fs from 'node:fs';import vm from 'node:vm';
const src=ts.transpile(fs.readFileSync(0,'utf8'),{target:ts.ScriptTarget.ES2020});
const context=vm.createContext({}, {codeGeneration:{strings:false, wasm:false}});
console.log(vm.runInContext(src+`
const rows=Object.freeze([Object.freeze({id:'b',amount:3}),Object.freeze({id:'__proto__',amount:-2}),Object.freeze({id:'b',amount:-1})]);
JSON.stringify([[...totals(rows)], [...totals([])]])`,context,{timeout:1000}));
"""], src, TOOLS)
            assert json.loads(result) == [[["b", 2], ["__proto__", -2]], []]
        elif task == "php":
            src = src.rstrip().removesuffix("?>")
            result = run(["node", "--input-type=module", "-e", PHP], src + '''
echo json_encode(array_map('createTask', ['{"title":" X "}','','[]','{"title":1}','{"title":"  "}','{"title":"abcdefghijklm"}','{"title":"abcdefghijkl"}']));
''', TOOLS)
            assert json.loads(result) == [[201, {"title": "X"}]] + [[422, {"error": "invalid"}]] * 5 + [[201, {"title": "abcdefghijkl"}]]
        elif task in ("landing", "festival"):
            html = run(["node", "--input-type=module", "-e", PHP], src, TOOLS)
            names = ("Uji", "Nara", "Kobe") if task == "landing" else ("Sol", "Lua", "Mar")
            assert all(s in html for s in names)
            (folder/"rendered.html").write_text(html, "utf8")
            report = inspect(html, folder/"screens", visual=visual)
            return all(all(r["checks"].values()) and not r["js_errors"] for r in report)
        elif task == "security":
            d = json.loads(src)
            assert isinstance(d["risks"], list) and isinstance(d["checks"], list) and isinstance(d["fix"], str)
            return "manual review"
        else:
            raise ValueError(task)
        return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("alias")
    ap.add_argument("tasks", nargs="+")
    args = ap.parse_args()
    folder = OUT / args.alias
    for name in args.tasks:
        row = json.loads((folder / f"{name}.json").read_text("utf8"))
        try:
            result = check(row["task"], row["content"], folder) if row.get("content") and row.get("finish") == "stop" else False
        except Exception as exc:
            print(name, type(exc).__name__, getattr(exc, "stderr", "")[:180])
            result = False
        print(name, result)
