# -*- coding: utf-8 -*-
"""Shared executable core: canonical serialization, identity rules, schema evaluator.

Scope: Q12-SPEC-TOOLING-ROUND1 structural toolchain only. No production semantics are
implemented here; unresolved decision/verification/trust semantics are enforced as BLOCKED
by validator/rules.py using schemas/unresolved-spec-rules.json.
"""
import hashlib
import json
import os
import re

ROOT = os.path.abspath(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.normcase(ROOT) != os.path.normcase("D:\\q12\\round1-evidence-correction"):
    raise SystemExit("BLOCKED: unauthorized root %s" % ROOT)
SCHEMAS = os.path.join(ROOT, "schemas")

MAIN_OBJECTS = ("SnapshotManifest", "FileArtifact", "OwnerDecision")
SUPPORT_OBJECTS = ("OwnerIdentity", "TrustAnchorRecord", "PendingFileRecord",
                   "FileVerificationRecord", "FileReference")
APPROVED_OBJECTS = MAIN_OBJECTS + SUPPORT_OBJECTS

APPROVED_RULE_IDS = ("P2-1", "TV-NEAR-01", "D-01", "D-02a", "D-02b", "D-02c", "D-02", "D-03")
PROVENANCE = ("RAW_FACT", "DERIVED", "ADJUDICATION")
STATE_DIMENSIONS = ("execution", "self_report", "mathematical", "adoption", "production_certification")
TARGET_KINDS = APPROVED_OBJECTS

ID_PREFIX = {
    "OwnerIdentity": "OWN", "TrustAnchorRecord": "TRT", "PendingFileRecord": "PND",
    "FileVerificationRecord": "FVR", "FileReference": "REF",
    "SnapshotManifest": "SNM", "FileArtifact": "ART", "OwnerDecision": "DEC",
}
ID_FIELD = {
    "OwnerIdentity": "owner_id", "TrustAnchorRecord": "anchor_id",
    "PendingFileRecord": "pending_id", "FileVerificationRecord": "record_id",
    "FileReference": "ref_id", "SnapshotManifest": "manifest_id",
    "FileArtifact": "artifact_id", "OwnerDecision": "decision_id",
}
IDENTITY_FIELDS = {
    "OwnerIdentity": ("object_type", "owner_id", "display_name", "authorized_for_adjudication", "identity_ref"),
    "TrustAnchorRecord": ("object_type", "anchor_id", "anchor_ref", "signing_key_ref", "signature_present"),
    "PendingFileRecord": ("object_type", "pending_id", "file_ref", "reason_code", "owner_ref"),
    "FileVerificationRecord": ("object_type", "record_id", "artifact_ref", "phase", "verification_seq",
                               "observed_sha256", "recorded_by_owner_ref"),
    "FileReference": ("object_type", "ref_id", "target_kind", "target_id", "target_sha256", "provenance"),
    "SnapshotManifest": ("object_type", "manifest_id", "schema_version", "snapshot_kind", "source_snapshot_ref",
                         "source_snapshot_status", "created_by_owner_ref", "artifact_refs", "signature_ref"),
    "FileArtifact": ("object_type", "artifact_id", "logical_name", "provenance", "content_sha256",
                     "content_bytes", "source_refs"),
    "OwnerDecision": ("object_type", "decision_id", "decided_by_owner_ref", "target_refs", "decision_text",
                      "declared_rule_ids", "semantic_triggers"),
}


def canonical_bytes(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def identity_digest(obj_type, obj):
    own_id = ID_FIELD[obj_type]
    payload = {k: obj.get(k) for k in IDENTITY_FIELDS[obj_type] if k != own_id}
    return sha256_bytes(canonical_bytes(payload))


def expected_object_id(obj_type, obj):
    return "%s-%s" % (ID_PREFIX[obj_type], identity_digest(obj_type, obj)[:32])


def load_schema(name):
    with open(os.path.join(SCHEMAS, name), encoding="utf-8") as f:
        return json.load(f)


def load_rules():
    return load_schema("unresolved-spec-rules.json")


def _resolve_ref(schema, ref, root):
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return None
    node = root
    for part in ref[2:].split("/"):
        node = node.get(part) if isinstance(node, dict) else None
    return node


def validate_schema(instance, schema, root=None, path="$"):
    """Deterministic executable evaluator for the JSON Schema subset used by this package.

    Supported keywords: $ref, type, enum, const, required, properties, additionalProperties,
    pattern, minItems, maxItems, items, minimum, maximum, format(sha256-hex), x-no-fields.
    Returns list of error strings (empty == schema valid).
    """
    root = root or schema
    errs = []
    if isinstance(schema, bool):
        return [] if schema else ["%s: schema false" % path]
    if "$ref" in schema:
        target = _resolve_ref(schema, schema["$ref"], root)
        if target is None:
            return ["%s: unresolvable $ref %s" % (path, schema["$ref"])]
        return validate_schema(instance, target, root, path)
    t = schema.get("type")
    if t is not None:
        types = (t,) if isinstance(t, str) else tuple(t)
        ok = False
        for one in types:
            if one == "object": ok = ok or isinstance(instance, dict)
            elif one == "array": ok = ok or isinstance(instance, list)
            elif one == "string": ok = ok or isinstance(instance, str)
            elif one == "integer": ok = ok or (isinstance(instance, int) and not isinstance(instance, bool))
            elif one == "number": ok = ok or (isinstance(instance, (int, float)) and not isinstance(instance, bool))
            elif one == "boolean": ok = ok or isinstance(instance, bool)
            elif one == "null": ok = ok or instance is None
        if not ok:
            return ["%s: type mismatch (expected %s, got %s)" % (path, types, type(instance).__name__)]
    if "const" in schema and instance != schema["const"]:
        errs.append("%s: const mismatch" % path)
    if "enum" in schema and instance not in schema["enum"]:
        errs.append("%s: not in enum %s" % (path, schema["enum"]))
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errs.append("%s: below minLength" % path)
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errs.append("%s: above maxLength" % path)
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errs.append("%s: pattern mismatch %s" % (path, schema["pattern"]))
        if schema.get("format") == "sha256-hex" and re.fullmatch(r"[0-9a-f]{64}", instance) is None:
            errs.append("%s: invalid sha256-hex" % path)
    if isinstance(instance, int) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errs.append("%s: below minimum" % path)
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errs.append("%s: below minItems" % path)
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errs.append("%s: above maxItems" % path)
        if "items" in schema:
            for i, item in enumerate(instance):
                errs.extend(validate_schema(item, schema["items"], root, "%s[%d]" % (path, i)))
    if isinstance(instance, dict):
        for k in schema.get("required", []):
            if k not in instance:
                errs.append("%s: missing required key %s" % (path, k))
        props = schema.get("properties", {})
        for k, v in instance.items():
            if k in props:
                errs.extend(validate_schema(v, props[k], root, "%s.%s" % (path, k)))
            elif schema.get("additionalProperties") is False:
                errs.append("%s: additional property %s" % (path, k))
        for forbidden in schema.get("x-no-fields", []):
            if forbidden in instance:
                errs.append("%s: forbidden mutable field %s" % (path, forbidden))
    return errs


def schema_for(obj_type):
    return load_schema("%s.schema.json" % obj_type)
