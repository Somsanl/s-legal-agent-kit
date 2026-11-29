#!/usr/bin/env python3
"""Automated unit & E2E smoke tests for S-Legal Agent Kit v1.2.0 (stdlib-only)."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT_ROOT = Path(__file__).resolve().parent.parent
MCP_DIR = KIT_ROOT / "mcp"
PLUGIN_DIR = KIT_ROOT / "plugins" / "slegal"

sys.path.insert(0, str(MCP_DIR))
import bridge  # noqa: E402


EXPECTED_14_SKILLS = [
    "slegal-case-intake",
    "slegal-work-tracker",
    "slegal-dbd-order",
    "thai-legal-drafting",
    "slegal-billing-ops",
    "slegal-accounting-ops",
    "thai-junior-lawyer-playbook",
    "thai-filing-cost-jurisdiction",
    "thai-first-filing-bundle",
    "thai-trial-prep-playbook",
    "thai-post-hearing-sync",
    "thai-proofreader",
    "thai-contract-review",
    "create-slegal-expense-claim",
]


def make_synthetic_key():
    # Construct synthetically at runtime so zero key-like literals appear in source
    return "slk_" + "00000000-0000-4000-8000-000000000001" + "_" + ("A" * 43)


TEST_ENDPOINT = "https://slegal.example.invalid/api/mcp"


class FakeResponse:
    def __init__(self, url, payload, status=200):
        self._url = url
        self._body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.status = status
        self.headers = {"Content-Type": "application/json"}

    def geturl(self):
        return self._url

    def read(self, limit=-1):
        return self._body if limit < 0 else self._body[:limit]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeOpener:
    def __init__(self, handler):
        self.handler = handler
        self.calls = 0

    def open(self, req, timeout=65):
        self.calls += 1
        return self.handler(req, timeout)


def _find_wsl_distro():
    if os.name != "nt" or not shutil.which("wsl.exe"):
        return None
    res = subprocess.run(["wsl.exe", "-l", "-q"], capture_output=True)
    if res.returncode != 0:
        return None
    raw = res.stdout.replace(b"\x00", b"").decode("utf-8", errors="ignore")
    for line in raw.splitlines():
        name = line.strip()
        if name and "docker-desktop" not in name.lower():
            return name
    return None


def _win_to_wsl_path(distro: str, win_path: Path) -> str:
    res = subprocess.run(
        ["wsl.exe", "-d", distro, "--", "wslpath", "-u", win_path.as_posix()],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if res.returncode != 0:
        raise RuntimeError(f"wslpath failed for {win_path}: {res.stderr}")
    return res.stdout.strip()


class BridgeAndKitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="slegal-kit-test-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def test_plugin_manifests_and_14_skills_valid(self):
        manifest = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "slegal")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
        version_tuple = tuple(int(part) for part in manifest["version"].split("."))
        self.assertGreaterEqual(version_tuple, (1, 2, 0))
        self.assertEqual(manifest["homepage"], "https://github.com/Somsanl/s-legal-agent-kit")
        self.assertEqual(manifest["repository"], "https://github.com/Somsanl/s-legal-agent-kit")
        self.assertLessEqual(len(manifest["suggestedPrompts"]), 3)
        mcp_cfg = json.loads((PLUGIN_DIR / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertIn("slegal", mcp_cfg["mcpServers"])

        skill_dirs = sorted(p.name for p in (PLUGIN_DIR / "skills").iterdir() if p.is_dir())
        self.assertEqual(len(skill_dirs), 14, f"Expected 14 skills, got {skill_dirs}")
        for skill in EXPECTED_14_SKILLS:
            skill_md = PLUGIN_DIR / "skills" / skill / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing {skill_md}")
            text = skill_md.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), f"Missing frontmatter in {skill}")
            fm_end = text.find("\n---\n", 4)
            self.assertGreater(fm_end, 4, f"Unclosed frontmatter in {skill}")
            fm = text[4:fm_end]
            self.assertRegex(fm, rf"(?m)^name:\s*{re.escape(skill)}\s*$")
            desc_match = re.search(r"(?m)^description:\s*(.+)$", fm)
            self.assertIsNotNone(desc_match, f"Missing description in {skill}")
            self.assertTrue(desc_match.group(1).strip(), f"Empty description in {skill}")

        agents_md = PLUGIN_DIR / "rules" / "AGENTS.md"
        self.assertTrue(agents_md.is_file())
        self.assertLess(agents_md.stat().st_size, 24000)
        agents_text = agents_md.read_text(encoding="utf-8")
        for skill in EXPECTED_14_SKILLS:
            self.assertIn(skill, agents_text, f"AGENTS.md missing routing for {skill}")
        for required_court_term in ("TH Sarabun New", "17 pt", "Exactly", "thaiDistribute", "จ.", "ล.", "หมาย จ.", "หมาย ล."):
            self.assertIn(required_court_term, agents_text)

    def test_endpoint_file_only_normalization_and_fail_closed_guards(self):
        self.assertFalse(hasattr(bridge, "ENDPOINT"), "bridge.py must not define a hardcoded default ENDPOINT")

        self.assertEqual(
            bridge.normalize_endpoint_url("https://firm.example.invalid"),
            "https://firm.example.invalid/api/mcp",
        )
        self.assertEqual(
            bridge.normalize_endpoint_url("https://firm.example.invalid/api/mcp/"),
            "https://firm.example.invalid/api/mcp",
        )
        with self.assertRaises(bridge.BridgeError):
            bridge.normalize_endpoint_url("https://firm.example.invalid/login")
        with self.assertRaises(bridge.BridgeError):
            bridge.normalize_endpoint_url("https://your-slegal-host.example.com", allow_placeholder=False)

        old_url_env = os.environ.get("SLEGAL_MCP_URL")
        old_url_file = os.environ.get("SLEGAL_MCP_URL_FILE")
        try:
            os.environ["SLEGAL_MCP_URL"] = TEST_ENDPOINT
            os.environ["SLEGAL_MCP_URL_FILE"] = str(self.tmp / "missing_endpoint")
            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                with self.assertRaises(bridge.BridgeError):
                    bridge.read_endpoint_from_file()
            self.assertIn("ignored", stderr_buf.getvalue().lower())

            ep_file = self.tmp / "endpoint"
            ep_file.write_text("https://your-slegal-host.example.com\n", encoding="utf-8")
            with self.assertRaises(bridge.BridgeError):
                bridge.read_endpoint_from_file(ep_file, allow_placeholder=False)

            ep_file.write_text("https://firm.example.invalid\n", encoding="utf-8")
            self.assertEqual(bridge.read_endpoint_from_file(ep_file), "https://firm.example.invalid/api/mcp")
        finally:
            if old_url_env is None:
                os.environ.pop("SLEGAL_MCP_URL", None)
            else:
                os.environ["SLEGAL_MCP_URL"] = old_url_env
            if old_url_file is None:
                os.environ.pop("SLEGAL_MCP_URL_FILE", None)
            else:
                os.environ["SLEGAL_MCP_URL_FILE"] = old_url_file

    def test_api_key_file_only_ignores_raw_env_var(self):
        old_env_key = os.environ.get("SLEGAL_API_KEY")
        old_env_file = os.environ.get("SLEGAL_API_KEY_FILE")
        try:
            os.environ["SLEGAL_API_KEY"] = make_synthetic_key()
            os.environ["SLEGAL_API_KEY_FILE"] = str(self.tmp / "nonexistent_api_key")
            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                with self.assertRaises(bridge.BridgeError) as ctx:
                    bridge.read_api_key_from_file()
            self.assertIn("not found", str(ctx.exception).lower())
            self.assertIn("ignored", stderr_buf.getvalue().lower())
        finally:
            if old_env_key is None:
                os.environ.pop("SLEGAL_API_KEY", None)
            else:
                os.environ["SLEGAL_API_KEY"] = old_env_key
            if old_env_file is None:
                os.environ.pop("SLEGAL_API_KEY_FILE", None)
            else:
                os.environ["SLEGAL_API_KEY_FILE"] = old_env_file

    def test_api_key_rejects_oversized_and_bad_format_without_echo(self):
        key_file = self.tmp / "api_key"
        secret_sample = make_synthetic_key()

        key_file.write_text("bad_key_content_secret_token", encoding="utf-8")
        with self.assertRaises(bridge.BridgeError) as ctx:
            bridge.read_api_key_from_file(key_file)
        self.assertNotIn("bad_key_content_secret_token", str(ctx.exception))

        key_file.write_text(secret_sample + ("x" * 520), encoding="utf-8")
        with self.assertRaises(bridge.BridgeError) as ctx:
            bridge.read_api_key_from_file(key_file)
        self.assertNotIn(secret_sample, str(ctx.exception))

        key_file.write_bytes(b"\xef\xbb\xbf" + (secret_sample + "\n").encode("utf-8"))
        self.assertEqual(bridge.read_api_key_from_file(key_file), secret_sample)

    def test_api_key_and_endpoint_reject_symlinks(self):
        target = self.tmp / "real_key"
        target.write_text(make_synthetic_key() + "\n", encoding="utf-8")
        link = self.tmp / "symlink_key"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlinks require elevated/developer privilege on this host: {exc}")
        with self.assertRaises(bridge.BridgeError) as ctx:
            bridge.read_api_key_from_file(link)
        self.assertIn("symlink", str(ctx.exception).lower())

        ep_target = self.tmp / "real_ep"
        ep_target.write_text(TEST_ENDPOINT + "\n", encoding="utf-8")
        ep_link = self.tmp / "symlink_ep"
        ep_link.symlink_to(ep_target)
        with self.assertRaises(bridge.BridgeError) as ctx2:
            bridge.read_endpoint_from_file(ep_link)
        self.assertIn("symlink", str(ctx2.exception).lower())

    def test_utf8_thai_roundtrip_and_no_retry_on_timeout(self):
        key_file = self.tmp / "api_key"
        key_file.write_text(make_synthetic_key() + "\n", encoding="utf-8")
        ep_file = self.tmp / "endpoint"
        ep_file.write_text("https://slegal.example.invalid\n", encoding="utf-8")
        cache_dir = self.tmp / "cache"

        def handler(req, timeout):
            body = json.loads(req.data.decode("utf-8"))
            if body["method"] == "tools/call":
                return FakeResponse(
                    TEST_ENDPOINT,
                    {
                        "jsonrpc": "2.0",
                        "id": body["id"],
                        "result": {"content": [{"type": "text", "text": "ทดสอบภาษาไทย คดีแพ่ง ๑๒๓๔/๒๕๖๙"}]},
                    },
                )
            raise AssertionError(f"Unexpected method {body['method']}")

        opener = FakeOpener(handler)
        b = bridge.Bridge(
            bridge.read_endpoint_from_file(ep_file),
            bridge.read_api_key_from_file(key_file),
            cache_dir,
            opener=opener,
        )
        req = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "slegal_whoami", "arguments": {}}}
        raw = json.dumps(req, ensure_ascii=False).encode("utf-8")
        res = b.handle(req, raw)
        self.assertEqual(res[0]["result"]["content"][0]["text"], "ทดสอบภาษาไทย คดีแพ่ง ๑๒๓๔/๒๕๖๙")

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["SLEGAL_API_KEY_FILE"] = str(key_file)
        env["SLEGAL_MCP_URL_FILE"] = str(ep_file)
        proc = subprocess.run(
            [sys.executable, "-B", str(MCP_DIR / "run-slegal-mcp.py"), "--check"],
            capture_output=True,
            env=env,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", errors="replace"))
        parsed = json.loads(proc.stdout.decode("utf-8"))
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["utf8Probe"], "ทดสอบภาษาไทย-S-Legal")
        self.assertEqual(parsed["endpoint"], TEST_ENDPOINT)
        self.assertNotIn(make_synthetic_key(), proc.stdout.decode("utf-8"))

        def timeout_handler(req, timeout):
            raise TimeoutError("simulated network timeout")

        timeout_opener = FakeOpener(timeout_handler)
        b2 = bridge.Bridge(TEST_ENDPOINT, make_synthetic_key(), cache_dir, opener=timeout_opener)
        res2 = b2.handle(req, raw)
        self.assertEqual(timeout_opener.calls, 1)
        self.assertIn("error", res2[0])
        self.assertIn("check command status", res2[0]["error"]["message"].lower())

    def test_thai_proofread_scan_script(self):
        scan_script = PLUGIN_DIR / "skills" / "thai-proofreader" / "scripts" / "thai_proofread_scan.py"
        self.assertTrue(scan_script.is_file())
        sample_file = self.tmp / "sample.md"
        sample_file.write_text("สถานะการณ์วันนี้ต้องคำนวนให้รอบคอบ\n", encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(scan_script), str(sample_file), "--format", "json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        issues = json.loads(proc.stdout)
        found_terms = {item["found"] for item in issues}
        self.assertIn("สถานะการณ์", found_terms)
        self.assertIn("คำนวน", found_terms)

    def test_audit_public_safety_denylist_file_outside_repo(self):
        audit_script = KIT_ROOT / "scripts" / "audit-public-safety.py"
        self.assertTrue(audit_script.is_file())

        clean_dir = self.tmp / "clean_repo"
        clean_dir.mkdir(parents=True, exist_ok=True)
        (clean_dir / "README.md").write_text("# Clean Repo\nNo leaks here.\n", encoding="utf-8")

        denylist = self.tmp / "external-denylist.txt"
        denylist.write_text("# Synthetic external denylist\nSYNTH_CONFIDENTIAL_TOKEN_99\nre:SYNTH_REGEX_[0-9]{4}\n", encoding="utf-8")

        res_clean = subprocess.run(
            [sys.executable, "-B", str(audit_script), str(clean_dir), "--denylist-file", str(denylist)],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(res_clean.returncode, 0, res_clean.stdout + res_clean.stderr)

        (clean_dir / "leak.md").write_text("Contains SYNTH_CONFIDENTIAL_TOKEN_99 here\n", encoding="utf-8")
        res_dirty = subprocess.run(
            [sys.executable, "-B", str(audit_script), str(clean_dir), "--denylist-file", str(denylist)],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(res_dirty.returncode, 1, res_dirty.stdout + res_dirty.stderr)
        self.assertIn("DENYLIST_LINE_", res_dirty.stdout)

    def test_install_scripts_syntax_and_security_contract(self):
        ps_script = KIT_ROOT / "install-windows.ps1"
        self.assertTrue(ps_script.is_file())
        ps_text = ps_script.read_text(encoding="utf-8-sig")
        self.assertNotRegex(ps_text, r"(?i)\$ApiKey\b")
        self.assertIn("$BaseUrl", ps_text)
        self.assertIn("$SkipAgentsSkills", ps_text)
        if os.name == "nt":
            ps_cmd = (
                "$errors = $null; $tokens = $null; "
                f"[void][System.Management.Automation.Language.Parser]::ParseFile('{ps_script}', [ref]$tokens, [ref]$errors); "
                "if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_.Message }; exit 1 }"
            )
            res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)

        mac_script = KIT_ROOT / "install-mac.sh"
        raw = mac_script.read_bytes()
        self.assertNotIn(b"\r\n", raw, "install-mac.sh must use LF line endings")
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "install-mac.sh must not have BOM")
        mac_text = raw.decode("utf-8")
        self.assertNotRegex(mac_text, r"(?i)--api-key\b")
        self.assertIn("/dev/tty", mac_text)
        self.assertIn("--skip-agents-skills", mac_text)

        git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
        bash_bin = str(git_bash) if git_bash.is_file() else shutil.which("bash")
        if bash_bin:
            res = subprocess.run([bash_bin, "-n", str(mac_script)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)

    def test_windows_installer_e2e_dual_target_and_idempotency(self):
        if os.name != "nt":
            self.skipTest("Windows-specific PowerShell installer test")
        ps_script = KIT_ROOT / "install-windows.ps1"

        # 1. Direct invocation with unrelated user skill preserved
        home1 = self.tmp / "win_home_1"
        custom_skill = home1 / ".agents" / "skills" / "custom-user-skill" / "SKILL.md"
        custom_skill.parent.mkdir(parents=True, exist_ok=True)
        custom_skill.write_text("# Custom User Skill\nKeep untouched.\n", encoding="utf-8")

        cmd1 = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(ps_script),
            "-SourceDir", str(KIT_ROOT),
            "-HomeDir", str(home1),
            "-BaseUrl", "https://test-office.example.com",
            "-SkipKey",
        ]
        res1 = subprocess.run(cmd1, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)

        for skill in EXPECTED_14_SKILLS:
            self.assertTrue((home1 / ".gemini" / "config" / "plugins" / "slegal" / "skills" / skill / "SKILL.md").is_file())
            self.assertTrue((home1 / ".agents" / "skills" / skill / "SKILL.md").is_file())
        self.assertEqual(custom_skill.read_text(encoding="utf-8"), "# Custom User Skill\nKeep untouched.\n")
        self.assertEqual(
            (home1 / ".slegal" / "mcp" / "endpoint").read_text(encoding="utf-8").strip(),
            "https://test-office.example.com/api/mcp",
        )

        # 2. Re-run with existing api_key + real BaseUrl -> preserves api_key, upgrades placeholder endpoint
        synth_key = make_synthetic_key()
        key_path = home1 / ".slegal" / "mcp" / "api_key"
        key_path.write_text(synth_key + "\n", encoding="utf-8")

        cmd_upgrade = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(ps_script),
            "-SourceDir", str(KIT_ROOT),
            "-HomeDir", str(home1),
            "-BaseUrl", "https://firm.example.invalid",
        ]
        res_up = subprocess.run(cmd_upgrade, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(res_up.returncode, 0, res_up.stdout + res_up.stderr)
        self.assertEqual(key_path.read_text(encoding="utf-8").strip(), synth_key)
        self.assertEqual(
            (home1 / ".slegal" / "mcp" / "endpoint").read_text(encoding="utf-8").strip(),
            "https://firm.example.invalid/api/mcp",
        )

        # 3. Re-run again with another real URL -> preserves existing real endpoint untouched
        cmd_keep = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(ps_script),
            "-SourceDir", str(KIT_ROOT),
            "-HomeDir", str(home1),
            "-BaseUrl", "https://other.example.invalid",
        ]
        res_keep = subprocess.run(cmd_keep, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(res_keep.returncode, 0, res_keep.stdout + res_keep.stderr)
        self.assertEqual(
            (home1 / ".slegal" / "mcp" / "endpoint").read_text(encoding="utf-8").strip(),
            "https://firm.example.invalid/api/mcp",
        )

        # 4. [scriptblock]::Create(...) one-liner execution compatibility
        home2 = self.tmp / "win_home_2"
        one_liner = (
            "& ([scriptblock]::Create(([System.IO.File]::ReadAllText("
            f"'{ps_script}', [System.Text.Encoding]::UTF8)))) "
            f"-SourceDir '{KIT_ROOT}' -HomeDir '{home2}' "
            "-BaseUrl 'https://test-office.example.com' -SkipKey"
        )
        res2 = subprocess.run(
            ["powershell", "-NoProfile", "-Command", one_liner],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
        for skill in EXPECTED_14_SKILLS:
            self.assertTrue((home2 / ".gemini" / "config" / "plugins" / "slegal" / "skills" / skill / "SKILL.md").is_file())
            self.assertTrue((home2 / ".agents" / "skills" / skill / "SKILL.md").is_file())

        # 5. iex "& { ... }" one-liner execution compatibility
        home3 = self.tmp / "win_home_3"
        iex_one_liner = (
            "$code = [System.IO.File]::ReadAllText("
            f"'{ps_script}', [System.Text.Encoding]::UTF8); "
            f"iex \"& {{ $code }} -SourceDir '{KIT_ROOT}' -HomeDir '{home3}' "
            "-BaseUrl 'https://test-office.example.com' -SkipKey\""
        )
        res3 = subprocess.run(
            ["powershell", "-NoProfile", "-Command", iex_one_liner],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(res3.returncode, 0, res3.stdout + res3.stderr)
        for skill in EXPECTED_14_SKILLS:
            self.assertTrue((home3 / ".gemini" / "config" / "plugins" / "slegal" / "skills" / skill / "SKILL.md").is_file())
            self.assertTrue((home3 / ".agents" / "skills" / skill / "SKILL.md").is_file())

    def test_mac_installer_e2e_dual_target_and_idempotency(self):
        mac_script = KIT_ROOT / "install-mac.sh"
        if os.name == "nt":
            distro = _find_wsl_distro()
            if not distro:
                self.skipTest("No WSL distro available for install-mac.sh bash E2E")
            kit_posix = _win_to_wsl_path(distro, KIT_ROOT)
            mac_posix = f"{kit_posix}/install-mac.sh"
            bash_test = f"""set -euo pipefail
TMP_HOME=$(mktemp -d /tmp/slegal-mac-test-XXXXXX)
trap 'rm -rf "$TMP_HOME"' EXIT
bash -n '{mac_posix}'
mkdir -p "$TMP_HOME/.agents/skills/custom-user-skill"
printf '# Custom\\nKeep\\n' > "$TMP_HOME/.agents/skills/custom-user-skill/SKILL.md"
bash '{mac_posix}' --source-dir '{kit_posix}' --home-dir "$TMP_HOME" --base-url 'https://test-office.example.com' --skip-key
test -f "$TMP_HOME/.agents/skills/custom-user-skill/SKILL.md"
grep -q 'Keep' "$TMP_HOME/.agents/skills/custom-user-skill/SKILL.md"
for s in {' '.join(EXPECTED_14_SKILLS)}; do
  test -f "$TMP_HOME/.gemini/config/plugins/slegal/skills/$s/SKILL.md"
  test -f "$TMP_HOME/.agents/skills/$s/SKILL.md"
done
SYNTH_KEY='{make_synthetic_key()}'
(umask 077; printf '%s\\n' "$SYNTH_KEY" > "$TMP_HOME/.slegal/mcp/api_key")
bash '{mac_posix}' --source-dir '{kit_posix}' --home-dir "$TMP_HOME" --base-url 'https://firm.example.invalid'
test "$(cat "$TMP_HOME/.slegal/mcp/api_key")" = "$SYNTH_KEY"
test "$(cat "$TMP_HOME/.slegal/mcp/endpoint")" = 'https://firm.example.invalid/api/mcp'
bash '{mac_posix}' --source-dir '{kit_posix}' --home-dir "$TMP_HOME" --base-url 'https://other.example.invalid'
test "$(cat "$TMP_HOME/.slegal/mcp/endpoint")" = 'https://firm.example.invalid/api/mcp'
MODE_KEY=$(stat -c '%a' "$TMP_HOME/.slegal/mcp/api_key")
test "$MODE_KEY" = '600'
MODE_EP=$(stat -c '%a' "$TMP_HOME/.slegal/mcp/endpoint")
test "$MODE_EP" = '600'
echo MAC_WSL_E2E_PASS
"""
            res = subprocess.run(
                ["wsl.exe", "-d", distro, "--", "bash", "-s"],
                input=bash_test.replace("\r\n", "\n").encode("utf-8"),
                capture_output=True,
            )
            stdout_txt = res.stdout.decode("utf-8", errors="replace")
            stderr_txt = res.stderr.decode("utf-8", errors="replace")
            self.assertEqual(res.returncode, 0, stdout_txt + stderr_txt)
            self.assertIn("MAC_WSL_E2E_PASS", stdout_txt)
        else:
            home_mac = self.tmp / "posix_home"
            custom = home_mac / ".agents" / "skills" / "custom-user-skill" / "SKILL.md"
            custom.parent.mkdir(parents=True, exist_ok=True)
            custom.write_text("# Custom\nKeep\n", encoding="utf-8")
            res1 = subprocess.run(
                ["bash", str(mac_script), "--source-dir", str(KIT_ROOT), "--home-dir", str(home_mac), "--base-url", "https://test-office.example.com", "--skip-key"],
                capture_output=True, text=True,
            )
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)
            for skill in EXPECTED_14_SKILLS:
                self.assertTrue((home_mac / ".gemini" / "config" / "plugins" / "slegal" / "skills" / skill / "SKILL.md").is_file())
                self.assertTrue((home_mac / ".agents" / "skills" / skill / "SKILL.md").is_file())
            self.assertEqual(custom.read_text(encoding="utf-8"), "# Custom\nKeep\n")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(BridgeAndKitTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
