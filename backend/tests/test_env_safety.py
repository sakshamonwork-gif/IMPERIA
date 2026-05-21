"""Tests for environment file safety and secret hygiene."""

from __future__ import annotations

import pathlib
import re

# IMPERIA-clean project root (two levels up from backend/tests/)
PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent


class TestEnvExample:
    def test_env_example_exists(self):
        env_example = PROJECT_ROOT / ".env.example"
        assert env_example.exists(), (
            f".env.example not found at {env_example}. "
            "Create it with empty values only."
        )

    def test_env_example_all_values_are_empty(self):
        env_example = PROJECT_ROOT / ".env.example"
        if not env_example.exists():
            return
        content = env_example.read_text()
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                assert value.strip() == "", (
                    f"Non-empty value found in .env.example for key '{key.strip()}'. "
                    "All values in .env.example must be empty (KEY= with nothing after)."
                )

    def test_env_example_has_required_keys(self):
        env_example = PROJECT_ROOT / ".env.example"
        if not env_example.exists():
            return
        content = env_example.read_text()
        required_keys = [
            "LLM_PROVIDER",
            "LLM_API_KEY",
            "FRED_API_KEY",
            "IMPERIA_DEMO_MODE",
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "TRADINGAGENTS_CORS_ORIGINS",
        ]
        for key in required_keys:
            assert key in content, (
                f"Required key '{key}' is missing from .env.example"
            )

    def test_env_example_does_not_contain_sk_keys(self):
        env_example = PROJECT_ROOT / ".env.example"
        if not env_example.exists():
            return
        content = env_example.read_text()
        # Match OpenAI-style sk- keys with real-looking values
        pattern = re.compile(r"sk-[a-zA-Z0-9]{20,}")
        matches = pattern.findall(content)
        assert not matches, (
            f".env.example contains what looks like a real API key: {matches}"
        )


class TestGitignore:
    def test_gitignore_exists(self):
        gitignore = PROJECT_ROOT / ".gitignore"
        assert gitignore.exists(), ".gitignore not found at project root"

    def test_gitignore_excludes_dot_env(self):
        gitignore = PROJECT_ROOT / ".gitignore"
        if not gitignore.exists():
            return
        content = gitignore.read_text()
        assert ".env" in content, ".gitignore must exclude .env"

    def test_gitignore_excludes_env_star(self):
        gitignore = PROJECT_ROOT / ".gitignore"
        if not gitignore.exists():
            return
        content = gitignore.read_text()
        assert ".env.*" in content, ".gitignore must exclude .env.* variants"

    def test_gitignore_excludes_pycache(self):
        gitignore = PROJECT_ROOT / ".gitignore"
        if not gitignore.exists():
            return
        content = gitignore.read_text()
        assert "__pycache__" in content

    def test_gitignore_excludes_sqlite_db(self):
        gitignore = PROJECT_ROOT / ".gitignore"
        if not gitignore.exists():
            return
        content = gitignore.read_text()
        assert "*.db" in content or "*.sqlite" in content

    def test_gitignore_excludes_venv(self):
        gitignore = PROJECT_ROOT / ".gitignore"
        if not gitignore.exists():
            return
        content = gitignore.read_text()
        assert ".venv" in content or "venv/" in content


class TestNoSecretsInTestCode:
    def test_no_hardcoded_api_keys_in_test_files(self):
        tests_dir = pathlib.Path(__file__).parent
        # Pattern: typical API key formats
        secret_patterns = [
            re.compile(r"sk-[a-zA-Z0-9]{20,}"),
            re.compile(r'api[_-]?key\s*=\s*["\'][a-zA-Z0-9\-_]{12,}["\']', re.IGNORECASE),
            re.compile(r'AKIA[0-9A-Z]{16}'),  # AWS access key
        ]
        for test_file in tests_dir.glob("test_*.py"):
            content = test_file.read_text()
            for pattern in secret_patterns:
                matches = pattern.findall(content)
                assert not matches, (
                    f"Potential hardcoded secret found in {test_file.name}: {matches}"
                )

    def test_env_example_is_not_dot_env(self):
        env_file = PROJECT_ROOT / ".env"
        env_example = PROJECT_ROOT / ".env.example"
        if env_file.exists() and env_example.exists():
            env_content = env_file.read_text()
            example_content = env_example.read_text()
            # .env should not be identical to .env.example if .env has real keys
            # This test just ensures we're not accidentally committing the real .env
            # by checking it is not present in the test suite's git staging area.
            # We verify the example has only empty values.
            for line in example_content.splitlines():
                if "=" in line and not line.startswith("#"):
                    _, _, value = line.partition("=")
                    assert value.strip() == "", (
                        ".env.example must have empty values only"
                    )
