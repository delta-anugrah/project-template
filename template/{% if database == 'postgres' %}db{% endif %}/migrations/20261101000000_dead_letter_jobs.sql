-- migrate:up

-- Jobs that ran out of retries or carried an invalid payload; a person looks at them and decides.
CREATE TABLE dead_letter_jobs (
  id uuid PRIMARY KEY,
  queue text NOT NULL,
  payload jsonb NOT NULL,
  error text NOT NULL,
  request_id uuid,
  failed_at timestamptz NOT NULL
);
CREATE INDEX dead_letter_jobs_failed_at_idx ON dead_letter_jobs (failed_at DESC, id DESC);

-- migrate:down
