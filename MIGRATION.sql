# Supabase migration — run in SQL editor at https://supabase.com/dashboard

ALTER TABLE tasks ADD COLUMN IF NOT EXISTS snooze_until date;

-- Categories table
CREATE TABLE IF NOT EXISTS categories (
  id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL UNIQUE
);

-- Enable RLS (match your tasks table policy)
ALTER TABLE categories ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Allow all" ON categories FOR ALL USING (true) WITH CHECK (true);
