import os, secrets
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, abort, flash
from supabase import create_client

app = Flask(__name__, static_folder="public", static_url_path="")
app.secret_key = os.environ["SECRET_KEY"]
app.config.update(SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=bool(os.environ.get("VERCEL")))

TIPOS = ["Hospedagem", "Alimentação", "Passeios", "Comércio", "Serviços"]

def db():
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])

def campo(nome, limite=200):
    return request.form.get(nome, "").strip()[:limite]

@app.before_request
def csrf():
    if request.method == "POST" and not secrets.compare_digest(
            request.form.get("csrf", "").encode(), session.get("csrf", "-").encode()):
        abort(400)

@app.context_processor
def contexto():
    session.setdefault("csrf", secrets.token_hex(16))
    return {"csrf": session["csrf"], "tipos": TIPOS}

def identificado(view):
    @wraps(view)
    def wrapper(*a, **k):
        if "nome" not in session:
            return redirect(url_for("entrar", destino=request.endpoint))
        if request.method == "GET":
            db().table("acessos").insert({"nome": session["nome"], "pagina": request.path}).execute()
        return view(*a, **k)
    return wrapper

@app.route("/")
def index():
    tipo = request.args.get("tipo", "")
    q = db().table("estabelecimentos").select("*").eq("aprovado", True)
    if tipo in TIPOS:
        q = q.eq("tipo", tipo)
    if "nome" in session:
        db().table("acessos").insert({"nome": session["nome"], "pagina": "/"}).execute()
    return render_template("index.html", lista=q.order("nome").execute().data, tipo=tipo)

@app.route("/entrar", methods=["GET", "POST"])
def entrar():
    destino = request.args.get("destino")
    destino = destino if destino in ("cadastro", "feedback") else "index"
    if request.method == "POST" and campo("nome", 80) and request.form.get("aceite"):
        session["nome"] = campo("nome", 80)
        db().table("acessos").insert({"nome": session["nome"], "pagina": "/entrar"}).execute()
        return redirect(url_for(destino))
    return render_template("entrar.html")

@app.route("/cadastro", methods=["GET", "POST"])
@identificado
def cadastro():
    if request.method == "POST":
        dados = {c: campo(c, 500) for c in ("nome", "tipo", "descricao", "endereco", "contato")}
        dados["aceita_mumbuca"] = bool(request.form.get("aceita_mumbuca"))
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
