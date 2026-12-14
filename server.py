"""Loopback-only editor. Only an explicit publish sends changes to GitHub."""
import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from build import ROOT, REPO, digest, read_report, render, serialize, subscriptions, write_files
from profiles import make_profile

LOCAL = ROOT / ".local"
SESSION = LOCAL / "workspace.json"
GITHUB = f"https://github.com/{REPO}.git"
GH = str(LOCAL / "bin/gh") if (LOCAL / "bin/gh").exists() else shutil.which("gh")
LOCK = threading.RLock()
AUTH = None
MAX_BYTES = 2 * 1024 * 1024
WEB = {"/": "index.html", "/index.html": "index.html", "/style.css": "style.css", "/app.js": "app.js",
       "/profiles.js": "profiles.js", "/js-yaml.min.js": "js-yaml.min.js"}


class Conflict(ValueError):
    pass


def command(directory, *args, timeout=40):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GH_NO_UPDATE_NOTIFIER="1",
               GH_BROWSER="/usr/bin/true", GH_PROMPT_DISABLED="1")
    if GH:
        env["PATH"] = str(Path(GH).parent) + os.pathsep + env["PATH"]
    return subprocess.run(args, cwd=directory, env=env, capture_output=True,
                          text=True, check=True, timeout=timeout).stdout.strip()


def logged_in():
    if not GH:
        return False
    try:
        account = command(ROOT, GH, "auth", "status", "--active", "--hostname", "github.com",
                          "--json", "hosts", "--jq", '.hosts["github.com"][] | select(.active and .state=="success") | .login',
                          timeout=8)
        return account.casefold() == REPO.split("/")[0].casefold()
    except (subprocess.SubprocessError, OSError):
        return False


def start_login():
    global AUTH
    if not GH:
        raise ValueError("请先安装 GitHub CLI 并重启管理后台")
    if AUTH and AUTH.poll() is None:
        raise ValueError("已有 GitHub 登录请求，请先在浏览器完成授权")
    env = dict(os.environ, GH_BROWSER="/usr/bin/true", GH_NO_UPDATE_NOTIFIER="1",
               GH_PROMPT_DISABLED="1", NO_COLOR="1")
    AUTH = subprocess.Popen([GH, "auth", "login", "--web", "--hostname", "github.com",
                             "--git-protocol", "https", "--skip-ssh-key"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    for line in AUTH.stdout:
        code = re.search(r"\b[A-Z0-9]{4}-[A-Z0-9]{4}\b", line)
        if code:
            return {"code": code.group(), "url": "https://github.com/login/device"}
    raise ValueError("未能获取 GitHub 设备验证码，请检查网络")


def login_state():
    if AUTH and AUTH.poll() is None:
        return {"status": "pending"}
    if logged_in():
        return {"status": "ok"}
    return {"status": "error", "error": "授权未完成，请用仓库所属的 GitHub 账号登录"}


@contextlib.contextmanager
def remote_copy(timeout=40):
    # An isolated checkout protects both uncommitted edits and the live UI.
    with tempfile.TemporaryDirectory(prefix="rules-") as temp:
        command(temp, "git", "clone", "-q", "--depth", "1", "--single-branch",
                "-b", "main", GITHUB, "remote", timeout=timeout)
        yield Path(temp) / "remote"


def read_source(root):
    return json.loads((root / "rules.json").read_text(encoding="utf-8"))


def snapshot(root):
    config = read_source(root)
    report = read_report(root)
    if report.get("source") != digest(config):
        raise Conflict("GitHub 规则源与构建结果尚未同步，请等待自动构建完成并重新载入")
    return {"config": config, "report": report, "base": digest(config), "published": report,
            "workflow": (root / ".github/workflows/rules.yml").is_file()}


def persist(data):
    global workspace
    data = dict(data, revision=uuid.uuid4().hex)
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    path = SESSION.with_suffix(".tmp")
    path.write_text(serialize(data), encoding="utf-8")
    path.replace(SESSION)
    workspace = data


def response(data, notice=""):
    links, snippets = subscriptions(data["config"], report=data["report"])
    return {key: data[key] for key in ("config", "report", "workflow", "revision")} | {
        "links": links, "snippets": snippets, "repo": REPO, "notice": notice,
        "online": connected, "canPublish": authorized, "dirty": data["base"] != digest(data["config"])
    }


def publish(config):
    if not logged_in():
        raise ValueError("GitHub 登录已失效，请重新授权")
    with remote_copy() as checkout:
        current = snapshot(checkout)
        if current["base"] != workspace["base"] and config != current["config"]:
            raise Conflict("GitHub 规则已被修改，请先导出草稿，再同步最新版本")
        if not current["workflow"]:
            raise ValueError("远端缺少自动构建工作流，请先恢复工作流")
        # Compile locally. Never execute programs from a downloaded checkout.
        files, report = render(config, current["published"])
        if (digest(config), report["output"]) != preview_fingerprint:
            raise ValueError("预览内容已变化，请关闭窗口并重新预览再发布")
        (checkout / "rules.json").write_text(serialize(config), encoding="utf-8")
        write_files(checkout, files)
        command(checkout, "git", "add", "-A", "--", "rules.json", "dist", "ibkr-trading.list")
        changed = command(checkout, "git", "diff", "--cached", "--name-only")
        if changed:
            owner = REPO.split("/")[0]
            command(checkout, "git", "-c", f"user.name={owner}", "-c",
                    f"user.email={owner}@users.noreply.github.com", "commit", "-qm",
                    "Update routing groups and client subscriptions")
            try:
                command(checkout, "git", "-c", "credential.helper=", "-c",
                        "credential.helper=!gh auth git-credential", "push", "origin", "HEAD:main",
                        timeout=65)
            except subprocess.CalledProcessError as error:
                if "rejected" in error.stderr or "fetch first" in error.stderr:
                    raise Conflict("GitHub 刚有更新，请导出草稿并重新载入再发布") from None
                raise ValueError("GitHub 未确认发布，请检查仓库权限和网络，再同步核对") from None
        persist(snapshot(checkout))
        return changed


def update(action, body):
    global connected, authorized, preview_fingerprint
    if action == "login":
        return start_login()
    if body.get("revision") != workspace["revision"]:
        raise Conflict("另一个窗口更新了工作区，请导出当前草稿并刷新本页")
    if action == "profile":
        # Private inputs are kept out of config, drafts, build output and Git.
        try:
            return make_profile(workspace["config"], workspace["report"], body)
        except (AttributeError, TypeError, KeyError, IndexError, OverflowError, RecursionError):
            raise ValueError("节点数据格式错误，请检查对应客户端的原生节点。") from None
    if action == "sync":
        with remote_copy() as checkout:
            persist(snapshot(checkout))
        connected = True
        authorized = logged_in()
        return response(workspace)
    config = body.get("config")
    if action == "publish":
        changed = publish(config)
        connected = authorized = True
        return response(workspace, "已发布到 GitHub。订阅刷新后生效，V2Ray 请更新数据文件并重新加载内核。" if changed else "GitHub 已是当前版本")
    if action not in ("save", "preview"):
        raise ValueError("未知操作")
    # An identical rebuild keeps the last publication report on disk. A
    # preview always compares with the published inventory, even for a no-op.
    baseline = {"groups": workspace["published"]["groups"]}
    _, report = render(config, baseline)
    candidate = dict(workspace, config=config, report=report)
    preview_fingerprint = (digest(config), report["output"])
    if action == "save":
        if digest(config) == workspace["base"]:
            candidate["report"] = workspace["published"]
        persist(candidate)
        return response(workspace)
    return response(candidate)


class Handler(BaseHTTPRequestHandler):
    def allowed(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.command == "GET" and self.path == "/" and self.headers.get("Sec-Fetch-Mode") == "navigate":
            return self.headers.get("Host") == host
        return (self.headers.get("Host") == host and
                self.headers.get("Origin", "http://" + host) == "http://" + host and
                self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin"))

    def send(self, status, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                         "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global authorized
        if not self.allowed():
            return self.send(403, {"error": "仅允许本机管理页面访问"})
        path = urlsplit(self.path).path
        if path in WEB:
            resource = ROOT / "web" / WEB[path]
            mime = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}
            return self.send(200, resource.read_bytes(), mime[resource.suffix])
        if path == "/api/state":
            return self.send(200, response(workspace, startup_notice if not connected else ""))
        if path == "/api/auth":
            state = login_state()
            authorized = state["status"] == "ok"
            return self.send(200, state)
        if path == "/api/health":
            return self.send(200, {"service": "rule-console", "repo": REPO})
        self.send(404, {"error": "地址不存在"})

    def do_POST(self):
        if (not self.allowed() or self.headers.get("X-Rule-Console") != "1"
                or self.headers.get_content_type() != "application/json"):
            return self.send(403, {"error": "请求来源无效，请从管理页面操作"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BYTES:
                raise ValueError("请求大小须在 2 MiB 以内")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or not self.path.startswith("/api/"):
                raise ValueError("请求格式错误")
            if self.path != "/api/profile" and {"subscription", "nodes", "extra_subscriptions", "qx"}.intersection(body):
                raise ValueError("节点信息只允许在本机生成完整配置。")
            with LOCK:
                data = update(self.path[5:], body)
            self.send(200, data)
        except Conflict as exc:
            self.send(409, {"error": str(exc)})
        except (ValueError, RecursionError) as exc:
            self.send(400, {"error": str(exc)})
        except (OSError, subprocess.SubprocessError):
            self.send(502, {"error": "操作未确认完成，请检查网络、GitHub 登录和磁盘空间，随后重新载入核对"})

    def log_message(self, *args):
        pass


def initialize():
    global authorized, connected, workspace, startup_notice, preview_fingerprint
    preview_fingerprint = None
    authorized = logged_in()
    connected = False
    startup_notice = ""
    if SESSION.exists():
        workspace = json.loads(SESSION.read_text(encoding="utf-8"))
    else:
        persist(snapshot(ROOT))
    try:
        with remote_copy(timeout=10) as checkout:
            remote = snapshot(checkout)
        if digest(workspace["config"]) == workspace["base"]:
            persist(remote)
        elif remote["base"] != workspace["base"]:
            startup_notice = "远端已更新，本机保留了你的草稿。请先导出再同步。"
            return
        connected = True
    except (OSError, ValueError, subprocess.SubprocessError):
        startup_notice = "暂时无法同步 GitHub，已载入本地版本，可继续编辑草稿。"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=17863)
    parser.add_argument("--open", action="store_true")
    options = parser.parse_args()
    address = ("127.0.0.1", options.port)
    url = f"http://127.0.0.1:{options.port}/"
    try:
        server = ThreadingHTTPServer(address, Handler)
    except OSError:
        from urllib.request import urlopen
        with urlopen(url + "api/health", timeout=3) as reply:
            if json.load(reply) != {"service": "rule-console", "repo": REPO}:
                raise
        if options.open:
            webbrowser.open(url)
        return
    with server:
        initialize()
        print(f"分流管理  {url}", flush=True)
        if options.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
