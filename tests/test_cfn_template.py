"""CloudFormation template checks for deploy/aws/template.yaml."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1] / "deploy" / "aws" / "template.yaml"
TEMPLATE_TEXT = TEMPLATE.read_text(encoding="utf-8")


def test_kms_parameter_and_condition() -> None:
    assert re.search(r"^\s+KmsKeyArn:\s*$", TEMPLATE_TEXT, re.MULTILINE)
    assert 'HasKmsKey: !Not [!Equals [!Ref KmsKeyArn, ""]]' in TEMPLATE_TEXT


def test_bucket_default_encryption_branch_uses_aes256() -> None:
    assert "BucketEncryption: !If" in TEMPLATE_TEXT
    bucket_section = TEMPLATE_TEXT.split("  Bucket:", 1)[1].split("\n  ApiRepository:", 1)[0]
    assert "SSEAlgorithm: AES256" in bucket_section
    assert "SSEAlgorithm: aws:kms" in bucket_section


@pytest.mark.skipif(shutil.which("cfn-lint") is None, reason="cfn-lint not installed")
def test_cfn_lint_clean() -> None:
    subprocess.run(["cfn-lint", str(TEMPLATE)], check=True)
