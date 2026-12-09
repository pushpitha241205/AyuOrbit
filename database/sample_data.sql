-- AyuOrbit Demonstration Seed Data (Non-real fictional accounts)
-- Run after database/schema.sql. Password for all demo users below: DemoPass123
-- (Generate fresh hashes via `python -m backend.seed` for active bcrypt hashes)

USE ayuorbit;

INSERT IGNORE INTO roles (name, display_name, description) VALUES
  ('super_admin', 'Super Administrator', 'Full platform administration and governance'),
  ('home_admin', 'Old Age Home Administrator', 'Facility, room, resident, and caregiver management'),
  ('elderly', 'Elderly Person', 'Personal healthcare, medicine confirmation, voice assistant, SOS'),
  ('family', 'Family Member', 'Remote family monitoring and care coordination'),
  ('guardian', 'Guardian', 'Authorized legal guardian and emergency escalation contact'),
  ('caregiver', 'Caregiver', 'Daily care tasks, medication follow-ups, and emergency response'),
  ('doctor', 'Doctor', 'Clinical records, prescriptions, and appointment oversight');
