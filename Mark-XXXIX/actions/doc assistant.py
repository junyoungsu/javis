"""
doc_assistant.py — 선생님 자비스 수업 자료 AI 분석
====================================================
수업 자료(PDF, 한글, Word 등)를 업로드하면
Claude가 내용을 분석하고 질문에 답해줍니다.

NotebookLM과 같은 역할:
    - 교과서·지도서 요약
    - 자료 기반 수업 질문 답변
    - 퀴즈·학습지 자동 생성
    - 핵심 개념 정리

지원 명령 예시:
    "이 PDF 요약해줘"
    "이 자료로 퀴즈 5문제 만들어줘"
    "이 내용 3학년 수준으로 설명해줘"
    "이 자료에서 핵심 개념만 뽑아줘"
"""

import sys
import re
from pathlib import Path
from datetime import datetime


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = get_base_dir()

DOC_SYSTEM_PROMPT = """당신은 초등학교 선생님을 돕는 수업 자료 분석 전문가입니다.
업로드된 문서를 바탕으로 선생님이 요청하는 작업을 수행합니다.

원칙:
- 항상 문서 내용에 근거해서 답변
- 초등학교 수준에 맞는 언어 사용
- 선생님이 바로 수업에 활용할 수 있는 형태로 제공
- 한국어로 작성
"""


def doc_assistant(parameters: dict, player=None, speak=None) -> str:
    """
    업로드된 문서를 Claude로 분석합니다.

    parameters 예시:
        {
            "file_path": "C:/Users/user/Desktop/교과서.pdf",
            "action":    "summarize",   # summarize / quiz / explain / extract / qa
            "question":  "3단원 핵심이 뭐야?",  # action=qa일 때 사용
            "grade":     "3학년",        # 설명 수준 조정
        }

    action 종류:
        summarize — 문서 전체 요약
        quiz      — 퀴즈 문제 생성
        explain   — 쉬운 말로 설명
        extract   — 핵심 개념·단어 추출
        qa        — 문서 기반 질문 답변
    """
    if player:
        player.write_log("📄 수업 자료 분석 중... (Claude AI)")

    file_path = parameters.get("file_path", "")
    action    = parameters.get("action", "summarize")
    question  = parameters.get("question", "")
    grade     = parameters.get("grade", "초등학교")

    # 파일 경로가 없으면 안내
    if not file_path:
        return "분석할 파일을 먼저 자비스 화면에 올려주세요."

    # 파일 텍스트 추출
    text = _extract_text(file_path)
    if not text:
        return f"파일에서 텍스트를 읽을 수 없습니다. (지원: PDF, TXT, DOCX)"

    # 텍스트 길이 제한 (Claude 컨텍스트 고려)
    if len(text) > 12000:
        text = text[:12000] + "\n\n[이하 내용 생략 — 문서가 길어 앞부분만 분석합니다]"

    # 작업별 프롬프트 구성
    prompt = _build_prompt(
        text=text, action=action,
        question=question, grade=grade,
        filename=Path(file_path).name,
    )

    # Claude 호출
    try:
        from config.ai_router import ask_claude
        print("[DocAssistant] 🟣 Claude로 문서 분석 중...")
        result = ask_claude(
            prompt=prompt,
            system=DOC_SYSTEM_PROMPT,
            max_tokens=4096,
        )
        ai_used = "Claude"
    except Exception as e:
        print(f"[DocAssistant] ⚠️ Claude 실패 ({e}) → Gemini로 대체")
        from config.ai_router import ask_gemini
        result = ask_gemini(prompt=prompt, system=DOC_SYSTEM_PROMPT)
        ai_used = "Gemini"

    # 결과 파일 저장 (docx 우선, 없으면 txt)
    fmt = parameters.get("format", "auto")
    save_path = _save_result(
        result=result, action=action,
        filename=Path(file_path).stem,
        fmt=fmt,
    )

    summary = f"분석 완료! ({ai_used}) {save_path.name}에 저장했습니다."

    if player:
        player.write_log(f"✅ 문서 분석 저장: {save_path}")
    if speak:
        speak(summary)

    return summary


def _build_prompt(
    text: str, action: str,
    question: str, grade: str,
    filename: str,
) -> str:
    """작업 유형별 프롬프트를 구성합니다."""

    base = f"다음은 '{filename}' 문서의 내용입니다:\n\n{text}\n\n"

    if action == "summarize":
        return base + f"""위 문서를 {grade} 선생님이 수업 준비에 활용할 수 있도록 요약해주세요.

요약 형식:
1. 문서 개요 (2~3문장)
2. 핵심 내용 (5~7개 항목)
3. 수업 활용 포인트 (3개)"""

    elif action == "quiz":
        return base + f"""{grade} 수준에 맞는 퀴즈 문제 10개를 만들어주세요.

형식:
- 객관식 5개 (4지선다)
- 단답형 3개
- 서술형 2개

각 문제 아래에 정답과 해설을 함께 작성해주세요."""

    elif action == "explain":
        return base + f"""위 내용을 {grade} 학생들이 이해하기 쉽게 설명해주세요.

- 어려운 단어는 쉬운 말로 바꿔주세요
- 실생활 예시를 들어주세요
- 핵심 개념을 3가지로 정리해주세요"""

    elif action == "extract":
        return base + """위 문서에서 다음을 추출해주세요:

1. 핵심 개념어 목록 (단어 + 간단한 설명)
2. 중요 문장 5개
3. 학생들이 반드시 알아야 할 내용 3가지"""

    elif action == "qa":
        q = question or "이 문서의 핵심 내용이 무엇인가요?"
        return base + f"""위 문서를 바탕으로 다음 질문에 답해주세요:

질문: {q}

- 문서 내용에 근거해서 답변해주세요
- 문서에 없는 내용은 "문서에 없는 내용입니다"라고 말해주세요"""

    else:
        return base + "위 문서의 주요 내용을 정리해주세요."


def _extract_text(file_path: str) -> str:
    """파일에서 텍스트를 추출합니다. PDF, TXT, DOCX 지원."""
    path = Path(file_path)
    if not path.exists():
        return ""

    ext = path.suffix.lower()

    # TXT / MD
    if ext in (".txt", ".md"):
        try:
            return path.read_text(encoding="utf-8")
        except Exception:
            try:
                return path.read_text(encoding="cp949")
            except Exception:
                return ""

    # PDF
    elif ext == ".pdf":
        return _extract_pdf(path)

    # DOCX
    elif ext in (".docx", ".doc"):
        return _extract_docx(path)

    # HWP (한글) - 텍스트만 추출
    elif ext == ".hwp":
        return _extract_hwp(path)

    return ""


def _extract_pdf(path: Path) -> str:
    try:
        import pdfplumber
        text = ""
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text += (page.extract_text() or "") + "\n"
        return text
    except ImportError:
        pass
    try:
        import PyPDF2
        text = ""
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text += page.extract_text() + "\n"
        return text
    except Exception:
        return ""


def _extract_docx(path: Path) -> str:
    try:
        from docx import Document
        doc = Document(str(path))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception:
        return ""


def _extract_hwp(path: Path) -> str:
    """HWP 파일에서 텍스트 추출 (olefile 사용)."""
    try:
        import olefile
        import zlib

        with olefile.OleFileIO(str(path)) as ole:
            if ole.exists("BodyText/Section0"):
                data = ole.openstream("BodyText/Section0").read()
                try:
                    text = zlib.decompress(data, -15).decode("utf-16")
                    # 제어문자 제거
                    text = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", text)
                    return text
                except Exception:
                    return data.decode("utf-16", errors="ignore")
    except Exception:
        pass
    return ""


def _save_result(
    result: str, action: str, filename: str,
    fmt: str = "auto",
) -> Path:
    """
    분석 결과를 바탕화면 폴더에 저장합니다.

    fmt 옵션:
        auto  — docx 가능하면 docx, 아니면 txt (기본)
        docx  — Word 문서로 저장
        txt   — 텍스트 파일로 저장
        hwp   — (미지원, txt로 대체)
    """
    desktop = _get_desktop()
    save_dir = desktop / "선생님자비스" / "문서분석"
    save_dir.mkdir(parents=True, exist_ok=True)

    action_names = {
        "summarize": "요약",
        "quiz":      "퀴즈",
        "explain":   "설명",
        "extract":   "핵심개념",
        "qa":        "질답",
    }
    action_label = action_names.get(action, action)
    date_str  = datetime.now().strftime("%Y%m%d_%H%M")
    safe_name = re.sub(r'[\\/:*?"<>|]', "_", filename)
    base_name = f"{safe_name}_{action_label}_{date_str}"

    # docx 저장 시도
    if fmt in ("auto", "docx"):
        docx_path = _try_save_docx(result, save_dir, base_name, action_label)
        if docx_path:
            return docx_path

    # txt 저장 (기본 폴백)
    txt_path = save_dir / f"{base_name}.txt"
    txt_path.write_text(result, encoding="utf-8-sig")
    return txt_path


def _try_save_docx(
    result: str, save_dir: Path,
    base_name: str, title: str,
) -> Path | None:
    """python-docx로 Word 파일 저장. 실패 시 None 반환."""
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = Document()

        # 기본 폰트 설정
        style = doc.styles["Normal"]
        style.font.name = "맑은 고딕"
        style.font.size = Pt(10)

        # 제목
        heading = doc.add_heading(title, level=1)
        heading.runs[0].font.color.rgb = RGBColor(0x1D, 0x9E, 0x75)

        # 내용 파싱 — 마크다운 헤더 → Word 스타일
        for line in result.split("\n"):
            line = line.rstrip()
            if line.startswith("### "):
                doc.add_heading(line[4:], level=3)
            elif line.startswith("## "):
                doc.add_heading(line[3:], level=2)
            elif line.startswith("# "):
                doc.add_heading(line[2:], level=1)
            elif line.startswith("---"):
                doc.add_paragraph("─" * 40)
            elif line.startswith("- ") or line.startswith("* "):
                p = doc.add_paragraph(style="List Bullet")
                p.add_run(line[2:])
            elif line.strip() == "":
                doc.add_paragraph("")
            else:
                # **굵은글씨** 처리
                p = doc.add_paragraph()
                parts = re.split(r"(\*\*.*?\*\*)", line)
                for part in parts:
                    if part.startswith("**") and part.endswith("**"):
                        run = p.add_run(part[2:-2])
                        run.bold = True
                    else:
                        p.add_run(part)

        save_path = save_dir / f"{base_name}.docx"
        doc.save(str(save_path))
        return save_path

    except Exception as e:
        print(f"[DocAssistant] docx 저장 실패 ({e}) → txt로 저장")
        return None


def _get_desktop() -> Path:
    desktop = Path.home() / "Desktop"
    if desktop.exists():
        return desktop
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders"
        )
        return Path(winreg.QueryValueEx(key, "Desktop")[0])
    except Exception:
        return Path.home() / "Desktop"