# ruff: noqa: E501  (CJK strings)
"""Fixed interviewer phrases per language. Templated (not LLM) on purpose: zero latency
and zero tokens for the parts of the conversation that never change."""

PHRASES: dict[str, dict[str, str]] = {
    "vi": {
        "co_intro": "Cùng tham gia phỏng vấn với tôi hôm nay có {name}, {title}.",
        "hello": "Xin chào, cảm ơn bạn đã tham gia buổi phỏng vấn hôm nay.",
        "intro": "Tôi là {name}, {title}.",
        "probe": "Bạn có thể giải thích sâu hơn không — vì sao chọn cách đó, và có phương án nào khác?",
        "greeting": "Buổi phỏng vấn "
        "gồm {n} câu hỏi, khoảng {minutes} phút. Bạn cứ trả lời tự nhiên nhé. "
        "Chúng ta bắt đầu.",
        "next": "Câu hỏi tiếp theo.",
        "interpret": "Xin hãy dịch đoạn sau sang {target}:",
        "closing": "Buổi phỏng vấn đến đây là kết thúc. Cảm ơn bạn! Kết quả và nhận xét sẽ "
        "có trong vài phút.",
    },
    "en": {
        "co_intro": "Joining me today is {name}, {title}.",
        "hello": "Hello, and thanks for joining today.",
        "intro": "I'm {name}, {title}.",
        "probe": "Can you go one level deeper — why that approach, and what alternatives did you consider?",
        "greeting": "We have {n} questions, about "
        "{minutes} minutes. Just answer naturally. Let's begin.",
        "next": "Next question.",
        "interpret": "Please interpret the following into {target}:",
        "closing": "That's the end of the interview. Thank you! Your results and feedback "
        "will be ready in a few minutes.",
    },
    "ja": {
        "co_intro": "本日は{title}の{name}も同席します。",
        "hello": "本日は面接にご参加いただきありがとうございます。",
        "intro": "{title}の{name}と申します。",
        "probe": "もう少し詳しく教えていただけますか。なぜその方法を選び、他にどんな選択肢を検討しましたか。",
        "greeting": "質問は{n}問、約{minutes}分です。"
        "リラックスしてお答えください。それでは始めます。",
        "next": "次の質問です。",
        "interpret": "次の内容を{target}に通訳してください。",
        "closing": "以上で面接を終了します。ありがとうございました。結果とフィードバックは数分後に"
        "ご確認いただけます。",
    },
    "zh": {
        "co_intro": "今天和我一起参加面试的还有{title}{name}。",
        "hello": "您好，感谢您参加今天的面试。",
        "intro": "我是{title}{name}。",
        "probe": "能再深入讲讲吗？为什么选择这种方法，还考虑过哪些其他方案？",
        "greeting": "共有{n}个问题，大约{minutes}分钟。请自然作答。我们开始吧。",
        "next": "下一个问题。",
        "interpret": "请将以下内容翻译成{target}：",
        "closing": "面试到此结束。谢谢您！结果和反馈将在几分钟后生成。",
    },
    "ko": {
        "co_intro": "오늘은 {title} {name}도 함께합니다.",
        "hello": "안녕하세요, 오늘 면접에 참여해 주셔서 감사합니다.",
        "intro": "저는 {title} {name}입니다.",
        "probe": "조금 더 깊이 설명해 주시겠어요? 왜 그 방법을 선택했고 다른 대안은 무엇이었나요?",
        "greeting": "질문은 {n}개이며 약 {minutes}분 "
        "소요됩니다. 편하게 답변해 주세요. 시작하겠습니다.",
        "next": "다음 질문입니다.",
        "interpret": "다음 내용을 {target}(으)로 통역해 주세요.",
        "closing": "면접을 마치겠습니다. 감사합니다! 결과와 피드백은 몇 분 후에 확인하실 수 있습니다.",
    },
}

STYLE_FRAMING: dict[str, dict[str, str]] = {
    "supportive": {
        "vi": "Hôm nay mình sẽ đi chậm, nếu bí bạn cứ nói, mình sẽ gợi ý.",
        "en": "We'll take it easy today — if you get stuck, just say so and I'll give you a hint.",
        "ja": "今日はリラックスして進めます。詰まったら遠慮なくおっしゃってください。ヒントを出します。",
        "zh": "今天我们轻松一点，如果卡住了就说一声，我会给你提示。",
        "ko": "오늘은 편하게 진행하겠습니다. 막히면 말씀해 주세요. 힌트를 드릴게요.",
    },
    "deep_dive": {
        "vi": "Hôm nay mình sẽ đào sâu từng chủ đề, nên sẽ có nhiều câu hỏi 'tại sao'.",
        "en": "Today we'll go deep on each topic, so expect a lot of 'why' questions.",
        "ja": "今日は各テーマを深く掘り下げますので、「なぜ」という質問が多くなります。",
        "zh": "今天我们会深入每个话题，所以会有很多“为什么”的问题。",
        "ko": "오늘은 각 주제를 깊이 파고들 예정이라 '왜'라는 질문이 많을 거예요.",
    },
    "behavioral": {
        "vi": "Mình sẽ hỏi về những tình huống bạn đã thực sự trải qua — hãy kể cụ thể nhé.",
        "en": "I'll ask about situations you've actually been in — please be specific.",
        "ja": "実際に経験した状況についてお聞きします。具体的にお話しください。",
        "zh": "我会问你实际经历过的情况，请尽量具体。",
        "ko": "실제로 겪었던 상황에 대해 여쭤보겠습니다. 구체적으로 말씀해 주세요.",
    },
    "rapid_fire": {
        "vi": "Đây là vòng hỏi nhanh — mỗi câu bạn trả lời ngắn gọn trong khoảng 30 giây nhé.",
        "en": "This is a rapid-fire round — keep each answer to about 30 seconds.",
        "ja": "今回はクイックラウンドです。各質問に30秒程度で簡潔にお答えください。",
        "zh": "这是快问快答环节，每个问题请在30秒左右简洁回答。",
        "ko": "이번은 빠른 질문 라운드입니다. 각 질문에 30초 정도로 짧게 답해 주세요.",
    },
    "stress": {
        "vi": "Hôm nay mình sẽ phản biện khá nhiều để xem bạn bảo vệ quan điểm thế nào. Bạn có thể dừng bất cứ lúc nào.",
        "en": "I'll push back quite a bit today to see how you defend your reasoning. You can stop at any time.",
        "ja": "今日はあえて反論を多くしますので、ご自身の考えをどう説明するかを見せてください。いつでも中断できます。",
        "zh": "今天我会多提出反驳，看看你如何为自己的观点辩护。你可以随时停止。",
        "ko": "오늘은 일부러 반론을 많이 제기해서 어떻게 논리를 방어하는지 보겠습니다. 언제든 중단하셔도 됩니다.",
    },
    "live_coding": {
        "vi": "Hôm nay có phần viết code trực tiếp — bạn cứ vừa code vừa nói suy nghĩ của mình nhé.",
        "en": "Today includes live coding — think out loud while you code.",
        "ja": "本日はライブコーディングがあります。考えを声に出しながらコードを書いてください。",
        "zh": "今天有现场编程环节，请边写代码边说出你的思路。",
        "ko": "오늘은 라이브 코딩이 있습니다. 생각을 말하면서 코드를 작성해 주세요.",
    },
    "case_study": {
        "vi": "Mình sẽ đưa ra vài tình huống dự án thực tế để chúng ta cùng giải quyết.",
        "en": "I'll walk you through a few real project scenarios to solve together.",
        "ja": "実際のプロジェクトに近いケースをいくつか一緒に考えていきます。",
        "zh": "我会给出几个真实项目场景，我们一起来解决。",
        "ko": "실제 프로젝트 상황 몇 가지를 함께 풀어 보겠습니다.",
    },
}

LANGUAGE_NAMES_IN: dict[str, dict[str, str]] = {
    "vi": {
        "vi": "tiếng Việt",
        "en": "tiếng Anh",
        "ja": "tiếng Nhật",
        "zh": "tiếng Trung",
        "ko": "tiếng Hàn",
    },
    "en": {"vi": "Vietnamese", "en": "English", "ja": "Japanese", "zh": "Chinese", "ko": "Korean"},
    "ja": {"vi": "ベトナム語", "en": "英語", "ja": "日本語", "zh": "中国語", "ko": "韓国語"},
    "zh": {"vi": "越南语", "en": "英语", "ja": "日语", "zh": "中文", "ko": "韩语"},
    "ko": {"vi": "베트남어", "en": "영어", "ja": "일본어", "zh": "중국어", "ko": "한국어"},
}


def phrase(lang: str, key: str, **kw: object) -> str:
    table = PHRASES.get(lang, PHRASES["en"])
    return table[key].format(**kw)


def style_framing(style: str, lang: str) -> str:
    table = STYLE_FRAMING.get(style)
    return (table.get(lang) or table["en"]) if table else ""


def language_name(in_lang: str, of_lang: str) -> str:
    return LANGUAGE_NAMES_IN.get(in_lang, LANGUAGE_NAMES_IN["en"]).get(of_lang, of_lang)
