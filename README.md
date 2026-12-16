# Turismo em Maricá
Projeto de extensão (Uninter): inclusão digital de pequenos comerciantes. Flask + Supabase + Vercel.

## Publicar
1. Supabase: crie um projeto, abra o SQL Editor e execute `schema.sql`.
2. Copie a Project URL e a Secret key (Project Settings).
3. GitHub: envie esta pasta para um repositório.
4. Vercel: importe o repositório e crie as variáveis `SUPABASE_URL`, `SUPABASE_SECRET_KEY` e `SECRET_KEY`
   (gere com `python -c "import secrets; print(secrets.token_hex(32))"`). Faça o deploy.
5. Aprovar um cadastro: Supabase > Table Editor > estabelecimentos > `aprovado = true`.

## Rodar no computador
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
Defina as três variáveis de ambiente e rode `flask run`.
