#!/usr/bin/env python3
"""
Self-contained demo: creates a temporary multi-language Git repository
(Java, Python, JavaScript), commits an initial version, applies a bug fix
that alters error-handling contracts, and runs impact_agent.py.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent


def run(cmd, cwd):
    subprocess.run(cmd, cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def main():
    with tempfile.TemporaryDirectory(prefix="impact_demo_") as tmp:
        repo = Path(tmp)
        run(["git", "init"], repo)
        run(["git", "config", "user.email", "dev@example.com"], repo)
        run(["git", "config", "user.name", "Eclipse Dev"], repo)

        (repo / "src/auth").mkdir(parents=True)
        (repo / "src/payments").mkdir(parents=True)
        (repo / "src/web").mkdir(parents=True)
        (repo / "src/jobs").mkdir(parents=True)

        (repo / "src/auth/TokenValidator.java").write_text(
            "package auth;\n\n"
            "public class TokenValidator {\n"
            "    public String validateSession(String token) {\n"
            "        if (token == null || token.isEmpty()) {\n"
            "            return null;\n"
            "        }\n"
            "        return \"user-123\";\n"
            "    }\n"
            "}\n",
            encoding="utf-8",
        )

        (repo / "src/payments/PaymentGatewayService.java").write_text(
            "package payments;\n"
            "import auth.TokenValidator;\n\n"
            "public class PaymentGatewayService {\n"
            "    public boolean capture(TokenValidator tv, String token) {\n"
            "        String user = tv.validateSession(token);\n"
            "        return user != null;\n"
            "    }\n"
            "}\n",
            encoding="utf-8",
        )

        (repo / "src/web/UserProfileController.java").write_text(
            "package web;\n"
            "import auth.TokenValidator;\n\n"
            "public class UserProfileController {\n"
            "    public String getProfile(TokenValidator tv, String token) {\n"
            "        String user = tv.validateSession(token);\n"
            "        if (user == null) return \"guest\";\n"
            "        return user;\n"
            "    }\n"
            "}\n",
            encoding="utf-8",
        )

        (repo / "src/jobs/billing_sync.py").write_text(
            "def sync_invoices(client, token):\n"
            "    user = client.validateSession(token)\n"
            "    return bool(user)\n",
            encoding="utf-8",
        )

        (repo / "src/web/checkout.js").write_text(
            "export function runCheckout(authClient, token) {\n"
            "    const session = authClient.validateSession(token);\n"
            "    return Boolean(session);\n"
            "}\n",
            encoding="utf-8",
        )

        run(["git", "add", "."], repo)
        run(["git", "commit", "-m", "Initial multi-language application"], repo)

        # Simulate developer fixing a bug in Eclipse (changing validateSession contract)
        (repo / "src/auth/TokenValidator.java").write_text(
            "package auth;\n\n"
            "public class TokenValidator {\n"
            "    public String validateSession(String token) throws TokenExpiredException {\n"
            "        if (token == null || token.isEmpty()) {\n"
            "            throw new TokenExpiredException(\"Session expired\");\n"
            "        }\n"
            "        return \"user-123\";\n"
            "    }\n"
            "}\n",
            encoding="utf-8",
        )

        print("Running Code Change Impact Agent against Eclipse working-tree fix...\n")
        proc = subprocess.run(
            [sys.executable, str(AGENT_DIR / "impact_agent.py"), "--repo", str(repo), "--base", "HEAD", "--head", "WORKTREE"],
            text=True,
        )
        print(f"\nExit code: {proc.returncode}")
        return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
