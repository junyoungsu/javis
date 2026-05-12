"""
lesson_planner.py — 선생님 자비스 수업계획서 자동 생성
=========================================================
Claude API를 사용해 성취기준에 맞는 수업계획서를 자동으로 작성합니다.

지원 명령 예시:
    "3학년 수학 분수 단원 수업계획서 만들어줘"
    "5학년 과학 태양계 수업 2차시로 계획해줘"
    "국어 글쓰기 수업계획서 작성해줘"
"""

import sys
import json
import re
from pathlib import Path
from datetime import datetime


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = get_base_dir()


# ───────────────────────────────────────────────
# 시스템 프롬프트 — Claude에게 역할 부여
# ───────────────────────────────────────────────

LESSON_SYSTEM_PROMPT = """당신은 대한민국 초등학교 수업 전문가입니다.
2022 개정 교육과정을 완벽히 이해하고 있으며,
교사가 바로 사용할 수 있는 수준의 수업계획서를 작성합니다.

작성 원칙:
- 실제 교실에서 바로 사용 가능한 구체적인 내용 포함
- 학생 활동 중심으로 구성
- 핵심역량과 연계한 성취기준 명시
- 평가 방법까지 포함한 완성도 높은 계획서
- 한국어로만 작성
"""


# ───────────────────────────────────────────────
# 핵심 함수
# ───────────────────────────────────────────────

def lesson_planner(parameters: dict, player=None, speak=None) -> str:
    """
    수업계획서를 자동으로 생성하고 Word/텍스트 파일로 저장합니다.

    parameters 예시:
        {
            "grade":    "3학년",
            "subject":  "수학",
            "topic":    "분수의 개념",
            "periods":  2,          # 차시 수 (기본값: 1)
            "goal":     "분수를 이해하고 생활 속 예시를 찾을 수 있다",  # 선택
        }
    """
    if player:
        player.write_log("📝 수업계획서 생성 중... (Claude AI 작성 중)")

    grade   = parameters.get("grade",   "학년 미지정")
    subject = parameters.get("subject", "교과 미지정")
    topic   = parameters.get("topic",   "주제 미지정")
    periods = parameters.get("periods", 1)
    goal    = parameters.get("goal",    "")

    # ── Claude에게 보낼 프롬프트 구성
    prompt = _build_lesson_prompt(
        grade=grade, subject=subject,
        topic=topic, periods=periods, goal=goal,
    )

    # ── Claude 호출
    try:
        from config.ai_router import ask_claude_long
        print("[LessonPlanner] 🟣 Claude로 수업계획서 생성 중...")
        content = ask_claude_long(prompt=prompt, system=LESSON_SYSTEM_PROMPT)
        ai_used = "Claude"
    except Exception as e:
        print(f"[LessonPlanner] ⚠️  Claude 실패 ({e}) → Gemini로 대체")
        from config.ai_router import ask_gemini
        content = ask_gemini(prompt=prompt, system=LESSON_SYSTEM_PROMPT)
        ai_used = "Gemini"

    # ── 파일 저장
    save_path = _save_lesson_plan(
        content=content,
        grade=grade, subject=subject, topic=topic,
    )

    result = (
        f"{grade} {subject} [{topic}] {periods}차시 수업계획서가 완성됐습니다. "
        f"({ai_used} 작성) "
        f"바탕화면에 저장했습니다: {save_path.name}"
    )

    if player:
        player.write_log(f"✅ 수업계획서 저장: {save_path}")
    if speak:
        speak(result)

    return result


# ───────────────────────────────────────────────
# 프롬프트 빌더
# ───────────────────────────────────────────────

def _build_lesson_prompt(
    grade: str, subject: str, topic: str,
    periods: int, goal: str,
) -> str:
    goal_line = f"\n학습 목표 힌트: {goal}" if goal else ""

    return f"""아래 조건에 맞는 초등학교 수업계획서를 작성해주세요.

【수업 정보】
- 학년: {grade}
- 교과: {subject}
- 단원/주제: {topic}
- 차시: {periods}차시{goal_line}

【수업계획서 형식 — 아래 항목을 모두 포함해주세요】

# {grade} {subject} 수업계획서
## 단원명: {topic}

### 1. 수업 개요
| 항목 | 내용 |
|------|------|
| 학년/학기 | |
| 교과 | |
| 단원 | |
| 차시 | {periods}차시 |
| 학습 주제 | |
| 핵심 역량 | |

### 2. 성취기준
(2022 개정 교육과정 기준으로 해당 성취기준 코드와 내용 명시)

### 3. 학습 목표
- 지식·이해:
- 과정·기능:
- 가치·태도:

### 4. 차시별 교수·학습 계획
{"(각 차시별로 아래 구조 반복)" if periods > 1 else ""}

#### {periods}차시 수업 흐름 (총 40분)

| 단계 | 시간 | 교사 활동 | 학생 활동 | 자료·유의점 |
|------|------|-----------|-----------|-------------|
| 도입 | 5분 | | | |
| 전개 | 30분 | | | |
| 정리 | 5분 | | | |

### 5. 평가 계획
| 평가 요소 | 평가 방법 | 평가 시기 |
|-----------|-----------|-----------|
| | | |

### 6. 수업 자료 및 준비물

### 7. 참고 사항 / 교사 메모

---
작성일: {datetime.now().strftime("%Y년 %m월 %d일")}
작성: 선생님 자비스 (Claude AI 보조)
"""


# ───────────────────────────────────────────────
# 파일 저장
# ───────────────────────────────────────────────

def _save_lesson_plan(
    content: str,
    grade: str, subject: str, topic: str,
) -> Path:
    """수업계획서를 바탕화면에 텍스트 파일로 저장합니다."""

    desktop = _get_desktop()
    save_dir = desktop / "선생님자비스" / "수업계획서"
    save_dir.mkdir(parents=True, exist_ok=True)

    date_str  = datetime.now().strftime("%Y%m%d")
    safe_topic = re.sub(r'[\\/:*?"<>|]', "_", topic)
    filename  = f"수업계획서_{grade}_{subject}_{safe_topic}_{date_str}.txt"
    save_path = save_dir / filename

    save_path.write_text(content, encoding="utf-8-sig")  # BOM 포함 → 메모장 호환

    # Word 파일로도 시도 (python-docx가 설치된 경우)
    try:
        docx_path = _save_as_docx(content, save_dir, filename.replace(".txt", ".docx"))
        print(f"[LessonPlanner] 📄 Word 파일도 저장: {docx_path.name}")
    except Exception:
        pass  # docx 저장 실패해도 txt 파일은 정상 저장됨

    return save_path


def _save_as_docx(content: str, save_dir: Path, filename: str) -> Path:
    """python-docx로 Word 파일 저장 (선택적)"""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # 기본 스타일 설정
    style = doc.styles["Normal"]
    style.font.name = "맑은 고딕"
    style.font.size = Pt(10)

    # 내용을 줄 단위로 파싱해서 추가
    for line in content.split("\n"):
        line = line.rstrip()
        if line.startswith("# "):
            p = doc.add_heading(line[2:], level=1)
        elif line.startswith("## "):
            p = doc.add_heading(line[3:], level=2)
        elif line.startswith("### "):
            p = doc.add_heading(line[4:], level=3)
        elif line.startswith("#### "):
            p = doc.add_heading(line[5:], level=4)
        elif line.startswith("---"):
            doc.add_paragraph("─" * 40)
        else:
            doc.add_paragraph(line)

    save_path = save_dir / filename
    doc.save(str(save_path))
    return save_path


def _get_desktop() -> Path:
    """OS에 관계없이 바탕화면 경로를 반환합니다."""
    desktop = Path.home() / "Desktop"
    if desktop.exists():
        return desktop

    # Windows 레지스트리에서 바탕화면 경로 조회
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders"
        )
        path = winreg.QueryValueEx(key, "Desktop")[0]
        return Path(path)
    except Exception:
        return Path.home() / "Desktop"