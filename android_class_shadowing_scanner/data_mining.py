from pathlib import Path
from .platform_classes import MIN_MAX_SDK

from matplotlib import pyplot as plt


def analyse_sdk_redef(folder: Path):
    classes_by_app = {}
    for file in folder.iterdir():
        cls = set()
        with file.open("r") as fp:
            for cl in fp:
                if cl.strip():
                    cls.add(cl.strip())
        classes_by_app[file.name] = cls

    classes_occ = {}
    for cls in classes_by_app.values():
        for cl in cls:
            if cl not in classes_occ:
                classes_occ[cl] = 0
            classes_occ[cl] += 1
    print()
    print(f"redefined class                               occurences | min sdk")
    print()
    for cl in sorted(classes_occ.keys(), key=lambda x: classes_occ[x], reverse=True)[
        :10
    ]:
        print(f"{cl:<50} {classes_occ[cl]: >5} |    {MIN_MAX_SDK[cl][0]: >2}")

    cls_by_sdk = [0 for _ in range(35)]
    for cl, n in classes_occ.items():
        cls_by_sdk[MIN_MAX_SDK[cl][0]] += n
    plt.bar([i for i in range(7, 35)], cls_by_sdk[7:], bottom=0)
    plt.show()
