CREATE TABLE email_delivery (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    org_id          bigint NOT NULL REFERENCES organization (id),
    message_id      varchar(128) NOT NULL UNIQUE,
    notification_id bigint NOT NULL REFERENCES notification (id) ON DELETE CASCADE,
    status          varchar(20) NOT NULL CHECK (status IN ('SENT', 'SKIPPED', 'FAILED')),
    sent_at         timestamptz,
    CHECK ((status = 'SENT') = (sent_at IS NOT NULL))
);

CREATE INDEX email_delivery_org_idx ON email_delivery (org_id);
