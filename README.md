# AI Resume Strategist: Multi-Agent System 

An autonomous, multi-agent pipeline built to intelligently tailor resumes and draft cover letters for specific job descriptions while optimizing for modern Applicant Tracking Systems (ATS).

##  Architecture: The Agentic Pipeline
This application leverages a Sequential Agent architecture powered by `gemini-2.5-flash` and the Google Agent Development Kit (ADK). 
1. **Planner Agent:** Extracts strict, mandatory keywords and core requirements directly from the target job description.
2. **Executor Agent:** Acts as a surgical editor, utilizing a delta-patching algorithm to rewrite specific bullet points in a `.docx` file without destroying the user's original fonts, colors, or formatting.
3. **Reviewer Agent:** Critiques the executor's output, ensuring factual grounding and professional tone, while generating a transparent user dashboard.

##  Tech Stack
* **LLM Orchestration:** Google ADK (Agent Development Kit), Gemini API
* **Frontend:** Streamlit (Custom CSS Glassmorphism UI)
* **Document Processing:** Python-docx (Custom byte-stream patching)
* **Asynchronous Handling:** Asyncio, Nest_Asyncio

##  Business Value
Designed to solve the bottleneck of manual job application tailoring. By integrating LLM capabilities directly into document byte-streams, this tool reduces the time spent tailoring a resume from 30 minutes to 15 seconds while maintaining the exact visual identity of the original document. Built this tool for use during my own job search!
