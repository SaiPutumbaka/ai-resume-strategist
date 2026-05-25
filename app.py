import os
import json
import re
import io
import asyncio
import nest_asyncio
import streamlit as st
import docx
from docx.shared import Pt

# Force the standard asyncio loop
asyncio.set_event_loop_policy(asyncio.DefaultEventLoopPolicy())
nest_asyncio.apply()

# Streamlit Page Config (Must be first)
st.set_page_config(page_title="AI Resume Strategist", layout="wide", initial_sidebar_state="collapsed")

# ADK Imports
try:
    from google.adk.agents import LlmAgent
    from google.adk.agents.sequential_agent import SequentialAgent
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
except ImportError:
    st.error("Missing packages. Please check requirements.txt")
    st.stop()

# Securely load API Key from Streamlit Secrets
if "GOOGLE_API_KEY" not in os.environ:
    try:
        os.environ["GOOGLE_API_KEY"] = st.secrets["GOOGLE_API_KEY"]
    except:
        st.warning("⚠️ GOOGLE_API_KEY not found in Streamlit Secrets.")

# Initialize Session Service for ADK
session_service = InMemorySessionService()
APP_NAME = "resume_strategist"
USER_ID = "cloud_user"
SESSION_ID = "cloud_session"

# ==========================================
# --- DOCUMENT ENGINE ---
# ==========================================
def extract_text_minimized(file_bytes):
    doc = docx.Document(io.BytesIO(file_bytes))
    return "\n".join([p.text.strip() for p in doc.paragraphs if p.text.strip()])

def apply_patch_preserve_style(original_bytes, replacements_list):
    doc = docx.Document(io.BytesIO(original_bytes))
    for item in replacements_list:
        old_text = item.get("old_text", "").strip()
        new_text = item.get("new_text", "").strip()
        if not old_text or not new_text: continue

        for p in doc.paragraphs:
            if old_text in p.text:
                first_run = p.runs[0] if p.runs else None
                font_name = first_run.font.name if first_run and first_run.font else None
                font_size = first_run.font.size if first_run and first_run.font else None
                font_color = first_run.font.color.rgb if first_run and first_run.font and first_run.font.color else None
                is_bold = first_run.bold if first_run else None
                is_italic = first_run.italic if first_run else None
                is_underline = first_run.underline if first_run else None

                replaced_text = p.text.replace(old_text, new_text)
                p.clear()
                new_run = p.add_run(replaced_text)
                
                if font_name: new_run.font.name = font_name
                if font_size: new_run.font.size = font_size
                if font_color: new_run.font.color.rgb = font_color
                new_run.bold = is_bold
                new_run.italic = is_italic
                new_run.underline = is_underline
                break

    out_stream = io.BytesIO()
    doc.save(out_stream)
    out_stream.seek(0)
    return out_stream

def create_cover_letter(cover_letter_text):
    doc = docx.Document()
    style = doc.styles['Normal']
    style.font.name = 'Arial'
    style.font.size = Pt(11)
    for line in cover_letter_text.split('\n'):
        doc.add_paragraph(line.strip())
    out_stream = io.BytesIO()
    doc.save(out_stream)
    out_stream.seek(0)
    return out_stream

# ==========================================
# --- MULTI-AGENT PIPELINE ---
# ==========================================
MODEL = "gemini-2.5-flash"

planner_agent = LlmAgent(
    model=MODEL, name="planner_agent",
    instruction='Extract the top 5 mandatory skills from the job description. Output ONLY a JSON list: {"keywords": ["skill1", "skill2"]}'
)

executor_agent = LlmAgent(
    model=MODEL, name="executor_agent",
    instruction='''If Output Type is "Tailored Resume": Act as a surgical editor. Output ONLY `{"replacements": [{"old_text": "...", "new_text": "..."}]}`. Strictly NO new sections or summaries.
    If Output Type is "Cover Letter": Output ONLY `{"cover_letter_text": "..."}` using standard business formatting.'''
)

reviewer_agent = LlmAgent(
    model=MODEL, name="reviewer_agent",
    instruction='''Evaluate the Executor's output. You MUST ALWAYS output this exact JSON schema using short, punchy bullet points:
    {"review": {"strategic_advice": ["..."], "changes_made": ["..."], "warnings_limitations": ["..."]}}'''
)

root_agent = SequentialAgent(name="resume_strategist", sub_agents=[planner_agent, executor_agent, reviewer_agent])
runner = Runner(agent=root_agent, app_name=APP_NAME, session_service=session_service)

def clean_json(text):
    try:
        cleaned = re.sub(r'```json\s*', '', text)
        cleaned = re.sub(r'```\s*$', '', cleaned).strip()
        return json.loads(cleaned)
    except Exception:
        return None

async def run_pipeline(resume_text, job_desc, output_type):
    if not getattr(session_service, "_session_initialized", False):
        await session_service.create_session(app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID)
        session_service._session_initialized = True

    prompt = f"Resume:\n{resume_text}\n\nJob Desc:\n{job_desc}\n\nOutput Type:\n{output_type}"
    content = types.Content(role="user", parts=[types.Part(text=prompt)])

    executor_data = {}
    reviewer_data = {}

    async for event in runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content):
        if getattr(event, "content", None) and event.content.parts:
            text = "\n".join([p.text for p in event.content.parts if p.text])
            parsed = clean_json(text)
            if parsed:
                if "replacements" in parsed or "cover_letter_text" in parsed:
                    executor_data = parsed
                if "review" in parsed:
                    reviewer_data = parsed

    return {"final_data": executor_data, "review": reviewer_data.get("review", {})}

# ==========================================
# --- PREMIUM STREAMLIT UI ---
# ==========================================
if "page" not in st.session_state:
    st.session_state.page = "landing"

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%); color: #f8fafc; }
    header {visibility: hidden;} footer {visibility: hidden;}
    div[data-testid="stForm"], .glass-card {
        background: rgba(255, 255, 255, 0.03) !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        backdrop-filter: blur(16px) !important;
        border-radius: 20px !important; padding: 2rem !important; margin-bottom: 1rem;
    }
    .warning-card { border: 1px solid rgba(245, 158, 11, 0.3) !important; background: rgba(245, 158, 11, 0.05) !important; }
    .stTextArea textarea, .stSelectbox div[data-baseweb="select"] {
        background-color: rgba(0, 0, 0, 0.4) !important; color: white !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important; border-radius: 10px !important;
    }
    .stButton>button, div[data-testid="stFormSubmitButton"] button, .stDownloadButton button {
        background: linear-gradient(90deg, #8b5cf6 0%, #06b6d4 100%) !important;
        color: white !important; border: none !important; border-radius: 12px !important;
        padding: 0.75rem 2rem !important; font-weight: 800 !important; width: 100%;
        letter-spacing: 1.5px !important; transition: transform 0.2s ease !important;
        box-shadow: 0 4px 15px rgba(139, 92, 246, 0.3) !important;
    }
    .stButton>button:hover, div[data-testid="stFormSubmitButton"] button:hover, .stDownloadButton button:hover {
        transform: translateY(-2px) !important; box-shadow: 0 10px 25px rgba(139, 92, 246, 0.5) !important;
    }
    .gradient-text {
        background: -webkit-linear-gradient(45deg, #c084fc, #22d3ee); -webkit-background-clip: text;
        -webkit-text-fill-color: transparent; font-size: 4.5rem !important; font-weight: 900 !important;
        text-align: center; margin-bottom: 0.5rem; padding-top: 2rem;
    }
    .sub-text { text-align: center; color: #cbd5e1; font-size: 1.3rem; margin-bottom: 4rem; font-weight: 300;}
    .feature-box { text-align: center; padding: 2rem; transition: transform 0.3s; }
    .feature-box:hover { transform: translateY(-5px); }
    .emoji-circle {
        font-size: 3rem; background: rgba(255,255,255,0.05); border-radius: 50%;
        width: 80px; height: 80px; line-height: 80px; margin: 0 auto 1.5rem auto;
        border: 1px solid rgba(255,255,255,0.1);
    }
</style>
""", unsafe_allow_html=True)

def render_landing_page():
    st.markdown("<h1 class='gradient-text'>AI Resume Strategist</h1>", unsafe_allow_html=True)
    st.markdown("<p class='sub-text'>Leverage a multi-agent AI architecture to tailor your resume, craft compelling cover letters, and bypass the ATS.</p>", unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        st.markdown("""
        <div class='glass-card feature-box'><div class='emoji-circle'>🧠</div>
        <h3 style='color: white;'>1. Planner Agent</h3><p style='color: #94a3b8;'>Analyzes career goals and extracts mandatory keywords.</p></div>
        """, unsafe_allow_html=True)
    with c2:
        st.markdown("""
        <div class='glass-card feature-box'><div class='emoji-circle'>✍️</div>
        <h3 style='color: white;'>2. Executor Agent</h3><p style='color: #94a3b8;'>Acts as a surgical editor drafting tailored bullets.</p></div>
        """, unsafe_allow_html=True)
    with c3:
        st.markdown("""
        <div class='glass-card feature-box'><div class='emoji-circle'>🔍</div>
        <h3 style='color: white;'>3. Reviewer Agent</h3><p style='color: #94a3b8;'>Critiques the output for ATS compatibility and clarity.</p></div>
        """, unsafe_allow_html=True)

    st.write("") 
    _, col2, _ = st.columns([1, 2, 1])
    with col2:
        if st.button("🚀 LAUNCH ENGINE", use_container_width=True):
            st.session_state.page = "tool"
            st.rerun()

def render_tool_page():
    col_back, col_title, _ = st.columns([1, 4, 1])
    with col_back:
        if st.button("← Back to Home"):
            st.session_state.page = "landing"
            st.rerun()
    with col_title:
        st.markdown("<h2 style='text-align: center; color: #c084fc; margin-top: 0;'>Strategy Engine</h2>", unsafe_allow_html=True)

    col1, col2 = st.columns([1, 1], gap="large")
    with col1:
        with st.form("input_form"):
            st.markdown("### 📝 Application Inputs")
            uploaded_file = st.file_uploader("Upload Resume (.docx)", type=["docx"])
            job_description = st.text_area("Target Job Description", height=200)
            output_type = st.selectbox("Strategy Required", ["Tailored Resume", "Cover Letter"])
            submitted = st.form_submit_button("GENERATE STRATEGY")

    with col2:
        if submitted:
            if not uploaded_file or not job_description:
                st.error("Please upload a resume and provide a job description.")
            else:
                with st.spinner("Agents are analyzing and patching..."):
                    file_bytes = uploaded_file.read()
                    resume_text = extract_text_minimized(file_bytes)
                    try:
                        result = asyncio.run(run_pipeline(resume_text, job_description, output_type))
                    except Exception as e:
                        result = None
                        st.error("Servers are experiencing high traffic. Please try again!")

                    if not result:
                        st.error("Failed to generate a valid response.")
                    else:
                        review_data = result.get("review", {})
                        final_data = result.get("final_data", {})

                        st.markdown("### 📊 Agent Analysis")
                        st.markdown(f"<div class='glass-card'><h4 style='color: #60a5fa;'>💡 Strategic Advice</h4>" +
                                    ''.join([f'<p>• {item}</p>' for item in review_data.get('strategic_advice', [])]) + "</div>", unsafe_allow_html=True)
                        st.markdown(f"<div class='glass-card'><h4 style='color: #34d399;'>✏️ What We Changed</h4>" +
                                    ''.join([f'<p>✓ {item}</p>' for item in review_data.get('changes_made', [])]) + "</div>", unsafe_allow_html=True)
                        st.markdown(f"<div class='glass-card warning-card'><h4 style='color: #fbbf24;'>⚠️ Warnings & Limitations</h4>" +
                                    ''.join([f'<p style="color: #fcd34d;">» {item}</p>' for item in review_data.get('warnings_limitations', [])]) + "</div>", unsafe_allow_html=True)

                        if output_type == "Tailored Resume" and "replacements" in final_data:
                            final_doc_stream = apply_patch_preserve_style(file_bytes, final_data["replacements"])
                            st.download_button("📥 DOWNLOAD TAILORED RESUME", final_doc_stream, "Tailored_Resume.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                        elif output_type == "Cover Letter" and "cover_letter_text" in final_data:
                            final_doc_stream = create_cover_letter(final_data["cover_letter_text"])
                            st.download_button("📥 DOWNLOAD COVER LETTER", final_doc_stream, "Cover_Letter.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")

if st.session_state.page == "landing":
    render_landing_page()
else:
    render_tool_page()