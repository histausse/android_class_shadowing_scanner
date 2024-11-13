from pathlib import Path
import json

local_dir = Path(__file__).parent

PLATFORM_32_CLASSES = set()
SDK_32_CLASSES = set()
PLATFORM_33_CLASSES = set()
SDK_33_CLASSES = set()
PLATFORM_34_CLASSES = set()
SDK_34_CLASSES = set()

# Classes added by D8 for internal stuff
D8_CLASSES = {
    "Ldalvik/annotation/InnerClass;",
    "Ldalvik/annotation/Signature;",
    "Ldalvik/annotation/EnclosingMethod;",
    "Ldalvik/annotation/EnclosingClass;",
    "Ldalvik/annotation/Throws;",
    "Ldalvik/annotation/MemberClasses;",
    "Ldalvik/annotation/AnnotationDefault;",
    "Ldalvik/annotation/MethodParameters;",
}

with (local_dir / "android-32" / "classes.txt").open() as file:
    for line in file:
        class_name = line.strip()
        if class_name:
            PLATFORM_32_CLASSES.add(class_name)
with (local_dir / "android-32" / "sdk_classes.txt").open() as file:
    for line in file:
        class_name = line.strip()
        if class_name:
            SDK_32_CLASSES.add(class_name)
with (local_dir / "android-33" / "classes.txt").open() as file:
    for line in file:
        class_name = line.strip()
        if class_name:
            PLATFORM_33_CLASSES.add(class_name)
with (local_dir / "android-33" / "sdk_classes.txt").open() as file:
    for line in file:
        class_name = line.strip()
        if class_name:
            SDK_33_CLASSES.add(class_name)
with (local_dir / "android-34" / "classes.txt").open() as file:
    for line in file:
        class_name = line.strip()
        if class_name:
            PLATFORM_34_CLASSES.add(class_name)
with (local_dir / "android-34" / "sdk_classes.txt").open() as file:
    for line in file:
        class_name = line.strip()
        if class_name:
            SDK_34_CLASSES.add(class_name)

with (local_dir / "classes_min_max_sdk.json").open() as file:
    MIN_MAX_SDK = json.load(file)
