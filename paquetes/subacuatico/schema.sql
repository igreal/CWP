-- ============================================================================
-- Esquema de referencia de CWP para organizaciones de Digital Workers
-- Se usa cuando CWP no tiene aún tablas propias para estas entidades, o como
-- destino canónico que CWP lee. Si CWP ya tiene sus tablas, edita mapping.yaml
-- en lugar de usar este fichero.
-- Idempotente: se puede ejecutar varias veces.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS cwp;

DO $$ BEGIN
  CREATE EXTENSION IF NOT EXISTS vector;
EXCEPTION WHEN OTHERS THEN
  RAISE NOTICE 'pgvector no disponible: los embeddings se guardarán como JSON';
END $$;

CREATE TABLE IF NOT EXISTS cwp.organizations (
  id            text PRIMARY KEY,
  name          text NOT NULL,
  description   text,
  version       text,
  active        boolean NOT NULL DEFAULT true,
  metadata      jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS cwp.human_roles (
  id            text PRIMARY KEY,
  org_id        text NOT NULL REFERENCES cwp.organizations(id) ON DELETE CASCADE,
  name          text NOT NULL,
  description   text,
  assigned_user text,            -- email/usuario de CWP que ocupa el rol
  external      boolean NOT NULL DEFAULT false,
  metadata      jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS cwp.mcp_servers (
  id                text PRIMARY KEY,
  org_id            text NOT NULL REFERENCES cwp.organizations(id) ON DELETE CASCADE,
  name              text NOT NULL,
  origin            text,
  endpoint          text,
  status            text NOT NULL DEFAULT 'pendiente',   -- pendiente | activo | error
  requires_approval boolean NOT NULL DEFAULT false,
  tools             jsonb NOT NULL DEFAULT '[]'::jsonb,
  content_md        text,
  version           text
);

CREATE TABLE IF NOT EXISTS cwp.skills (
  id             text PRIMARY KEY,
  org_id         text NOT NULL REFERENCES cwp.organizations(id) ON DELETE CASCADE,
  name           text NOT NULL,
  category       text,
  risk           text,
  required_mcps  jsonb NOT NULL DEFAULT '[]'::jsonb,
  optional_mcps  jsonb NOT NULL DEFAULT '[]'::jsonb,
  content_md     text,
  version        text
);

CREATE TABLE IF NOT EXISTS cwp.agents (
  id                 text PRIMARY KEY,
  org_id             text NOT NULL REFERENCES cwp.organizations(id) ON DELETE CASCADE,
  name               text NOT NULL,
  alias              text,
  area               text,
  supervisor_role_id text REFERENCES cwp.human_roles(id) ON DELETE SET NULL,
  autonomy_max       text,
  autonomy_level     text NOT NULL DEFAULT 'N0',
  veto               boolean NOT NULL DEFAULT false,
  system_prompt      text,
  instructions_md    text,
  knowledge          jsonb NOT NULL DEFAULT '[]'::jsonb,
  model_profile      jsonb NOT NULL DEFAULT '{}'::jsonb,
  status             text NOT NULL DEFAULT 'detenido',   -- detenido | activo | pausado
  version            text
);

CREATE TABLE IF NOT EXISTS cwp.agent_skills (
  agent_id  text NOT NULL REFERENCES cwp.agents(id) ON DELETE CASCADE,
  skill_id  text NOT NULL REFERENCES cwp.skills(id) ON DELETE CASCADE,
  PRIMARY KEY (agent_id, skill_id)
);

CREATE TABLE IF NOT EXISTS cwp.agent_mcps (
  agent_id  text NOT NULL REFERENCES cwp.agents(id) ON DELETE CASCADE,
  mcp_id    text NOT NULL REFERENCES cwp.mcp_servers(id) ON DELETE CASCADE,
  scopes    jsonb NOT NULL DEFAULT '[]'::jsonb,
  PRIMARY KEY (agent_id, mcp_id)
);

CREATE TABLE IF NOT EXISTS cwp.knowledge_docs (
  id            text PRIMARY KEY,
  org_id        text NOT NULL REFERENCES cwp.organizations(id) ON DELETE CASCADE,
  doc_type      text,
  title         text,
  collection    text,
  is_guardrail  boolean NOT NULL DEFAULT false,
  source_path   text,
  content_md    text,
  version       text
);

CREATE TABLE IF NOT EXISTS cwp.knowledge_chunks (
  id          bigserial PRIMARY KEY,
  doc_id      text NOT NULL REFERENCES cwp.knowledge_docs(id) ON DELETE CASCADE,
  chunk_index integer NOT NULL,
  heading     text,
  content     text NOT NULL,
  embedding   jsonb            -- se convierte a vector si pgvector está disponible (ver abajo)
);

CREATE TABLE IF NOT EXISTS cwp.event_subscriptions (
  id          bigserial PRIMARY KEY,
  org_id      text NOT NULL REFERENCES cwp.organizations(id) ON DELETE CASCADE,
  event       text NOT NULL,
  publishers  jsonb NOT NULL DEFAULT '[]'::jsonb,
  subscribers jsonb NOT NULL DEFAULT '[]'::jsonb,
  action      text
);

CREATE TABLE IF NOT EXISTS cwp.piece_types (
  id          text PRIMARY KEY,
  org_id      text NOT NULL REFERENCES cwp.organizations(id) ON DELETE CASCADE,
  line        text,
  chain       jsonb NOT NULL DEFAULT '[]'::jsonb,
  approval    text,
  max_autonomy text,
  label_rule  text
);

CREATE TABLE IF NOT EXISTS cwp.triggers (
  id          text PRIMARY KEY,
  org_id      text NOT NULL REFERENCES cwp.organizations(id) ON DELETE CASCADE,
  agent_id    text NOT NULL REFERENCES cwp.agents(id) ON DELETE CASCADE,
  cron        text NOT NULL,
  timezone    text NOT NULL DEFAULT 'Europe/Madrid',
  task        text NOT NULL,
  enabled     boolean NOT NULL DEFAULT false
);

-- Si pgvector existe, convertir la columna de embeddings
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')
     AND (SELECT data_type FROM information_schema.columns
          WHERE table_schema='cwp' AND table_name='knowledge_chunks' AND column_name='embedding') = 'jsonb' THEN
    ALTER TABLE cwp.knowledge_chunks ALTER COLUMN embedding TYPE vector USING NULL;
  END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_chunks_doc ON cwp.knowledge_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_agents_org ON cwp.agents(org_id);
