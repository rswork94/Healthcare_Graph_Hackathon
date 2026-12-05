from __future__ import annotations

from pathlib import Path

from hcgraph.security import KEY_PREFIX, ApiKeyStore, Role, Scope, has_scope, hash_key, scopes_for


def test_admin_has_every_scope_and_viewer_the_fewest() -> None:
    assert scopes_for(Role.ADMIN) == frozenset(Scope)
    for role in Role:
        assert scopes_for(Role.VIEWER) <= scopes_for(role)


def test_sensitive_scopes_are_restricted() -> None:
    assert not has_scope(Role.VIEWER, Scope.AUDIT_READ)
    assert has_scope(Role.AUDITOR, Scope.AUDIT_READ) and has_scope(Role.AUDITOR, Scope.REPLAY)
    assert not has_scope(Role.AUDITOR, Scope.CONFIG_WRITE)
    assert has_scope(Role.CURATOR, Scope.CURATION_WRITE) and not has_scope(Role.CURATOR, Scope.CHAOS)
    assert has_scope(Role.OPERATOR, Scope.CHAOS) and not has_scope(Role.OPERATOR, Scope.KEYS_MANAGE)
    for role in (Role.VIEWER, Role.AUDITOR, Role.CURATOR, Role.OPERATOR):
        assert not has_scope(role, Scope.TENANTS_MANAGE)


def test_key_lifecycle(tmp_path: Path) -> None:
    path = tmp_path / "keys.yaml"
    store = ApiKeyStore(path)
    key, record = store.create(hospital_tenant_id="hosp_alpha", role=Role.AUDITOR, label="ci")

    assert key.startswith(KEY_PREFIX) and len(key) == len(KEY_PREFIX) + 32
    stored = path.read_text(encoding="utf-8")
    assert key not in stored and hash_key(key) in stored
    assert oct(path.stat().st_mode)[-3:] == "600"

    principal = ApiKeyStore(path).authenticate(key)
    assert principal is not None
    assert (principal.hospital_tenant_id, principal.role, principal.key_id) == (
        "hosp_alpha",
        Role.AUDITOR,
        record.key_id,
    )

    assert store.authenticate(key[:-1] + ("A" if key[-1] != "A" else "B")) is None
    assert store.authenticate(None) is None
    assert store.authenticate("sk-not-ours") is None

    new_key, new_record = store.rotate(record.key_id)
    assert store.authenticate(key) is None
    rotated = store.authenticate(new_key)
    assert rotated is not None and rotated.key_id == new_record.key_id != record.key_id
    assert rotated.hospital_tenant_id == "hosp_alpha" and rotated.role is Role.AUDITOR

    store.revoke(new_record.key_id)
    assert store.authenticate(new_key) is None
    assert [r.active for r in store.list()] == [False, False]
