-- Idempotent H5 digest webhook deliveries (app-owned ingress).
CREATE TABLE IF NOT EXISTS h5_webhook_delivery (
  delivery_id text PRIMARY KEY,
  received_at timestamptz NOT NULL DEFAULT now(),
  generated_at timestamptz,
  counts jsonb NOT NULL,
  payload jsonb NOT NULL,
  signature_verified boolean NOT NULL DEFAULT true
);
CREATE INDEX IF NOT EXISTS h5_webhook_delivery_received_idx
  ON h5_webhook_delivery (received_at DESC);
GRANT SELECT, INSERT ON h5_webhook_delivery TO scipal_core_app;
