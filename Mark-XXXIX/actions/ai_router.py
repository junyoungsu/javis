"""
ai_router.py — 선생님 자비스 AI 라우터
=========================================
작업 유형에 따라 Claude(Anthropic) 또는 Gemini(Google)를 자동 선택합니다.

사용 방법:
    from config.ai_router import ask_claude, ask_gemini, ask_best

역할 분담:
    Claude  → 수업계획서, 생기부, 가정통신문 등 정밀 한국어 문서 작성
    Gemini  → 컴퓨터 제어, 웹 검색, 빠른 판단 등 기존 기능
"""

import json
import sys
from pathlib import Path


# ───────────────────────────────────────────────
# 경로 설정
# ───────────────────────────────────────────────

def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR        = get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

# Claude가 담당하는 작업 키워드 목록
CLAUDE_TASKS = {
    "lesson_plan",       # 수업계획서
    "worksheet",         # 학습지·문제지
    "school_record",     # 생활기록부
    "notice",            # 가정통신문
    "report",            # 보고서·공문서
    "feedback",          # 학생 피드백
    "rubric",            # 평가 기준표
    "long_document",     # 긴 문서 작성
}


# ───────────────────────────────────────────────
# API 키 로드
# ───────────────────────────────────────────────

def _load_keys() -> dict:
    """api_keys.json에서 전체 키 딕셔너리를 반환합니다."""
    try:
        with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise RuntimeError(
            f"api_keys.json 파일을 찾을 수 없습니다: {API_CONFIG_PATH}\n"
            "파일에 gemini_api_key와 anthropic_api_key를 추가해주세요."
        )


def get_gemini_key() -> str:
    return _load_keys().get("gemini_api_key", "")


def get_claude_key() -> str:
    key = _load_keys().get("anthropic_api_key", "")
    if not key:
        raise RuntimeError(
            "api_keys.json에 anthropic_api_key가 없습니다.\n"
            "Anthropic 콘솔(console.anthropic.com)에서 키를 발급받아 추가해주세요."
        )
    return key


# ───────────────────────────────────────────────
# Claude 호출
# ───────────────────────────────────────────────

CLAUDE_MODEL = "claude-sonnet-4-5"   # 문서 작업용 메인 모델


def ask_claude(
    prompt: str,
    system: str = "",
    model: str = CLAUDE_MODEL,
    max_tokens: int = 4096,
    temperature: float = 0.7,
) -> str:
    """
    Claude에게 텍스트를 요청하고 응답 문자열을 반환합니다.

    매개변수:
        prompt      : 사용자 메시지
        system      : 시스템 지시문 (역할·형식 지정)
        model       : 사용할 Claude 모델
        max_tokens  : 최대 응답 토큰 수
        temperature : 창의성 조절 (0=정확, 1=창의적)

    반환값:
        Claude의 응답 텍스트 (str)

    예외:
        RuntimeError  : API 키 없음
        Exception     : API 호출 실패
    """
    try:
        import anthropic
    except ImportError:
        raise RuntimeError(
            "anthropic 패키지가 설치되지 않았습니다.\n"
            "터미널에서 'pip install anthropic' 을 실행해주세요."
        )

    client = anthropic.Anthropic(api_key=get_claude_key())

    messages = [{"role": "user", "content": prompt}]

    kwargs = {
        "model":      model,
        "max_tokens": max_tokens,
        "messages":   messages,
    }
    if system:
        kwargs["system"] = system

    response = client.messages.create(**kwargs)
    return response.content[0].text


def ask_claude_long(
    prompt: str,
    system: str = "",
    max_tokens: int = 8192,
) -> str:
    """
    긴 문서(생기부, 수업계획서 전체 등) 생성용 확장 호출.
    max_tokens를 8192로 늘려서 중간에 잘리지 않게 합니다.
    """
    return ask_claude(
        prompt=prompt,
        system=system,
        max_tokens=max_tokens,
        temperature=0.5,   # 문서는 일관성이 중요하므로 낮게 설정
    )


# ───────────────────────────────────────────────
# Gemini 호출 (기존 코드와 동일한 방식 유지)
# ───────────────────────────────────────────────

GEMINI_MODEL = "gemini-2.5-flash"


def ask_gemini(
    prompt: str,
    system: str = "",
    model: str = GEMINI_MODEL,
) -> str:
    """
    Gemini에게 텍스트를 요청하고 응답 문자열을 반환합니다.
    기존 actions/*.py 파일과 동일한 방식으로 동작합니다.
    """
    try:
        import google.generativeai as genai
    except ImportError:
        raise RuntimeError(
            "google-generativeai 패키지가 설치되지 않았습니다.\n"
            "'pip install google-generativeai' 를 실행해주세요."
        )

    genai.configure(api_key=get_gemini_key())

    if system:
        model_obj = genai.GenerativeModel(
            model_name=model,
            system_instruction=system,
        )
    else:
        model_obj = genai.GenerativeModel(model_name=model)

    response = model_obj.generate_content(prompt)
    return response.text.strip()


# ───────────────────────────────────────────────
# 스마트 라우터 — 작업 유형에 따라 자동 선택
# ───────────────────────────────────────────────

def ask_best(
    prompt: str,
    task_type: str = "",
    system: str = "",
    long: bool = False,
) -> tuple[str, str]:
    """
    task_type에 따라 Claude 또는 Gemini 중 최적의 AI를 자동으로 선택합니다.

    매개변수:
        prompt    : 요청 내용
        task_type : 작업 유형 (CLAUDE_TASKS 참고)
        system    : 시스템 지시문
        long      : True면 긴 문서 모드 (Claude만 해당)

    반환값:
        (응답 텍스트, 사용된 AI 이름) 튜플
        예: ("수업계획서 내용...", "Claude")
    """
    use_claude = task_type in CLAUDE_TASKS

    # Claude API 키가 없으면 Gemini로 폴백
    if use_claude:
        try:
            get_claude_key()
        except RuntimeError:
            print("[AI Router] ⚠️  Claude 키 없음 → Gemini로 대체합니다.")
            use_claude = False

    if use_claude:
        print(f"[AI Router] 🟣 Claude 선택 (task: {task_type})")
        if long:
            result = ask_claude_long(prompt=prompt, system=system)
        else:
            result = ask_claude(prompt=prompt, system=system)
        return result, "Claude"
    else:
        print(f"[AI Router] 🟢 Gemini 선택 (task: {task_type or 'default'})")
        result = ask_gemini(prompt=prompt, system=system)
        return result, "Gemini"


# ───────────────────────────────────────────────
# 연결 테스트
# ───────────────────────────────────────────────

def test_claude_connection() -> dict:
    """
    Claude API 연결 상태를 테스트합니다.
    자비스 시작 시 또는 설정 화면에서 호출할 수 있습니다.

    반환값:
        {"ok": True/False, "model": ..., "message": ...}
    """
    try:
        key = get_claude_key()
        masked = key[:8] + "..." + key[-4:]

        response = ask_claude(
            prompt="안녕하세요. 한 문장으로만 자기소개해주세요.",
            max_tokens=100,
        )

        return {
            "ok":      True,
            "model":   CLAUDE_MODEL,
            "key":     masked,
            "message": response.strip(),
        }
    except RuntimeError as e:
        return {"ok": False, "model": CLAUDE_MODEL, "message": str(e)}
    except Exception as e:
        return {"ok": False, "model": CLAUDE_MODEL, "message": f"API 오류: {e}"}


def test_all_connections() -> dict:
    """Gemini와 Claude 연결 상태를 모두 확인합니다."""
    results = {}

    # Gemini 테스트
    try:
        ask_gemini("Say 'OK' only.", model="gemini-2.5-flash-lite")
        results["gemini"] = {"ok": True, "message": "연결 성공"}
    except Exception as e:
        results["gemini"] = {"ok": False, "message": str(e)}

    # Claude 테스트
    results["claude"] = test_claude_connection()

    return results