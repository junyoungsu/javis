import json
import os
import sys
from datetime import datetime
from pathlib import Path


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _save_dir() -> Path:
    d = _base_dir() / "data" / "notices"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _today() -> str:
    return datetime.now().strftime("%Y년 %m월 %d일")


def _today_file() -> str:
    return datetime.now().strftime("%Y%m%d")


def _korean_weekday() -> str:
    days = ["월", "화", "수", "목", "금", "토", "일"]
    return days[datetime.now().weekday()] + "요일"


def notice_writer(parameters: dict, player=None) -> str:
    action = parameters.get("action", "create").lower()

    if action == "create":
        content    = parameters.get("content", "").strip()
        homework   = parameters.get("homework", "").strip()
        prep       = parameters.get("prep", "").strip()
        notice     = parameters.get("notice", "").strip()
        class_name = parameters.get("class_name", "").strip()
        teacher    = parameters.get("teacher", "").strip()
        date_str   = parameters.get("date", _today())

        if not any([content, homework, prep, notice]):
            return "알림장 내용을 알려주세요. 예: '숙제는 수학 3페이지, 준비물은 색연필'"

        weekday = _korean_weekday()

        lines = []
        lines.append("=" * 40)
        lines.append("         알  림  장")
        lines.append("=" * 40)
        lines.append(f"  날짜: {date_str} ({weekday})")
        if class_name:
            lines.append(f"  학급: {class_name}")
        if teacher:
            lines.append(f"  담임: {teacher} 선생님")
        lines.append("-" * 40)

        if homework:
            lines.append("\n[숙제]")
            for item in homework.split(","):
                item = item.strip()
                if item:
                    lines.append(f"  - {item}")

        if prep:
            lines.append("\n[준비물]")
            for item in prep.split(","):
                item = item.strip()
                if item:
                    lines.append(f"  - {item}")

        if notice:
            lines.append("\n[알림사항]")
            for item in notice.split(","):
                item = item.strip()
                if item:
                    lines.append(f"  - {item}")

        if content:
            lines.append("\n[기타]")
            lines.append(f"  {content}")

        lines.append("\n" + "-" * 40)
        lines.append("  학부모 확인 서명: ________________")
        lines.append("=" * 40)

        text_content = "\n".join(lines)

        filename = f"알림장_{_today_file()}.txt"
        save_path = _save_dir() / filename
        save_path.write_text(text_content, encoding="utf-8")

        docx_result = ""
        try:
            from docx import Document
            from docx.shared import Pt, Cm
            from docx.enum.text import WD_ALIGN_PARAGRAPH

            doc = Document()
            section = doc.sections[0]
            section.top_margin    = Cm(2)
            section.bottom_margin = Cm(2)
            section.left_margin   = Cm(2.5)
            section.right_margin  = Cm(2.5)

            title = doc.add_heading("알 림 장", 0)
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER

            info = doc.add_paragraph()
            info.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = info.add_run(f"{date_str} ({weekday})")
            run.font.size = Pt(12)
            if class_name:
                info.add_run(f"  |  {class_name}")
            if teacher:
                info.add_run(f"  |  담임: {teacher} 선생님")

            doc.add_paragraph("-" * 30)

            if homework:
                doc.add_heading("숙제", level=2)
                for item in homework.split(","):
                    item = item.strip()
                    if item:
                        p = doc.add_paragraph(style="List Bullet")
                        p.add_run(item)

            if prep:
                doc.add_heading("준비물", level=2)
                for item in prep.split(","):
                    item = item.strip()
                    if item:
                        p = doc.add_paragraph(style="List Bullet")
                        p.add_run(item)

            if notice:
                doc.add_heading("알림사항", level=2)
                for item in notice.split(","):
                    item = item.strip()
                    if item:
                        p = doc.add_paragraph(style="List Bullet")
                        p.add_run(item)

            if content:
                doc.add_heading("기타", level=2)
                doc.add_paragraph(content)

            doc.add_paragraph("-" * 30)
            sign = doc.add_paragraph("학부모 확인 서명: ________________")
            sign.alignment = WD_ALIGN_PARAGRAPH.RIGHT

            docx_path = _save_dir() / f"알림장_{_today_file()}.docx"
            doc.save(str(docx_path))
            docx_result = f"\n워드 파일도 저장됐습니다: {docx_path}"

        except ImportError:
            docx_result = ""
        except Exception as e:
            docx_result = f"\n(워드 저장 실패: {e})"

        return (
            f"알림장을 작성했습니다!\n"
            f"저장 위치: {save_path}"
            f"{docx_result}\n\n"
            f"{text_content}"
        )

    elif action == "get_latest":
        files = sorted(_save_dir().glob("알림장_*.txt"), reverse=True)
        if not files:
            return "저장된 알림장이 없습니다."
        return files[0].read_text(encoding="utf-8")

    elif action == "open":
        files = sorted(_save_dir().glob("알림장_*.txt"), reverse=True)
        if not files:
            return "저장된 알림장이 없습니다."
        try:
            os.startfile(str(files[0]))
            return f"알림장 파일을 열었습니다: {files[0].name}"
        except Exception as e:
            return f"파일 열기 실패: {e}"

    elif action == "open_folder":
        try:
            os.startfile(str(_save_dir()))
            return f"알림장 폴더를 열었습니다."
        except Exception as e:
            return f"폴더 열기 실패: {e}"

    else:
        return "사용법: '오늘 알림장 써줘. 숙제는 수학 3페이지, 준비물은 색연필'"