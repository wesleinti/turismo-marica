create table estabelecimentos (
  id bigint generated always as identity primary key,
  nome text not null, tipo text not null, descricao text, endereco text, contato text,
  aprovado boolean not null default false,
  criado_em timestamptz not null default now());
create table acessos (
  id bigint generated always as identity primary key,
  nome text not null, pagina text not null,
  criado_em timestamptz not null default now());
create table feedbacks (
  id bigint generated always as identity primary key,
  nome text not null, nota int not null check (nota between 1 and 5), comentario text,
  criado_em timestamptz not null default now());

-- RLS ligado e sem políticas: só o servidor (chave secreta) acessa
alter table estabelecimentos enable row level security;
alter table acessos enable row level security;
alter table feedbacks enable row level security;

-- Para os prints do relatório, no horário de Brasília
create view acessos_relatorio with (security_invoker = true) as
select nome, pagina,
  to_char(criado_em at time zone 'America/Sao_Paulo', 'DD/MM/YYYY HH24:MI') as data_hora
from acessos order by criado_em;

alter table estabelecimentos add column if not exists aceita_mumbuca boolean not null default false;

-- Segurança e contatos (dezembro)
alter table estabelecimentos add column if not exists instagram text;
create table if not exists denuncias (
  id bigint generated always as identity primary key,
  estabelecimento_id bigint not null,
  criado_em timestamptz not null default now());
alter table denuncias enable row level security;
grant select, insert on denuncias to service_role;
