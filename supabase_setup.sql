-- 0. Clean slate (Drop existing conflicting tables)
drop table if exists execution_logs cascade;
drop table if exists vector_memory cascade;
drop table if exists memory cascade;
drop table if exists users cascade;
drop table if exists tenants cascade;

-- 1. Enable pgvector extension
create extension if not exists vector;

-- 2. Create tenants table (for multi-tenant auth)
create table tenants (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 3. Create users table (for application users/operators)
create table users (
    id uuid primary key default gen_random_uuid(),
    username text unique not null,
    password_hash text not null,
    role text not null default 'operator',
    tenant_id uuid references tenants(id),
    created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 4. Create memory table (for short-term memory)
create table memory (
    id uuid primary key default gen_random_uuid(),
    user_id text not null,
    role text not null,     -- 'user' or 'assistant'
    content text not null,
    tenant_id text,
    session_id text,
    created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 5. Create vector_memory table (for RAG / long-term memory)
create table vector_memory (
    id uuid primary key default gen_random_uuid(),
    user_id text not null,
    role text not null,
    content text not null,
    metadata jsonb,
    tenant_id text,
    embedding vector(384), -- 384 dimensions for all-MiniLM-L6-v2 (sentence-transformers defaults)
    created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 6. Create execution_logs table (for Dashboard view)
create table execution_logs (
    run_id text primary key,
    user_id text not null,
    tenant_id text,
    agent text,
    message text,
    response text,
    tool_calls jsonb,
    sub_agents jsonb,
    success boolean not null,
    error text,
    model text,
    duration_ms integer,
    created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 7. Create a PostgreSQL function for Vector Similarity Search (RAG)
create or replace function match_memories(
    query_embedding vector(384),
    match_user_id text,
    match_tenant_id text,
    match_threshold float,
    match_count int
)
returns table (
    id uuid,
    content text,
    similarity float
)
language sql stable
as $$
select
    vector_memory.id,
    vector_memory.content,
    1 - (vector_memory.embedding <=> query_embedding) as similarity
from vector_memory
where user_id = match_user_id
  and (match_tenant_id is null or tenant_id = match_tenant_id)
  and 1 - (vector_memory.embedding <=> query_embedding) > match_threshold
order by vector_memory.embedding <=> query_embedding
limit match_count;
$$;

-- 8. Insert initial Admin and Operator into Supabase
-- NOTE: We must create a default tenant first
insert into tenants (id, name) values ('00000000-0000-0000-0000-000000000001', 'Default Tenant') on conflict do nothing;

insert into users (username, password_hash, role, tenant_id) values
('admin', '$2b$12$Kk0G8n4XOP1bOHyA4z6eT.86nF3r9uD8P8d9X6P4QZ9C5w1n.8kOO', 'admin', '00000000-0000-0000-0000-000000000001'), -- Password: admin123
('operator', '$2b$12$oYQZ8xJw1bKHO/kQ9nF3r.yD8P8d9X6P4QZ9C5w1n.8kOOXkOOXkOO', 'operator', '00000000-0000-0000-0000-000000000001') -- Password: operator123
on conflict (username) do nothing;
