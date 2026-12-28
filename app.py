import os, re, secrets, time
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, abort, flash
from supabase import create_client

app = Flask(__name__, static_folder="public", static_url_path="")
app.secret_key = os.environ["SECRET_KEY"]
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SECURE=bool(os.environ.get("VERCEL")))

TIPOS = ["Hospedagem", "Alimentação", "Passeios", "Comércio", "Serviços"]
LIMITE_PENDENTES = 30
CSP = ("default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; base-uri 'self'; "
       "form-action 'self'; frame-ancestors 'none'")

def db():
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])

def campo(nome, limite=200):
    return request.form.get(nome, "").strip()[:limite]

def usuario_instagram(valor):
    v = valor.strip().rstrip("/")
    m = re.search(r"instagram\.com/([A-Za-z0-9._]{1,30})", v) or re.fullmatch(r"@?([A-Za-z0-9._]{1,30})", v)
    return m.group(1) if m else ""

def registra(pagina):
    if session.get("origem"):
        pagina += "?origem=" + session["origem"]
    db().table("acessos").insert({"nome": session.get("nome", "anônimo"), "pagina": pagina}).execute()

@app.after_request
def cabecalhos(r):
    r.headers["Content-Security-Policy"] = CSP
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    r.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return r

@app.before_request
def csrf():
    if request.method == "POST" and not secrets.compare_digest(
            request.form.get("csrf", "").encode(), session.get("csrf", "-").encode()):
        abort(400)

@app.context_processor
def contexto():
    session.setdefault("csrf", secrets.token_hex(16))
    return {"csrf": session["csrf"], "tipos": TIPOS, "contato_email": os.environ.get("CONTATO_EMAIL", "")}

def identificado(view):
    @wraps(view)
    def wrapper(*a, **k):
        if "nome" not in session:
            return redirect(url_for("entrar", destino=request.endpoint))
        if request.method == "GET":
            registra(request.path)
        return view(*a, **k)
    return wrapper

@app.route("/")
def index():
    tipo = request.args.get("tipo", "")
    origem = re.fullmatch(r"[a-z0-9-]{1,30}", request.args.get("origem", ""))
    if origem and "origem" not in session:
        session["origem"] = origem.group()
        registra("/")  # contagem anônima de leituras do QR code
    elif "nome" in session:
        registra("/")
    q = (db().table("estabelecimentos")
         .select("id,nome,tipo,descricao,endereco,contato,instagram,aceita_mumbuca").eq("aprovado", True))
    if tipo in TIPOS:
        q = q.eq("tipo", tipo)
    return render_template("index.html", lista=q.order("nome").execute().data, tipo=tipo)

@app.route("/entrar", methods=["GET", "POST"])
def entrar():
    destino = request.args.get("destino")
    destino = destino if destino in ("cadastro", "feedback") else "index"
    if request.method == "POST" and campo("nome", 80) and request.form.get("aceite"):
        session["nome"] = campo("nome", 80)
        registra("/entrar")
        return redirect(url_for(destino))
    return render_template("entrar.html")

@app.route("/cadastro", methods=["GET", "POST"])
@identificado
def cadastro():
    if request.method == "GET":
        session["t0"] = time.time()
        return render_template("cadastro.html")
    if campo("site"):  # armadilha para robôs: finge que deu certo
        flash("Cadastro recebido. Ele aparece na lista depois de ser conferido.")
        return redirect(url_for("index"))
    if time.time() - session.get("t0", 0) < 4:
        flash("Enviado rápido demais. Confira os dados e envie de novo.")
        return render_template("cadastro.html")
    pendentes = (db().table("estabelecimentos").select("id", count="exact")
                 .eq("aprovado", False).limit(1).execute().count or 0)
    if pendentes >= LIMITE_PENDENTES:
        flash("Os cadastros estão temporariamente fechados. Tente novamente em alguns dias.")
        return render_template("cadastro.html")
    dados = {c: campo(c, 500) for c in ("nome", "tipo", "descricao", "endereco", "contato")}
    dados["descricao"] = re.sub(r"\n{3,}", "\n\n", dados["descricao"].replace("\r\n", "\n").replace("\r", "\n"))
    dados["aceita_mumbuca"] = bool(request.form.get("aceita_mumbuca"))
    if campo("instagram"):
        dados["instagram"] = usuario_instagram(campo("instagram"))
        if not dados["instagram"]:
            flash("Não entendi o Instagram. Escreva o @ ou cole o link do perfil.")
            return render_template("cadastro.html")
    if dados["nome"] and dados["tipo"] in TIPOS and request.form.get("autorizo"):
        db().table("estabelecimentos").insert(dados).execute()
        flash("Cadastro recebido. Ele aparece na lista depois de ser conferido.")
        return redirect(url_for("index"))
    flash("Preencha o nome, escolha o tipo e marque a autorização.")
    return render_template("cadastro.html")

@app.route("/feedback", methods=["GET", "POST"])
@identificado
def feedback():
    if request.method == "POST":
        nota = request.form.get("nota", "")
        if nota in ("1", "2", "3", "4", "5"):
            db().table("feedbacks").insert({"nome": session["nome"], "nota": int(nota),
                                            "comentario": campo("comentario", 1000)}).execute()
            flash("Obrigado pela sua opinião.")
            return redirect(url_for("index"))
        flash("Escolha uma nota de 1 a 5.")
    return render_template("feedback.html")

@app.route("/denunciar/<int:eid>", methods=["POST"])
def denunciar(eid):
    n = session.get("denuncias", 0)
    if n >= 5:
        flash("Você atingiu o limite de denúncias desta visita.")
    else:
        session["denuncias"] = n + 1
        db().table("denuncias").insert({"estabelecimento_id": eid}).execute()
        flash("Denúncia recebida. Vamos conferir o anúncio.")
    return redirect(url_for("index"))

@app.route("/privacidade")
def privacidade():
    return render_template("privacidade.html")

@app.route("/api/saude")
def saude():
    """Chamada diária da Vercel (cron) para manter o projeto do Supabase ativo."""
    segredo = os.environ.get("CRON_SECRET")
    if segredo and request.headers.get("Authorization") != f"Bearer {segredo}":
        abort(401)
    db().table("estabelecimentos").select("id").limit(1).execute()
    return "ok"

@app.errorhandler(500)
def erro_servidor(e):
    return render_template("erro.html"), 503
