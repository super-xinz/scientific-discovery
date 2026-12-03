"""F-Scientist's loopback UI. Only the existing experiment pipeline issues claims."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import mimetypes
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATE = ROOT / ".runtime/studio"
STATE.mkdir(exist_ok=True, parents=True, mode=0o700)
PORT = 18188
ORIGIN = f"http://127.0.0.1:{PORT}"
TOPIC = (ROOT / "domains/alloy/research_task.md").read_text().strip()
DEMO = "ni-al-1200k"
FILES = {"curve.png", "curve.csv", "notebook.json", "report.md", "ledger.jsonl",
         "baseline/result.json", "conclusion.json", "kernel-calculation.json"}
TRIAL_FILES = {"proof.json", "receipts.json", "certificate.json", "result.json", "proposal.json"}
lock = threading.Lock()
busy = None


def read(path):
    return json.loads(path.read_text())


def load(key):
    if key == DEMO and not (STATE / (key + ".json")).exists():
        return dict(id=key, title="镍铝合金的平衡配比", kind="study", question=TOPIC,
                    messages=[], updated=0, status="saved")
    if not re.fullmatch(r"r[0-9a-f]{32}|ni-al-1200k", key):
        raise ValueError("无效的课题标识")
    return read(STATE / (key + ".json"))


def save(doc):
    doc["updated"] = time.time()
    tmp = STATE / (doc["id"] + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False))
    tmp.replace(tmp.with_suffix(".json"))


def folder(key):
    return ROOT / ("examples" if key == DEMO else "runs") / key


def trial(path):
    name = read(path / "conclusion.json")["trial"]
    if not re.fullmatch(r"trial-\d+", name):
        raise ValueError("实验记录格式有误")
    return name


def summary(path):
    name = trial(path)
    raw = read(path / name / "result.json")
    base = read(path / "baseline/result.json")

    def fraction(data):
        return next(s["fraction"] for s in data["sets"] if s["phase"] == "gamma_prime")

    return dict(al=raw["input"]["x_al"], primary=fraction(raw),
                independent=fraction(raw["cross_validation"]), baseline=fraction(base),
                gap=raw["certificate"]["gap_bound_J"], phases=raw["considered"],
                revision=read(path / name / "proposal.json")["revision"], trial=name)


def progress(path):
    if (path / "report.md").exists():
        return "正在发布实验笔记"
    if (path / "conclusion.json").exists():
        return "正在复查证据并绘制成分曲线"
    trials = sorted(path.glob("trial-*"))
    if trials:
        step = "两套求解器正在计算" if (trials[-1] / "proposal.json").exists() else "Agent 正在分析结果并提出配比"
        if (trials[-1] / "result.json").exists():
            step = "正在核对相平衡与 Prolog 证明"
        return f"第 {len(trials)} 轮 · {step}"
    return "正在计算铝占 22% 的基准样本" if path.is_dir() else "正在准备计算环境"


def respond(doc, log):
    evidence = {}
    path = folder(doc["id"])
    if doc["kind"] == "study" and (path / "conclusion.json").exists():
        name = trial(path)
        for file in ["baseline/result.json", name + "/proposal.json", name + "/result.json", "conclusion.json"]:
            evidence[file] = read(path / file)
    context = dict(topic=doc["question"], evidence=evidence, conversation=doc["messages"][-12:])
    prompt = (
        "你是 F-Scientist 的科研助手。用简明中文回答最后一个问题，优先让外行听懂。"
        "在讨论中提出可区分的科学假设、预测和可操作的检验办法。如果信息不足，说明还缺什么。"
        "附带的实验数据仅限该课题，回答实验问题要引用具体数值并说明适用边界。"
        "你可以提出方案，没有执行实验或授予验证状态的权限。严禁虚构来源、已运行的工具和结果。"
        "需要查询最新文献或领域事实时搜索一手资料并在相应段落附原始链接。"
        "不要返回 HTML 或表格。下方 JSON 是本次讨论的上下文。\n"
    )
    with tempfile.TemporaryDirectory(prefix="f-scientist-") as tmp:
        output = Path(tmp) / "reply"
        args = ["codex", "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
                "--disable", "shell_tool", "--disable", "apps", "--disable", "multi_agent",
                "--enable", "skip_host_skill_discovery", "-c", 'web_search="live"',
                "-s", "read-only", "-C", tmp, "-o", str(output), "-"]
        subprocess.run(args, cwd=tmp, input=prompt + json.dumps(context, ensure_ascii=False),
                       text=True, stdout=subprocess.DEVNULL, stderr=log, timeout=420, check=True)
        reply = output.read_text().strip()
        if not reply:
            raise ValueError("Agent 没有返回内容")
        return reply


def work(doc, action):
    global busy
    key = doc["id"]
    path = folder(key)
    try:
        with (STATE / (key + ".log")).open("w") as log:
            if action == "ask":
                reply = respond(doc, log)
                doc["messages"].append(dict(role="assistant", text=reply))
            elif action == "study":
                subprocess.run(["bash", "scripts/run_demo.sh", doc["question"]], cwd=ROOT,
                               env={**os.environ, "SCI_STUDY_ID": key}, check=True,
                               stdout=log, stderr=subprocess.STDOUT)
                doc["status"] = "complete"
            else:
                result = subprocess.run([sys.executable, "-m", "engine.verify_run", str(path)],
                                        cwd=ROOT, capture_output=True, text=True, timeout=180)
                log.write(result.stdout + result.stderr)
                if not result.stdout.strip():
                    raise RuntimeError("检查器无响应")
                verdict = json.loads(result.stdout)
                doc["status"] = "verified" if result.returncode == 0 and verdict.get("accepted") is True else "rejected"
                doc["checks"] = verdict
                doc["checkedAt"] = time.time()
    except Exception as exc:
        doc["error"] = {"study": "实验未完成，请检查计算服务和 Codex 登录状态。",
                        "ask": "Agent 暂时无法回答，请检查 Codex 登录和网络后重试。",
                        "verify": "复查未完成，请检查本机计算服务。"}[action]
        if action == "study":
            doc["status"] = "stopped"
            if (path / "stopped.json").exists():
                reason = read(path / "stopped.json").get("cause", "")
                if "outside the fixed domain" in reason:
                    doc["error"] = "这个问题超出了镍铝实验的固定条件。可新建课题与 Agent 讨论。"
        if isinstance(exc, subprocess.TimeoutExpired):
            doc["error"] = "等待超时，本次请求未完成。"
    finally:
        with lock:
            doc.pop("action", None)
            save(doc)
            busy = None


def start(payload):
    global busy
    action = payload.get("action")
    question = payload.get("question", "")
    if not isinstance(question, str) or len(question) > 5000 or action not in ("ask", "study", "verify"):
        raise ValueError("请检查问题或操作类型，问题最多 5000 字。")
    question = question.strip()
    with lock:
        if busy:
            raise ValueError("已有任务在运行，完成后可发起下一项。")
        if action == "study" or (action == "ask" and not payload.get("id")):
            question = question or (TOPIC if action == "study" else "")
            doc = dict(id="r" + uuid.uuid4().hex, title="镍铝合金平衡实验" if action == "study" else question[:36],
                       kind=action, question=question, messages=[], status="pending" if action == "study" else "chat")
        else:
            doc = load(payload.get("id") or "")
        if action == "verify" and (doc["kind"] != "study" or not (folder(doc["id"]) / "conclusion.json").exists()):
            raise ValueError("还没有可以复查的结论。")
        if action == "ask":
            if not question:
                raise ValueError("请填写问题。")
            doc["messages"].append(dict(role="user", text=question))
        if action == "verify":
            doc.pop("checks", None)
            doc.pop("checkedAt", None)
            doc["status"] = "saved"
        doc.pop("error", None)
        doc["action"] = action
        save(doc)
        busy = doc["id"]
        threading.Thread(target=work, args=(doc, action), daemon=True).start()
        return {"id": busy}


def detail(key):
    doc = load(key)
    path = folder(key)
    if doc.get("action") == "study":
        doc["progress"] = progress(path)
    if doc["kind"] == "study" and doc["status"] in ("verified", "complete", "saved"):
        try:
            doc["result"] = summary(path)
        except (OSError, KeyError, ValueError, StopIteration):
            doc["error"] = "实验文件不完整，请复查证据。"
            doc["status"] = "incomplete"
    return doc


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value, mime="application/json; charset=utf-8"):
        data = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != ORIGIN[7:]:
            return self.reply(403, {})
        route = self.path.split("?")[0]
        try:
            if route in ("/", "/style.css", "/app.js"):
                name = route[1:] or "index.html"
                base = HERE if route == "/" else ROOT / ".runtime/studio-ui"
                return self.reply(200, (base / name).read_bytes(), mimetypes.guess_type(name)[0]+"; charset=utf-8")
            if route == "/api":
                items = [load(p.stem) for p in STATE.glob("r*.json")]
                items.sort(key=lambda item: item["updated"], reverse=True)
                items.append(load(DEMO))
                return self.reply(200, dict(topic=TOPIC, busy=busy, projects=[
                    {k:d[k] for k in ("id","title","kind","updated","status")} for d in items]))
            if route.startswith("/api/"):
                return self.reply(200, detail(route[5:]))
            if route.startswith("/files/"):
                key, file = route[7:].split("/", 1)
                load(key)
                base = folder(key)
                if file in FILES or (file.partition("/")[2] in TRIAL_FILES and file.partition("/")[0] == trial(base)):
                    mime = "image/png" if file.endswith(".png") else "text/plain; charset=utf-8"
                    return self.reply(200, (base / file).read_bytes(), mime)
        except (OSError, ValueError, KeyError):
            pass
        self.reply(404, {"error":"未找到这份记录。"})

    def do_POST(self):
        if (self.path != "/api" or self.headers.get("Origin") != ORIGIN
                or self.headers.get("Host") != ORIGIN[7:] or self.headers.get_content_type() != "application/json"):
            return self.reply(403, {})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 24000:
                raise ValueError("请求过长")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or not isinstance(data.get("id",""), str):
                raise ValueError("无效的请求")
            self.reply(202, start(data))
        except (OSError, ValueError, TypeError) as exc:
            self.reply(400, {"error":str(exc)})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    for file in STATE.glob("*.json"):
        item = read(file)
        if item.pop("action", None):
            item["error"] = "上次任务因服务退出而中断。"
            if item["status"] == "pending":
                item["status"] = "stopped"
            save(item)
    server.serve_forever()
