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


def test_image_digest_parameters() -> None:
    assert re.search(r"^\s+ApiImageDigest:\s*$", TEMPLATE_TEXT, re.MULTILINE)
    assert re.search(r"^\s+WebImageDigest:\s*$", TEMPLATE_TEXT, re.MULTILINE)
    assert re.search(r"^\s+ImageTagMutability:\s*$", TEMPLATE_TEXT, re.MULTILINE)
    assert 'AllowedPattern: "^$|^sha256:[a-f0-9]{64}$"' in TEMPLATE_TEXT
    assert "HasApiImageDigest: !Not [!Equals [!Ref ApiImageDigest, \"\"]]" in TEMPLATE_TEXT
    assert "HasWebImageDigest: !Not [!Equals [!Ref WebImageDigest, \"\"]]" in TEMPLATE_TEXT


def test_image_tag_mutability_parameter_defaults_mutable() -> None:
    mutability_block = TEMPLATE_TEXT.split("  ImageTagMutability:", 1)[1].split(
        "  EnableJobService:", 1
    )[0]
    assert "Default: MUTABLE" in mutability_block
    assert "AllowedValues: [MUTABLE, IMMUTABLE]" in mutability_block
    assert "ImageTagMutability: !Ref ImageTagMutability" in TEMPLATE_TEXT
    assert TEMPLATE_TEXT.count("ImageTagMutability: !Ref ImageTagMutability") == 2


def test_default_image_references_use_tags() -> None:
    """With empty digests, task definitions must match the pre-change tag references."""
    api_tag_image = (
        "!Sub ${AWS::AccountId}.dkr.ecr.${AWS::Region}.amazonaws.com/"
        "${ApiRepository}:${ApiImageTag}"
    )
    web_tag_image = (
        "!Sub ${AWS::AccountId}.dkr.ecr.${AWS::Region}.amazonaws.com/"
        "${WebRepository}:${WebImageTag}"
    )
    assert TEMPLATE_TEXT.count(api_tag_image) == 2
    assert TEMPLATE_TEXT.count(web_tag_image) == 1
    api_digest_image = (
        "!Sub ${AWS::AccountId}.dkr.ecr.${AWS::Region}.amazonaws.com/"
        "${ApiRepository}@${ApiImageDigest}"
    )
    web_digest_image = (
        "!Sub ${AWS::AccountId}.dkr.ecr.${AWS::Region}.amazonaws.com/"
        "${WebRepository}@${WebImageDigest}"
    )
    assert TEMPLATE_TEXT.count(api_digest_image) == 2
    assert TEMPLATE_TEXT.count(web_digest_image) == 1
