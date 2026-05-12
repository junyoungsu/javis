"""
ai_router.py — 선생님 자비스 AI 라우터
=========================================
작업 유형에 따라 Claude / GPT-4o / Gemini 를 자동 선택합니다.

역할 분담:
    Claude  → 수업계획서, 생기부, 가정통신문 등 정밀 한국어 문서 작성
    GPT-4o  → 학생 답안지·그림 이미지 분석, 시각적 채점
    Gemini  → 컴퓨터 제어, 웹 검색, 빠른 판단 등 기존 기능
"""

import json
import sys
import base64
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

# 각 AI가 담당하는 작업 유형
CLAUDE_TASKS = {
    "lesson_plan",    # 수업계획서
    "worksheet",      # 학습지·문제지
    "school_record",  # 생활기록부
    "notice",         # 가정통신문
    "report",         # 보고서·공문서
    "feedback",       # 학생 피드백
    "rubric",         # 평가 기준표
    "long_document",  # 긴 문서 작성
}

GPT_TASKS = {
    "image_analysis",   # 이미지 분석
    "grade_answer",     # 답안지 채점
    "grade_drawing",    # 학생 그림 평가
    "ocr_handwriting",  # 손글씨 인식
    "visual_feedback",  # 시각 자료 피드백
}


# ───────────────────────────────────────────────
# API 키 로드
# ───────────────────────────────────────────────

def _load_keys() -> dict:
    try:
        with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise RuntimeError(
            f"api_keys.json 파일을 찾을 수 없습니다: {API_CONFIG_PATH}"
        )


def get_gemini_key() -> str:
    return _load_keys().get("gemini_api_key", "")


def get_claude_key() -> str:
    key = _load_keys().get("anthropic_api_key", "")
    if not key:
        raise RuntimeError(
            "api_keys.json에 anthropic_api_key가 없습니다.\n"
            "console.anthropic.com 에서 키를 발급받아 추가해주세요."
        )
    return key


def get_openai_key() -> str:
    key = _load_keys().get("openai_api_key", "")
    if not key:
        raise RuntimeError(
            "api_keys.json에 openai_api_key가 없습니다.\n"
            "platform.openai.com/api-keys 에서 키를 발급받아 추가해주세요."
        )
    return key


# ───────────────────────────────────────────────
# Claude 호출
# ───────────────────────────────────────────────

CLAUDE_MODEL = "claude-sonnet-4-5"


def ask_claude(
    prompt: str,
    system: str = "",
    model: str = CLAUDE_MODEL,
    max_tokens: int = 4096,
    temperature: float = 0.7,
) -> str:
    """Claude에게 텍스트를 요청하고 응답 문자열을 반환합니다."""
    try:
        import anthropic
    except ImportError:
        raise RuntimeError("pip install anthropic 을 실행해주세요.")

    client = anthropic.Anthropic(api_key=get_claude_key())
    kwargs = {
        "model":      model,
        "max_tokens": max_tokens,
        "messages":   [{"role": "user", "content": prompt}],
    }
    if system:
        kwargs["system"] = system

    response = client.messages.create(**kwargs)
    return response.content[0].text


def ask_claude_long(prompt: str, system: str = "", max_tokens: int = 8192) -> str:
    """긴 문서 생성용 — max_tokens 8192로 확장."""
    return ask_claude(prompt=prompt, system=system,
                      max_tokens=max_tokens, temperature=0.5)


# ───────────────────────────────────────────────
# GPT-4o 호출
# ───────────────────────────────────────────────

GPT_MODEL       = "gpt-4o"
GPT_VISION_MODEL = "gpt-4o"


def ask_gpt(
    prompt: str,
    system: str = "",
    model: str = GPT_MODEL,
    max_tokens: int = 2048,
    temperature: float = 0.7,
) -> str:
    """
    GPT-4o에게 텍스트를 요청하고 응답 문자열을 반환합니다.

    매개변수:
        prompt      : 사용자 메시지
        system      : 시스템 지시문
        model       : 사용할 GPT 모델 (기본: gpt-4o)
        max_tokens  : 최대 응답 토큰 수
        temperature : 창의성 조절

    반환값:
        GPT의 응답 텍스트 (str)
    """
    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError("pip install openai 을 실행해주세요.")

    client = OpenAI(api_key=get_openai_key())

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    response = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    return response.choices[0].message.content.strip()


def ask_gpt_with_image(
    prompt: str,
    image_path: str,
    system: str = "",
    max_tokens: int = 2048,
) -> str:
    """
    GPT-4o에게 이미지와 텍스트를 함께 전달합니다.
    학생 답안지, 그림, 손글씨 분석에 사용합니다.

    매개변수:
        prompt      : 이미지에 대한 질문 또는 분석 요청
        image_path  : 분석할 이미지 파일 경로
        system      : 시스템 지시문
        max_tokens  : 최대 응답 토큰 수

    반환값:
        GPT-4o의 이미지 분석 결과 텍스트 (str)

    사용 예시:
        result = ask_gpt_with_image(
            prompt="이 학생 답안지를 채점해주세요.",
            image_path="C:/Users/user/Desktop/답안지.jpg"
        )
    """
    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError("pip install openai 을 실행해주세요.")

    # 이미지를 base64로 인코딩
    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"이미지 파일을 찾을 수 없습니다: {image_path}")

    suffix = image_path.suffix.lower()
    mime_map = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".png": "image/png",  ".gif": "image/gif",
        ".webp": "image/webp",
    }
    mime_type = mime_map.get(suffix, "image/jpeg")

    with open(image_path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode("utf-8")

    client = OpenAI(api_key=get_openai_key())

    messages = []
    if system:
        messages.append({"role": "system", "content": system})

    messages.append({
        "role": "user",
        "content": [
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{mime_type};base64,{image_data}",
                    "detail": "high",
                },
            },
            {
                "type": "text",
                "text": prompt,
            },
        ],
    })

    response = client.chat.completions.create(
        model=GPT_VISION_MODEL,
        messages=messages,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content.strip()


def grade_student_answer(
    image_path: str,
    subject: str = "",
    criteria: str = "",
) -> str:
    """
    학생 답안지 이미지를 받아 자동으로 채점합니다.

    매개변수:
        image_path : 답안지 이미지 경로
        subject    : 교과명 (예: 수학, 국어)
        criteria   : 채점 기준 (없으면 GPT가 자동 판단)

    반환값:
        채점 결과 및 피드백 텍스트
    """
    system = f"""당신은 대한민국 초등학교 {subject} 교사입니다.
학생의 답안지를 보고 정확하고 친절하게 채점해주세요.

채점 원칙:
- 정답/오답 여부를 명확히 표시
- 틀린 문제는 왜 틀렸는지 간단히 설명
- 학생이 이해하기 쉬운 피드백 제공
- 한국어로 작성
{f'채점 기준: {criteria}' if criteria else ''}"""

    prompt = "이 학생의 답안지를 채점하고 피드백을 작성해주세요."

    return ask_gpt_with_image(
        prompt=prompt,
        image_path=image_path,
        system=system,
        max_tokens=2048,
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
    """Gemini에게 텍스트를 요청합니다. 기존 actions/*.py와 동일한 방식."""
    try:
        import google.generativeai as genai
    except ImportError:
        raise RuntimeError("pip install google-generativeai 를 실행해주세요.")

    genai.configure(api_key=get_gemini_key())
    if system:
        model_obj = genai.GenerativeModel(
            model_name=model, system_instruction=system)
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
    image_path: str = "",
) -> tuple[str, str]:
    """
    task_type에 따라 Claude / GPT-4o / Gemini 중 최적의 AI를 자동 선택합니다.

    매개변수:
        prompt      : 요청 내용
        task_type   : 작업 유형 (CLAUDE_TASKS 또는 GPT_TASKS 참고)
        system      : 시스템 지시문
        long        : True면 긴 문서 모드 (Claude만 해당)
        image_path  : 이미지 경로 (GPT 비전 사용 시)

    반환값:
        (응답 텍스트, 사용된 AI 이름) 튜플
        예: ("채점 결과...", "GPT-4o")
    """
    # ── GPT-4o 선택 (이미지 분석 작업)
    if task_type in GPT_TASKS or image_path:
        try:
            get_openai_key()
            print(f"[AI Router] 🟡 GPT-4o 선택 (task: {task_type})")
            if image_path:
                result = ask_gpt_with_image(
                    prompt=prompt, image_path=image_path, system=system)
            else:
                result = ask_gpt(prompt=prompt, system=system)
            return result, "GPT-4o"
        except RuntimeError:
            print("[AI Router] ⚠️  GPT 키 없음 → Gemini로 대체합니다.")

    # ── Claude 선택 (문서 작성 작업)
    if task_type in CLAUDE_TASKS:
        try:
            get_claude_key()
            print(f"[AI Router] 🟣 Claude 선택 (task: {task_type})")
            if long:
                result = ask_claude_long(prompt=prompt, system=system)
            else:
                result = ask_claude(prompt=prompt, system=system)
            return result, "Claude"
        except RuntimeError:
            print("[AI Router] ⚠️  Claude 키 없음 → Gemini로 대체합니다.")

    # ── Gemini 선택 (기본)
    print(f"[AI Router] 🟢 Gemini 선택 (task: {task_type or 'default'})")
    result = ask_gemini(prompt=prompt, system=system)
    return result, "Gemini"


# ───────────────────────────────────────────────
# 연결 테스트
# ───────────────────────────────────────────────

def test_claude_connection() -> dict:
    """Claude API 연결 상태를 테스트합니다."""
    try:
        response = ask_claude(
            prompt="안녕하세요. 한 문장으로만 자기소개해주세요.",
            max_tokens=100,
        )
        return {"ok": True, "model": CLAUDE_MODEL, "message": response.strip()}
    except RuntimeError as e:
        return {"ok": False, "model": CLAUDE_MODEL, "message": str(e)}
    except Exception as e:
        return {"ok": False, "model": CLAUDE_MODEL, "message": f"API 오류: {e}"}


def test_gpt_connection() -> dict:
    """GPT-4o API 연결 상태를 테스트합니다."""
    try:
        response = ask_gpt(
            prompt="안녕하세요. 한 문장으로만 자기소개해주세요.",
            max_tokens=100,
        )
        return {"ok": True, "model": GPT_MODEL, "message": response.strip()}
    except RuntimeError as e:
        return {"ok": False, "model": GPT_MODEL, "message": str(e)}
    except Exception as e:
        return {"ok": False, "model": GPT_MODEL, "message": f"API 오류: {e}"}


def test_all_connections() -> dict:
    """Gemini, Claude, GPT-4o 연결 상태를 모두 확인합니다."""
    results = {}

    # Gemini 테스트
    try:
        ask_gemini("Say OK only.", model="gemini-2.5-flash-lite")
        results["gemini"] = {"ok": True, "message": "연결 성공"}
    except Exception as e:
        results["gemini"] = {"ok": False, "message": str(e)}

    # Claude 테스트
    results["claude"] = test_claude_connection()

    # GPT-4o 테스트
    results["gpt4o"] = test_gpt_connection()

    return results