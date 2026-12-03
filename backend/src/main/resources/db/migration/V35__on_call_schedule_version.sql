-- #296 part 5: a version for each service's on-call schedule, so a save made from a stale copy is refused (409)
-- instead of silently replacing another Admin's shifts. Separate from service.version, which guards the
-- service's own fields.
ALTER TABLE service ADD COLUMN schedule_version bigint NOT NULL DEFAULT 0;
