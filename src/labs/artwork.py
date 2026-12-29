"""Local artwork identifiers shared by the edit forms and public pages."""

AVATARS = range(1, 23)


def default_avatar(advisor):
    return (advisor.pk - 1) % len(AVATARS) + 1


# Keep photo keys distinct from the old illustration names, so an old
# selection can safely fall back to its department without a data migration.
DEFAULT_COVER = "campus"
COVER_LABELS = {
    "naoce": "船舶海洋与建筑工程学院",
    "me": "机械与动力工程学院",
    "seiee": "电子信息与电气工程学院",
    "cs": "计算机学院",
    "sai": "人工智能学院",
    "smse": "材料科学与工程学院",
    "sese": "环境科学与工程学院",
    "bme": "生物医学工程学院",
    "saa": "航空航天学院",
    "soo": "海洋学院",
    "sms": "数学科学学院",
    "spa": "物理与天文学院",
    "scc": "化学化工学院",
    "sab": "农业与生物学院",
    "acem": "安泰经济与管理学院",
    "sipa": "国际与公共事务学院",
    "koguan": "凯原法学院",
    "sfl": "外国语学院",
    "soh": "人文学院",
    "smc": "媒体与传播学院",
    "sod": "设计学院",
    DEFAULT_COVER: "校园夜景（默认）",
}
DEPARTMENT_COVERS = {
    name: key for key, name in COVER_LABELS.items() if key != DEFAULT_COVER
}
DEPARTMENT_COVERS["电子信息与电器工程学院"] = "seiee"


def default_cover(lab):
    department = "".join((lab.department or "").split()).removeprefix("上海交通大学")
    return DEPARTMENT_COVERS.get(department, DEFAULT_COVER)
