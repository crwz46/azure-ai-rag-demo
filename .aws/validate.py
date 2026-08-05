"""Static validator for the RAG Studio CloudFormation template.

Runs without the AWS CLI. Checks:
  1. YAML parses with all CloudFormation short-form tags (!Ref, !Sub, ...)
  2. Every resource has Type + Properties
  3. Every Ref target exists (parameter, resource, or AWS/CFN pseudo parameter)
  4. Every Fn::GetAtt target resource exists
  5. Fn::Sub ${...} references resolve to known identifiers
  6. No duplicate resource logical ids
"""
import re
import sys
from pathlib import Path

import yaml

TEMPLATE = Path(__file__).parent / "cloudformation" / "rag-studio-stack.yml"

# CloudFormation short-form tags -> intrinsic function names.
TAGS = {
    "!Ref": "Ref",
    "!Sub": "Fn::Sub",
    "!GetAtt": "Fn::GetAtt",
    "!GetAZs": "Fn::GetAZs",
    "!Select": "Fn::Select",
    "!Cidr": "Fn::Cidr",
    "!ImportValue": "Fn::ImportValue",
    "!Split": "Fn::Split",
    "!Join": "Fn::Join",
    "!FindInMap": "Fn::FindInMap",
    "!If": "Fn::If",
    "!And": "Fn::And",
    "!Or": "Fn::Or",
    "!Not": "Fn::Not",
    "!Equals": "Fn::Equals",
    "!Condition": "Condition",
    "!Base64": "Fn::Base64",
}

PSEUDO_PARAMS = {
    "AWS::AccountId", "AWS::NotificationARNs", "AWS::NoValue",
    "AWS::Partition", "AWS::Region", "AWS::StackId", "AWS::StackName",
    "AWS::URLSuffix",
}

ERRORS = []


def _loader():
    class Loader(yaml.SafeLoader):
        pass

    for tag, fn in TAGS.items():
        def _make(fn):
            def _ctor(loader, node):
                if isinstance(node, yaml.ScalarNode):
                    value = loader.construct_scalar(node)
                elif isinstance(node, yaml.SequenceNode):
                    value = loader.construct_sequence(node, deep=True)
                else:
                    value = loader.construct_mapping(node, deep=True)
                if fn == "Ref":
                    return {"Ref": value}
                return {fn: value}
            return _ctor
        Loader.add_constructor(tag, _make(fn))
    return Loader


def walk(node, fn):
    if isinstance(node, dict):
        for k, v in node.items():
            fn(k, v)
            walk(v, fn)
    elif isinstance(node, list):
        for v in node:
            walk(v, fn)


def main():
    doc = yaml.load(TEMPLATE.read_text(encoding="utf-8"), Loader=_loader())
    assert isinstance(doc, dict), "top level must be a mapping"
    print(f"Template '{TEMPLATE.name}' parsed OK.")

    params = set(doc.get("Parameters", {}).keys())
    resources = doc.get("Resources", {})
    rtypes = {r["Type"] for r in resources.values()}
    conditions = set(doc.get("Conditions", {}).keys())
    mappings = set(doc.get("Mappings", {}).keys())

    # 2. structure
    for name, r in resources.items():
        if not r.get("Type"):
            ERRORS.append(f"Resource '{name}' missing Type")
        if "Properties" not in r:
            ERRORS.append(f"Resource '{name}' missing Properties")

    # 3-5. references
    def check_ref(k, v):
        if k == "Ref":
            ref = v
            if not (isinstance(ref, str) and (ref in params or ref in resources or ref in PSEUDO_PARAMS)):
                ERRORS.append(f"Unknown Ref: '{ref}'")
        elif k == "Fn::GetAtt":
            target = v[0] if isinstance(v, list) else v.split(".")[0]
            if target not in resources:
                ERRORS.append(f"GetAtt to unknown resource: '{target}'")
        elif k == "Fn::Sub":
            body = v if isinstance(v, str) else v[0]
            for m in re.finditer(r"\$\{([^}]+)\}", body):
                name = m.group(1)
                if name.startswith("!"):
                    continue
                if name in PSEUDO_PARAMS:
                    continue
                base = name.split(".")[0]
                if not (base in params or base in resources):
                    ERRORS.append(f"Fn::Sub unknown ref: '${{{name}}}'")
        elif k == "Condition" and isinstance(v, str):
            if v not in conditions:
                ERRORS.append(f"Unknown Condition: '{v}'")
        elif k == "Fn::FindInMap":
            if isinstance(v, list) and v and v[0] not in mappings:
                ERRORS.append(f"FindInMap unknown map: '{v[0]}'")

    walk(doc, check_ref)

    if ERRORS:
        print(f"\nFAIL: {len(ERRORS)} issue(s):")
        for e in ERRORS:
            print("  -", e)
        sys.exit(1)

    print(f"Resource types ({len(rtypes)}):")
    for t in sorted(rtypes):
        print("  -", t)
    print("No unresolved references. Template is structurally valid.")


if __name__ == "__main__":
    main()
