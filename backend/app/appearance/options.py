"""Editor catalog: every option key with vi/en labels, generated from the schema Literals
so the picker can never offer a value the API would reject."""

from typing import get_args

from app.appearance import schemas as sc

LABELS: dict[str, dict[str, tuple[str, str]]] = {
    "skin_tone": {
        "light": ("Rất sáng", "Light"),
        "fair": ("Sáng", "Fair"),
        "medium": ("Trung bình", "Medium"),
        "olive": ("Ngăm ô liu", "Olive"),
        "tan": ("Ngăm", "Tan"),
        "deep": ("Đậm", "Deep"),
    },
    "hair_style": {
        "short": ("Ngắn", "Short"),
        "buzz": ("Cắt sát", "Buzz cut"),
        "side_part": ("Rẽ ngôi", "Side part"),
        "long_straight": ("Dài thẳng", "Long straight"),
        "long_wavy": ("Dài gợn sóng", "Long wavy"),
        "bob": ("Bob", "Bob"),
        "bun": ("Búi cao", "Bun"),
        "ponytail": ("Đuôi ngựa", "Ponytail"),
        "curly": ("Xoăn", "Curly"),
        "bald": ("Không tóc", "Bald"),
    },
    "hair_color": {
        "black": ("Đen", "Black"),
        "dark_brown": ("Nâu đen", "Dark brown"),
        "brown": ("Nâu", "Brown"),
        "auburn": ("Nâu đỏ", "Auburn"),
        "blonde": ("Vàng", "Blonde"),
        "gray": ("Bạc", "Gray"),
    },
    "facial_hair": {
        "none": ("Không", "None"),
        "stubble": ("Râu lún phún", "Stubble"),
        "beard": ("Râu quai nón", "Beard"),
        "mustache": ("Ria mép", "Mustache"),
    },
    "eyewear": {
        "none": ("Không", "None"),
        "round": ("Kính tròn", "Round glasses"),
        "square": ("Kính vuông", "Square glasses"),
    },
    "outfit": {
        "suit": ("Vest & cà vạt", "Suit & tie"),
        "blazer": ("Blazer", "Blazer"),
        "shirt": ("Sơ mi", "Shirt"),
        "polo": ("Polo", "Polo"),
        "sweater": ("Áo len", "Sweater"),
        "hoodie": ("Hoodie", "Hoodie"),
    },
    "outfit_color": {
        "navy": ("Xanh navy", "Navy"),
        "charcoal": ("Xám than", "Charcoal"),
        "black": ("Đen", "Black"),
        "white": ("Trắng", "White"),
        "light_blue": ("Xanh nhạt", "Light blue"),
        "burgundy": ("Đỏ rượu", "Burgundy"),
        "beige": ("Be", "Beige"),
        "green": ("Xanh lá đậm", "Green"),
    },
    "accessory": {
        "none": ("Không", "None"),
        "headset": ("Tai nghe", "Headset"),
        "lanyard": ("Thẻ nhân viên", "Lanyard"),
        "earrings": ("Bông tai", "Earrings"),
    },
    "age": {
        "young": ("Trẻ", "Young"),
        "adult": ("Trưởng thành", "Adult"),
        "senior": ("Lớn tuổi", "Senior"),
    },
    "scene": {
        "modern_office": ("Văn phòng hiện đại", "Modern office"),
        "meeting_room": ("Phòng họp", "Meeting room"),
        "home_office": ("Làm việc tại nhà", "Home office"),
        "japanese_office": ("Văn phòng kiểu Nhật", "Japanese office"),
        "coworking": ("Coworking", "Coworking space"),
        "plain_light": ("Nền sáng", "Plain light"),
        "plain_dark": ("Nền tối", "Plain dark"),
    },
    "demeanor": {
        "warm": ("Thân thiện", "Warm"),
        "neutral": ("Trung tính", "Neutral"),
        "serious": ("Nghiêm túc", "Serious"),
    },
    "video_mode": {
        "camera": ("Camera", "Camera"),
        "avatar": ("Avatar (ẩn khuôn mặt)", "Avatar (hide my face)"),
        "audio_only": ("Chỉ âm thanh", "Audio only"),
    },
    "background_mode": {
        "none": ("Không", "None"),
        "blur": ("Làm mờ", "Blur"),
        "scene": ("Phông có sẵn", "Built-in scene"),
        "image": ("Ảnh của tôi", "My image"),
    },
}

_AVATAR_FIELDS = {
    "skin_tone": sc.SkinTone,
    "hair_style": sc.HairStyle,
    "hair_color": sc.HairColor,
    "facial_hair": sc.FacialHair,
    "eyewear": sc.Eyewear,
    "outfit": sc.Outfit,
    "outfit_color": sc.OutfitColor,
    "accessory": sc.Accessory,
    "age": sc.Age,
}


def _items(group: str, literal) -> list[dict]:
    return [
        {"key": k, "label": {"vi": LABELS[group][k][0], "en": LABELS[group][k][1]}}
        for k in get_args(literal)
    ]


def catalog() -> dict:
    return {
        "avatar": {field: _items(field, lit) for field, lit in _AVATAR_FIELDS.items()},
        "scenes": _items("scene", sc.Scene),
        "demeanors": _items("demeanor", sc.Demeanor),
        "video_modes": _items(
            "video_mode", sc.CandidateAppearance.model_fields["video_mode"].annotation
        ),
        "background_modes": _items(
            "background_mode", sc.BackgroundSpec.model_fields["mode"].annotation
        ),
        "blur_radius": {"min": 2, "max": 20, "default": 10},
        "touch_up": {
            k: {"min": -0.3, "max": 0.3, "step": 0.05, "default": 0.0}
            for k in ("brightness", "contrast", "warmth")
        },
        "upload": {"max_mb": 5, "types": ["image/png", "image/jpeg", "image/webp"]},
    }
