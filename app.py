import io
import re
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import HTMLResponse
from pypdf import PdfReader

app = FastAPI(title="Smart PDF Study & Action Engine")


def extract_text_from_pdf(file_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(file_bytes))
    pages_text = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = page.extract_text() or ""
        txt = re.sub(r"\s+", " ", txt).strip()
        if txt:
            pages_text.append(f"[Page {idx}] {txt}")
    return "\n".join(pages_text)


def build_study_output(raw_text: str, language: str) -> dict:
    # Split into sentences for practical v1 extraction
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?।])\s+", raw_text)
        if len(s.strip()) > 30
    ]

    # Pick key lines (longer, informative sentences)
    ranked = sorted(sentences, key=lambda x: len(x), reverse=True)
    important_lines = ranked[:6] if ranked else ["PDF mein readable text nahi mila (scanned PDF ho sakti hai)."]

    # Build concise notes
    notes = important_lines[:4]

    # Generate simple practice MCQs from key sentences
    mcqs = []
    for i, line in enumerate(important_lines[:3], start=1):
        snippet = line[:95] + ("..." if len(line) > 95 else "")
        mcqs.append({
            "q": f"Q{i}. Based on the uploaded PDF, which statement is highlighted as important?",
            "options": [
                snippet,
                "This topic is unrelated to the uploaded document.",
                "The document states this is deprecated with no usage.",
                "None of the above are mentioned."
            ],
            "answer": "Option A"
        })

    lang_note = {
        "English": "Output structured in English mode (v1 rule-based extractor).",
        "Hindi": "Output structured in Hindi mode (v1 rule-based extractor).",
        "Hinglish": "Output structured in Hinglish mode (v1 rule-based extractor)."
    }.get(language, "Output structured in selected language.")

    return {
        "language_mode": language,
        "status_note": lang_note,
        "important_topics": [
            "Core Concepts & Key Takeaways",
            "High-Priority Definitions & Statements",
            "Quick Revision & Self-Test"
        ],
        "important_lines": important_lines,
        "notes": notes,
        "mcqs": mcqs,
    }


@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html>
        <head>
            <title>Smart PDF Study & Action Engine</title>
            <style>
                body { font-family: Arial, sans-serif; max-width: 760px; margin: 30px auto; padding: 20px; background: #0b1120; color: #f8fafc; }
                .card { background: #1e293b; padding: 18px; border-radius: 10px; margin-top: 18px; }
                input, select, button { width: 100%; padding: 10px; margin-top: 10px; border-radius: 6px; border: none; font-size: 15px; }
                button { background: #22c55e; color: #052e16; font-weight: bold; cursor: pointer; }
                h3 { color: #38bdf8; margin-top: 0; }
                li { margin-bottom: 8px; }
            </style>
        </head>
        <body>
            <h2>📄 Smart PDF Study & Action Engine (v1)</h2>
            <p>PDF upload karein, language chunein, aur Important Lines, Notes, aur MCQs turant dekhein.</p>

            <div class="card">
                <input type="file" id="pdfFile" accept="application/pdf" />
                <select id="lang">
                    <option value="Hinglish">Hinglish</option>
                    <option value="English">English</option>
                    <option value="Hindi">Hindi</option>
                </select>
                <button onclick="processPdf()">Generate Study Pack</button>
            </div>

            <div id="output"></div>

            <script>
                async function processPdf() {
                    const fileInput = document.getElementById('pdfFile');
                    const lang = document.getElementById('lang').value;
                    const out = document.getElementById('output');

                    if (!fileInput.files.length) {
                        out.innerHTML = '<div class="card">Pehle ek PDF file select karein.</div>';
                        return;
                    }

                    out.innerHTML = '<div class="card">PDF analyze ho rahi hai... thoda wait karein.</div>';

                    const formData = new FormData();
                    formData.append('file', fileInput.files[0]);
                    formData.append('language', lang);

                    const res = await fetch('/analyze-pdf', {
                        method: 'POST',
                        body: formData
                    });
                    const data = await res.json();

                    let html = `<div class="card"><b>Mode:</b> ${data.language_mode} — ${data.status_note}</div>`;

                    html += `<div class="card"><h3>⭐ Kya Important Hai</h3><ul>` +
                        data.important_topics.map(t => `<li>${t}</li>`).join('') +
                        `</ul></div>`;

                    html += `<div class="card"><h3>📌 Kaun-Kaun Si Lines Important Hain</h3><ul>` +
                        data.important_lines.map(l => `<li>${l}</li>`).join('') +
                        `</ul></div>`;

                    html += `<div class="card"><h3>📝 Short Notes</h3><ul>` +
                        data.notes.map(n => `<li>${n}</li>`).join('') +
                        `</ul></div>`;

                    html += `<div class="card"><h3>❓ Practice MCQs</h3>` +
                        data.mcqs.map(m => `
                            <div style="margin-bottom:14px;">
                                <b>${m.q}</b>
                                <ul>${m.options.map(o => `<li>${o}</li>`).join('')}</ul>
                                <b>Answer:</b> ${m.answer}
                            </div>
                        `).join('') +
                        `</div>`;

                    out.innerHTML = html;
                }
            </script>
        </body>
    </html>
    """


@app.post("/analyze-pdf")
async def analyze_pdf(file: UploadFile = File(...), language: str = Form("Hinglish")):
    content = await file.read()
    text = extract_text_from_pdf(content)
    if not text:
        return {
            "language_mode": language,
            "status_note": "Is PDF mein direct selectable text nahi mila (shyd ye scanned/image PDF hai).",
            "important_topics": [],
            "important_lines": [],
            "notes": [],
            "mcqs": [],
        }
    return build_study_output(text, language)
