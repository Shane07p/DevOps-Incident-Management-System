package com.settle.audit.entity;

/** Only what Sprint 1 records. A later feature adds its own actions with the code that records them. */
public enum AuditAction {
    USER_CREATED,
    USER_ROLE_CHANGED,
    USER_DISABLED,
    USER_ENABLED,
    SERVICE_CREATED,
    SERVICE_UPDATED,
    INCIDENT_CREATED,
    INCIDENT_ACKNOWLEDGED,
    INCIDENT_COMMENT_ADDED,
    TOOL_REGISTERED,
    TOOL_REVOKED,
    ESCALATION_POLICY_UPDATED,
    ORG_CREATED,
    ON_CALL_SCHEDULE_UPDATED,
    MONITOR_CREATED,
    MONITOR_UPDATED,
    SERVICE_DEPENDENCIES_UPDATED,
    TOKEN_CREATED,
    TOKEN_REVOKED,
    RUNBOOK_CREATED,
    RUNBOOK_UPDATED,
    RUNBOOK_DELETED,
    HEARTBEAT_CREATED,
    HEARTBEAT_UPDATED,
    TELEMETRY_CONNECTED,
    TELEMETRY_DISCONNECTED,
    // A Google or GitHub account was linked to an existing person (D50).
    ACCOUNT_LINKED,
    // A person changed their own name or password on their profile (D51).
    USER_RENAMED,
    PASSWORD_CHANGED
}
