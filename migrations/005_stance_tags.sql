-- Stance tags from the France 2027 swipe labeling UI.
-- Compatible with SQLite (create_all) and Postgres (this migration).

create table if not exists stance_tags (
  id text primary key,
  claim_id text not null,
  target_id text not null,
  target_kind text not null,
  stance text not null,
  session_id text not null,
  topic_slug text not null default 'retraites',
  claim_text text not null default '',
  target_text text not null default '',
  position_id text not null default '',
  position_label text not null default '',
  card_id text not null default '',
  created_at timestamptz not null
);

create index if not exists stance_tags_session_idx on stance_tags (session_id, created_at);
create index if not exists stance_tags_topic_idx on stance_tags (topic_slug, created_at);
