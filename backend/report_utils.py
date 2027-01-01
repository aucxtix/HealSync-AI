"""Shared helpers for medical report text extraction, plain-language patient summaries, and file attachment metadata."""

from __future__ import annotations

import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

from mediconnect.llm import LocalLLMClient


def extract_report_text(stored_path: Path | None, mime_type: str = "") -> str:
    """Extract readable text from an uploaded PDF report safely without crashing on binary/image files."""
    if not stored_path or not stored_path.is_file():
        return ""
    suffix = stored_path.suffix.lower()
    if suffix != ".pdf" and "pdf" not in mime_type.lower():
        return ""

    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(stored_path))
        chunks = [page.extract_text() or "" for page in reader.pages[:4]]
        text = "\n".join(chunks).strip()
        if text:
            return text[:3000]
    except Exception:
        pass

    pdftotext_bin = shutil.which("pdftotext")
    if pdftotext_bin:
        try:
            proc = subprocess.run(
                [pdftotext_bin, "-l", "4", str(stored_path), "-"],
                capture_output=True,
                text=True,
                timeout=6,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()[:3000]
        except Exception:
            pass
    return ""


def build_patient_friendly_summary(
    test_name: str,
    clinical_summary: str,
    extracted_text: str = "",
) -> str:
    """Produce a plain-language summary understandable by everyday patients."""
    clean_test = (test_name or "Medical Report").strip()
    clean_clinical = (clinical_summary or "").strip()
    clean_text = (extracted_text or "").strip()

    prompt = (
        "Explain this medical/lab report in simple, calm, everyday English for a regular patient with no medical background.\n"
        "Rules:\n"
        "1. Keep it to 3-4 short bullet points.\n"
        "2. Explain what this test generally checks.\n"
        "3. Summarize ONLY the facts present below (never invent lab numbers or diagnose).\n"
        "4. End with: 'Note: This plain-language summary is for understanding only — please review clinical decisions with your doctor.'\n\n"
        f"Test Name: {clean_test}\n"
        f"Clinical / Upload Note: {clean_clinical or 'None'}\n"
        f"Extracted Document Text:\n{clean_text[:1800] or 'No machine-readable text extracted (scanned image or brief PDF).'}"
    )

    try:
        llm = LocalLLMClient()
        raw_reply = llm.chat(
            [
                {"role": "system", "content": "You translate clinical report details into clear, reassuring, non-technical language for patients."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
        reply = (
            raw_reply["choices"][0]["message"]["content"]
            if isinstance(raw_reply, dict)
            else str(raw_reply or "")
        )
        if reply and not reply.lower().startswith("error:") and len(reply.strip()) >= 30:
            return reply.strip()
    except Exception:
        pass

    # Deterministic plain-language fallback if LLM is offline/unavailable
    bullets = [
        f"• What this report is: {clean_test} helps your doctor check your current health status and track treatment progress.",
        f"• Recorded note: {clean_clinical or 'Your uploaded report file is attached and ready for review.'}",
    ]
    if clean_text:
        snippet = " ".join(clean_text.split())[:220]
        bullets.append(f"• Document excerpt: {snippet}...")
    else:
        bullets.append("• Format note: View or download the attached file above for exact printed values and reference ranges.")
    bullets.append("• Note: This plain-language summary is for understanding only — please review clinical decisions with your doctor.")
    return "\n".join(bullets)


def attach_report_files(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach the latest report_files metadata (if any) to each lab report dict."""
    for d in rows:
        f = conn.execute(
            "SELECT file_id, original_name, mime_type, size_bytes, reviewed_by_doctor, created_at "
            "FROM report_files WHERE lab_id = ? ORDER BY id DESC LIMIT 1",
            (d["lab_id"],),
        ).fetchone()
        d["file"] = dict(f) if f else None
    return rows
