import re
from io import BytesIO
from pathlib import Path
from functools import lru_cache

import numpy as np
from pypdf import PdfReader
from docx import Document

from app.services.embedding_service import get_sentence_model


# =========================================
# SECTION DEFINITIONS
# =========================================

SECTION_HEADINGS = {
    "summary": [
        "summary",
        "professional summary",
        "profile",
        "professional profile",
        "career summary",
        "objective",
        "career objective",
        "about me",
    ],
    "skills": [
        "skills",
        "technical skills",
        "core skills",
        "key skills",
        "technical competencies",
        "competencies",
        "skill set",
        "technology stack",
        "technologies",
    ],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
        "career history",
        "professional history",
    ],
    "projects": [
        "projects",
        "personal projects",
        "academic projects",
        "technical projects",
        "project experience",
        "selected projects",
    ],
    "education": [
        "education",
        "educational background",
        "academic background",
        "academic qualifications",
        "qualifications",
    ],
    "certifications": [
        "certifications",
        "certificates",
        "professional certifications",
        "licenses",
        "licenses and certifications",
    ],
    "achievements": [
        "achievements",
        "accomplishments",
        "awards",
        "honors",
        "recognition",
    ],
    "publications": [
        "publications",
        "research publications",
        "papers",
        "research papers",
    ],
    "languages": [
        "languages",
        "language proficiency",
    ],
    "interests": [
        "interests",
        "hobbies",
        "hobbies and interests",
    ],
    "references": [
        "references",
        "professional references",
    ],
}


# =========================================
# SEMANTIC FALLBACK DESCRIPTIONS
# =========================================

SECTION_DESCRIPTIONS = {
    "summary": (
        "A professional introduction, career summary, "
        "profile, objective or overview of the candidate."
    ),
    "skills": (
        "A list of technical skills, programming languages, "
        "software tools, technologies, frameworks, databases "
        "and technical competencies."
    ),
    "experience": (
        "Employment history, professional work experience, "
        "job responsibilities, work duties and achievements "
        "in professional roles."
    ),
    "projects": (
        "Technical projects, software projects, academic "
        "projects, personal projects, implementation details, "
        "project descriptions and technologies used."
    ),
    "education": (
        "Academic qualifications, degrees, universities, "
        "colleges, educational history and academic details."
    ),
    "certifications": (
        "Professional certifications, certificates, "
        "licenses and certification details."
    ),
    "achievements": (
        "Awards, professional accomplishments, honors, "
        "recognition and achievements."
    ),
    "publications": (
        "Research papers, publications, published work "
        "and academic research."
    ),
    "languages": (
        "Languages spoken, written languages and "
        "language proficiency."
    ),
    "interests": (
        "Personal interests, hobbies and activities."
    ),
}

# Contact and reference content should not be classified
# through the semantic fallback.
EXCLUDED_SECTIONS = {
    "contact",
    "references",
}


# =========================================
# TEXT CLEANING
# =========================================

def _clean_text(text):
    if not isinstance(text, str):
        return ""

    text = text.replace("\x00", "")
    text = text.replace("\u00a0", " ")
    text = text.replace("\u200b", "")

    text = re.sub(
        r"[ \t]+",
        " ",
        text,
    )

    text = re.sub(
        r"\n{3,}",
        "\n\n",
        text,
    )

    return text.strip()


def _normalize_heading(text):
    if not isinstance(text, str):
        return ""

    text = text.lower().strip()

    text = re.sub(
        r"[\u2010-\u2015]",
        "-",
        text,
    )

    text = re.sub(
        r"[^a-z0-9\s&/+.-]",
        "",
        text,
    )

    text = re.sub(
        r"\s+",
        " ",
        text,
    )

    return text.strip(
        " :.-"
    )


# =========================================
# HEADING LOOKUP
# =========================================

def _build_heading_lookup():
    lookup = {}

    for section, headings in SECTION_HEADINGS.items():

        for heading in headings:

            normalized = _normalize_heading(
                heading
            )

            lookup[normalized] = section

    return lookup


HEADING_LOOKUP = _build_heading_lookup()


def _identify_heading(line):
    """
    Identify whether a line represents a resume section heading.
    """

    normalized = _normalize_heading(
        line
    )

    if not normalized:
        return None

    if normalized in HEADING_LOOKUP:
        return HEADING_LOOKUP[normalized]

    return None


# =========================================
# FILE TEXT EXTRACTION
# =========================================


def extract_resume_text(file_path=None, file_bytes=None, filename=None):
    """
    Extract raw text from PDF or DOCX files.

    Supports:
        1. Existing local file paths.
        2. Uploaded file bytes from the AI API.
    """

    if file_bytes is not None:
        if not filename:
            raise ValueError("filename is required for uploaded files.")

        file_stream = BytesIO(file_bytes)
        extension = Path(filename).suffix.lower()

    else:
        if not file_path:
            raise ValueError("A file path or file bytes is required.")

        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(
                f"Resume file not found: {file_path}"
            )

        extension = file_path.suffix.lower()
        file_stream = str(file_path)

    if extension == ".pdf":

        reader = PdfReader(file_stream)

        pages = []

        for page in reader.pages:
            page_text = page.extract_text()

            if page_text:
                pages.append(page_text)

        text = "\n\n".join(pages)

    elif extension == ".docx":

        document = Document(file_stream)

        parts = []

        for paragraph in document.paragraphs:
            paragraph_text = paragraph.text.strip()

            if paragraph_text:
                parts.append(paragraph_text)

        for table in document.tables:
            for row in table.rows:
                cells = [
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                ]

                if cells:
                    parts.append(" | ".join(cells))

        text = "\n\n".join(parts)

    else:
        raise ValueError(
            "Unsupported resume format. "
            "Only PDF and DOCX are supported."
        )

    text = _clean_text(text)

    if not text:
        raise ValueError(
            "No text could be extracted from the resume."
        )

    return text



# =========================================
# HEADING-BASED SECTION PARSING
# =========================================

def _parse_heading_sections(text):
    """
    Parse sections using recognizable section headings.

    Unclassified content is preserved separately so it can
    later be classified by semantic fallback.
    """

    sections = {
        section: []
        for section in SECTION_HEADINGS
    }

    unclassified_blocks = []

    current_section = None

    lines = text.splitlines()

    for line in lines:

        cleaned_line = line.strip()

        if not cleaned_line:
            continue

        heading = _identify_heading(
            cleaned_line
        )

        if heading:

            current_section = heading

            continue

        if current_section:

            sections[current_section].append(
                cleaned_line
            )

        else:

            unclassified_blocks.append(
                cleaned_line
            )

    # Convert section line lists into strings.
    section_text = {}

    for section, content in sections.items():

        section_text[section] = "\n".join(
            content
        ).strip()

    # Preserve the original line boundaries.
    unclassified_text = "\n".join(
        unclassified_blocks
    ).strip()

    return (
        section_text,
        unclassified_text,
    )


# =========================================
# PARAGRAPH PRESERVATION
# =========================================

def _split_into_blocks(text):
    """
    Split unclassified content into manageable blocks.

    Handles blank lines and common resume bullet boundaries.
    """

    if not text:
        return []

    text = text.replace(
        "\r\n",
        "\n",
    )

    text = text.replace(
        "\r",
        "\n",
    )

    # Preserve blank-line paragraph boundaries.
    paragraphs = re.split(
        r"\n\s*\n",
        text,
    )

    blocks = []

    for paragraph in paragraphs:

        paragraph = paragraph.strip()

        if not paragraph:
            continue

        # Split remaining multiline content into separate
        # lines when it appears to represent separate items.
        lines = [
            line.strip()
            for line in paragraph.splitlines()
            if line.strip()
        ]

        if len(lines) <= 1:

            blocks.append(
                paragraph
            )

        else:

            blocks.extend(
                lines
            )

    return blocks


# =========================================
# SEMANTIC SECTION CLASSIFICATION
# =========================================

@lru_cache(maxsize=1)
def _get_section_embeddings():
    """
    Cache embeddings for section descriptions.
    """

    model = get_sentence_model()

    section_names = list(
        SECTION_DESCRIPTIONS.keys()
    )

    descriptions = [
        SECTION_DESCRIPTIONS[section]
        for section in section_names
    ]

    embeddings = model.encode(
        descriptions,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    return (
        section_names,
        embeddings,
    )


def _classify_content(
    block,
    threshold=0.38,
):
    """
    Classify an unstructured resume content block
    using semantic similarity to section descriptions.
    """

    if not block or not block.strip():
        return None

    model = get_sentence_model()

    section_names, section_embeddings = (
        _get_section_embeddings()
    )

    block_embedding = model.encode(
        [block],
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    similarities = np.dot(
        block_embedding,
        section_embeddings.T,
    )[0]

    best_index = int(
        np.argmax(
            similarities
        )
    )

    best_score = float(
        similarities[best_index]
    )

    if best_score < threshold:
        return None

    return section_names[
        best_index
    ]


# =========================================
# SEMANTIC FALLBACK
# =========================================

def _classify_unstructured_content(
    unclassified_text,
):
    """
    Classify preserved unstructured content.

    Each block is classified individually to avoid
    classifying an entire resume as one section.
    """

    classified = {
        section: []
        for section in SECTION_DESCRIPTIONS
    }

    if not unclassified_text:
        return classified

    blocks = _split_into_blocks(
        unclassified_text
    )

    for block in blocks:

        section = _classify_content(
            block
        )

        if section:

            classified[section].append(
                block
            )

    return classified


# =========================================
# MAIN SECTION EXTRACTION
# =========================================

def extract_resume_sections(file_path):
    """
    Extract and classify resume sections.

    Workflow:

        1. Extract file text.
        2. Parse recognizable headings.
        3. Preserve unclassified content.
        4. Split unclassified content into individual blocks.
        5. Semantically classify individual blocks.
        6. Merge fallback results into section output.

    Returns:
        Dictionary of resume sections.
    """

    text = extract_resume_text(
        file_path
    )

    sections, unclassified_text = (
        _parse_heading_sections(
            text
        )
    )

    fallback_sections = (
        _classify_unstructured_content(
            unclassified_text
        )
    )

    for section, blocks in fallback_sections.items():

        if not blocks:
            continue

        existing = sections.get(
            section,
            "",
        )

        fallback_text = "\n".join(
            blocks
        )

        if existing:

            sections[section] = (
                existing
                + "\n"
                + fallback_text
            )

        else:

            sections[section] = (
                fallback_text
            )

    # Remove empty sections.
    sections = {
        section: content.strip()
        for section, content in sections.items()
        if content and content.strip()
    }

    return sections