# clarity_v03.py — ClaritySprint (V0.3) — Diagnóstico + plano + post + persistência CSV + webhook (opcional)
# Run:
#   pip install -r requirements.txt
#   streamlit run clarity_v03.py

import os
import csv
import json
import requests
from io import BytesIO
from datetime import datetime
import streamlit as st
import pandas as pd

# ---------------------------
# Config / Paths
# ---------------------------
st.set_page_config(page_title="ClaritySprint — Diagnóstico (V0.3)", layout="centered")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

DIAG_FILE = os.path.join(DATA_DIR, "diagnostics.csv")
FB_FILE = os.path.join(DATA_DIR, "feedbacks.csv")
VISITS_FILE = os.path.join(DATA_DIR, "visits.csv")

# ---------------------------
# Utils: CSV append + webhook
# ---------------------------
def append_csv(path, row, header):
    write_header = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header)
        if write_header:
            writer.writeheader()
        writer.writerow(row)

def log_visit(name=None, extra=None):
    row = {
        "timestamp": datetime.utcnow().isoformat(),
        "name": name or "",
        "extra": json.dumps(extra or {})
    }
    append_csv(VISITS_FILE, row, header=["timestamp","name","extra"])

# ---------------------------
# Small generators / helpers
# ---------------------------
def profile_from_answers(q1_text):
    # simple mapping: if user wrote a pain that maps to explorer/builder/climber
    if "perd" in q1_text.lower() or "não sei" in q1_text.lower():
        return "Explorer"
    # fallback: use options
    return "Builder"

def gen_profile_summary(answers, profile):
    name = answers.get("name") or "Você"
    goal = answers.get("goal") or "entrar em dados/finanças"
    level = answers.get("level") or "iniciante"
    pain = answers.get("pain") or "falta de direção"
    s = (f"{name} — Nível: {level}. Objetivo: {goal}. Principal trava: {pain}. "
         f"Perfil detectado: {profile}. Prioridade imediata: focar em 1 skill e entregar 1 mini-projeto.")
    return s

def gen_mini_plan(profile, answers):
    if profile == "Explorer":
        plan = (
            "Plano 30 dias (Explorer):\n"
            "1) Semana 1: fundamentos (Python básico / SQL básico) — 30 min/dia.\n"
            "2) Semana 2: mini-projeto 1 — análise exploratória de um CSV público (documente 3 insights).\n"
            "3) Semana 3: poste 1 learning no LinkedIn + ajuste headline.\n"
            "4) Semana 4: aplique para 5 vagas + peça 2 feedbacks.\n"
            "Ação imediata: escolha um dataset e faça 1 gráfico hoje."
        )
    elif profile == "Builder":
        plan = (
            "Plano 30 dias (Builder):\n"
            "1) Semana 1: SQL + Pandas aplicado — exercícios práticos.\n"
            "2) Semana 2: mini-case direcionado (1 página com resultado e interpretação).\n"
            "3) Semana 3: refinar LinkedIn + 2 posts sobre aprendizados.\n"
            "4) Semana 4: aplicar 10 vagas e preparar exemplos para entrevistas.\n"
            "Ação imediata: documente 1 projeto no GitHub com README."
        )
    else:  # Climber or fallback
        plan = (
            "Plano 30 dias (Climber):\n"
            "1) Semana 1: aprofundar um tópico relevante da área alvo.\n"
            "2) Semana 2: construir um case mais avançado (foco em resultado e métricas).\n"
            "3) Semana 3: preparar respostas para entrevistas técnicas e comportamentais.\n"
            "4) Semana 4: conectar com 5 profissionais da área e pedir feedback sobre o case.\n"
            "Ação imediata: escolha 1 tópico avançado e faça um resumo de 500 palavras."
        )
    return plan

def gen_linkedin_post(project_title, insight, result_line):
    post = (
        f"Construí um mini-projeto: **{project_title}**\n\n"
        f"Insight: {insight}\n\n"
        f"Resultado rápido: {result_line}\n\n"
        "Se você está começando em dados/finanças, tente estruturar aprendizado em capítulos + mini-aplicações. "
        "Isso transforma teoria em entrega. #datascience #carreira #finanças"
    )
    return post

def to_txt_bytes(s):
    b = BytesIO()
    b.write(s.encode("utf-8"))
    b.seek(0)
    return b

def df_from_diag(d):
    if not d:
        return pd.DataFrame()
    row = {k: v for k, v in d.items()}
    row["profile"] = d.get("profile")
    row["timestamp"] = datetime.utcnow().isoformat()
    return pd.DataFrame([row])

# ---------------------------
# Session init
# ---------------------------
st.session_state.setdefault("diagnostic", {})
st.session_state.setdefault("feedbacks", [])

# ---------------------------
# Styling (dark, leve)
# ---------------------------
st.markdown("""
<style>
:root{--bg:#0c0f14;--card:#12161f;--text:#e6ecf3;--muted:#9aa6b8;--accent:#4ea8de;}
html, body, [class*="css"]{background:var(--bg)!important;color:var(--text)!important;font-family:Inter, sans-serif;}
.card{background:var(--card);padding:16px;border-radius:12px;border:1px solid rgba(255,255,255,0.04);box-shadow:0 6px 18px rgba(0,0,0,0.4);}
.small{color:var(--muted);font-size:0.95rem}
.button-primary > button{background:var(--accent)!important;color:white!important;border-radius:8px!important;}
</style>
""", unsafe_allow_html=True)

# ---------------------------
# Header + log visit
# ---------------------------
st.markdown("<div class='card'><h1 style='margin:0'>ClaritySprint — Diagnóstico (V0.3)</h1><div class='small'>Diagnóstico rápido + mini-plano + post + feedback — pronto para testers.</div></div>", unsafe_allow_html=True)
st.write("")

# register visit (optional: name if present)
log_visit(name=st.session_state.get("diagnostic", {}).get("name",""))

# ---------------------------
# Diagnostic form
# ---------------------------
with st.form("diag_form"):
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    name = st.text_input("Seu nome (opcional)", value=st.session_state["diagnostic"].get("name",""))
    level = st.selectbox("Nível atual", ["iniciante", "estudante", "junior"], index=0)
    goal = st.text_input("Objetivo (ex: vaga júnior em dados/analista quant)", value=st.session_state["diagnostic"].get("goal",""))
    pain = st.text_input("Maior dificuldade hoje (ex: não sei por onde começar, falta de portfólio)", value=st.session_state["diagnostic"].get("pain",""))
    time_budget = st.select_slider("Horas por semana disponíveis", options=[0,2,4,6,8,10,15], value=st.session_state["diagnostic"].get("time",6))
    style_learn = st.selectbox("Como prefere aprender?", ["Projetos simples","Resumo + aplicação","Acompanhamento","Teoria primeiro"])
    submit = st.form_submit_button("Gerar mini-plano")
    st.markdown("</div>", unsafe_allow_html=True)

if submit:
    answers = {"name": name, "level": level, "goal": goal, "pain": pain, "time": time_budget, "style": style_learn}
    profile = profile_from_answers(pain or "")
    answers["profile"] = profile
    st.session_state["diagnostic"] = answers

    # persist diagnostic to CSV
    diag_row = {
        "timestamp": datetime.utcnow().isoformat(),
        "name": answers.get("name",""),
        "level": answers.get("level",""),
        "goal": answers.get("goal",""),
        "pain": answers.get("pain",""),
        "time": answers.get("time",""),
        "style": answers.get("style",""),
        "profile": answers.get("profile","")
    }
    append_csv(DIAG_FILE, diag_row, header=["timestamp","name","level","goal","pain","time","style","profile"])
    log_visit(name=answers.get("name",""), extra={"action":"diagnostic_submitted"})

# ---------------------------
# Show results + downloads if diagnostic exists
# ---------------------------
if st.session_state["diagnostic"]:
    diag = st.session_state["diagnostic"]
    profile = diag["profile"]
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.subheader(f"Perfil detectado — {profile}")
    st.write(gen_profile_summary(diag, profile))
    st.markdown("---")
    st.write("**Mini-plano gerado (resumido)**")
    plan_txt = gen_mini_plan(profile, diag)
    st.text_area("Plano (edite se quiser)", value=plan_txt, height=220, key="plan_area")
    col1, col2, col3 = st.columns([1,1,1])
    with col1:
        st.download_button("Baixar plano (.txt)", data=to_txt_bytes(plan_txt), file_name="claritysprint_plan.txt")
    with col2:
        df = df_from_diag(diag)
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("Exportar diagnóstico (CSV)", data=csv, file_name="clarity_diagnostic.csv")
    with col3:
        dm = (f"Oi [Nome], tô testando o ClaritySprint — diagnóstico rápido para destravar carreira em dados/finanças. "
              f"Você topa testar? Link: [COLE_AQUI_O_LINK_DO_SEU_APP]")
        st.text_area("DM pronta (copie e cole)", value=dm, height=100, key="dm_area")
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.subheader("Gerador rápido de post LinkedIn")
    p_title = st.text_input("Título do mini-projeto", value="Mini-projeto: análise simples", key="p_title")
    p_insight = st.text_input("Insight (resuma em 1 frase)", value="volatilidade aumentou no mês X", key="p_insight")
    p_result = st.text_input("Resultado rápido (ex: retorno ≈ 2%)", value="retorno ≈ 2%", key="p_result")
    if st.button("Gerar post"):
        post_text = gen_linkedin_post(p_title, p_insight, p_result)
        st.text_area("Post gerado (copie e publique)", value=post_text, height=200)
        st.download_button("Baixar post (.txt)", data=to_txt_bytes(post_text), file_name="clarity_post.txt")
    st.markdown("</div>", unsafe_allow_html=True)

# ---------------------------
# Feedback form (persist)
# ---------------------------
st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
st.markdown("<div class='card'><h3 style='margin:0'>Feedback rápido (após testar)</h3><div class='small'>Peça para o tester preencher isto — fica salvo e pode ser exportado.</div></div>", unsafe_allow_html=True)

with st.form("fb_form", clear_on_submit=True):
    fb_profile = st.selectbox("Qual perfil apareceu no app?", ["Explorer","Builder","Climber"])
    fb_help = st.selectbox("Isso ajudou a ter clareza?", ["Sim", "Mais ou menos", "Não"])
    fb_value = st.selectbox("Você pagaria por isso? (R$39)", ["Sim","Talvez","Não"])
    fb_notes = st.text_area("Observações (2 frases)", height=90)
    fb_submit = st.form_submit_button("Enviar feedback")
    if fb_submit:
        f = {
            "timestamp": datetime.utcnow().isoformat(),
            "profile": fb_profile,
            "helped": fb_help,
            "would_pay": fb_value,
            "notes": fb_notes
        }
        st.session_state["feedbacks"].append(f)

        # persist feedback CSV
        fb_row = {
            "timestamp": f["timestamp"],
            "profile": f["profile"],
            "helped": f["helped"],
            "would_pay": f["would_pay"],
            "notes": f["notes"]
        }
        append_csv(FB_FILE, fb_row, header=["timestamp","profile","helped","would_pay","notes"])

        log_visit(extra={"action":"feedback_submitted", "profile": fb_profile})
        st.success("Obrigado! Feedback registrado.")

# ---------------------------
# Show collected feedbacks (session) and allow download of CSV files on server
# ---------------------------
if st.session_state["feedbacks"]:
    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    st.markdown("<div class='card'><b>Feedbacks coletados (sessão)</b>", unsafe_allow_html=True)
    fb_df = pd.DataFrame(st.session_state["feedbacks"])
    st.dataframe(fb_df)
    csv_fb = fb_df.to_csv(index=False).encode("utf-8")
    st.download_button("Baixar feedbacks (sessão).csv", data=csv_fb, file_name="clarity_feedbacks_session.csv")
    st.markdown("</div>", unsafe_allow_html=True)

# ---------------------------
# Provide server-side CSV download (files saved in data/)
# ---------------------------
st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
st.markdown("<div class='card'><b>Admin — downloads</b><div class='small'>Se você estiver rodando local, os arquivos estão em ./data/</div></div>", unsafe_allow_html=True)

# buttons to download server CSVs (if they exist)
col_a, col_b, col_c = st.columns([1,1,1])
with col_a:
    if os.path.exists(DIAG_FILE):
        with open(DIAG_FILE, "rb") as f:
            st.download_button("Baixar diagnostics.csv", data=f, file_name="diagnostics.csv")
with col_b:
    if os.path.exists(FB_FILE):
        with open(FB_FILE, "rb") as f:
            st.download_button("Baixar feedbacks.csv", data=f, file_name="feedbacks.csv")
with col_c:
    if os.path.exists(VISITS_FILE):
        with open(VISITS_FILE, "rb") as f:
            st.download_button("Baixar visits.csv", data=f, file_name="visits.csv")

# ---------------------------
# Footer guidance
# ---------------------------
st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
st.markdown("<div class='card'><b>Próximo passo (faça agora):</b> envie 8–12 DMs com o link do app. Quando tiver 3 feedbacks, cole aqui os resultados e eu analiso.</div>", unsafe_allow_html=True)
