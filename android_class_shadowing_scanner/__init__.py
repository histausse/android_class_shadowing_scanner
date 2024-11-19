import zipfile
import io
import hashlib
import json
import sqlite3
import tempfile
import subprocess
import json

from argparse import ArgumentParser
from pathlib import Path
from getpass import getpass
from datetime import datetime

from androguard.core.apk import APK  # type: ignore


from .androzoo import download_apk
from .data import ApkData, load_from_directory
from .cmp_smali import cmp_smali
from .analysis import analyze


def main():
    parser = ArgumentParser(
        prog="Android Class Shadowing Scanner",
        description="Scan application for patern that could be reveling of class shadowing obfuscation",
    )
    apk_parser = parser.add_mutually_exclusive_group(required=True)
    apk_parser.add_argument(
        "--sha256", help="The sha256 hash of the APK to download", type=str
    )
    apk_parser.add_argument("--apk", help="The APK to use", type=Path)
    apk_parser.add_argument(
        "--apk-list",
        help="A file containing a list of path to application (one by line)",
        type=Path,
    )
    apk_parser.add_argument(
        "--sha256-list",
        help="A file containing a list of application sha256s (one by line)",
        type=Path,
    )
    apk_parser.add_argument(
        "--logfile",
        help="A file to store logs",
        type=Path,
    )
    key_parser = parser.add_mutually_exclusive_group(required=False)
    key_parser.add_argument(
        "--api-key-file",
        help="The path to a file containing the Androzoo API key",
        type=Path,
    )
    key_parser.add_argument(
        "--api-key", help="The Androzoo API key (Usage NOT recommanded)", type=str
    )
    parser.add_argument(
        "--output-dir",
        help="The directory where to output results, when no set results are printed to stdout",
        type=Path,
    )
    parser.add_argument(
        "--output-dir-def-sdk34-classes",
        help="SDK 34 redefinition",
        type=Path,
    )
    parser.add_argument(
        "--output-dir-ref-hidden-api-34",
        help="Reference to hidden api",
        type=Path,
    )
    parser.add_argument(
        "--output-dir-def-hidden-api-34",
        help="Reference to hidden api",
        type=Path,
    )
    parser.add_argument(
        "--json",
        help="Print the results in json format with additionnal data",
        action="store_true",
    )

    SECRET_STORAGE_IMPORTED = False
    try:
        import secretstorage

        SECRET_STORAGE_IMPORTED = True

        key_parser.add_argument(
            "--api-key-keyring-id",
            help="The ID of the Androzoo API key in the secret service storage",
            type=str,
        )
    except ModuleNotFoundError:
        pass
    args = parser.parse_args()

    if args.logfile is not None:
        logfile = args.logfile
    elif args.apk_list is not None:
        logfile = Path(".") / f"scan-{args.apk_list.name}.log"
    elif args.sha256_list is not None:
        logfile = Path(".") / f"scan-{args.sha256_list.name}.log"
    else:
        logfile = None

    json_data = {}

    if args.output_dir:
        if not args.output_dir.exists():
            args.output_dir.mkdir(parents=True)
        if not args.output_dir.is_dir():
            raise RuntimeError("--output-dir must be a directory")
        args.output_dir.mkdir(parents=True, exist_ok=True)

    if args.output_dir_def_sdk34_classes:
        if not args.output_dir_def_sdk34_classes.exists():
            args.output_dir_def_sdk34_classes.mkdir(parents=True, exist_ok=True)
        if not args.output_dir_def_sdk34_classes.is_dir():
            raise RuntimeError("--output-dir-def-sdk34-classes must be a directory")

    if args.output_dir_ref_hidden_api_34:
        if not args.output_dir_ref_hidden_api_34.exists():
            args.output_dir_ref_hidden_api_34.mkdir(parents=True, exist_ok=True)
        if not args.output_dir_ref_hidden_api_34.is_dir():
            raise RuntimeError("--output-dir-ref-hidden-api-34 must be a directory")
    if args.output_dir_def_hidden_api_34:
        if not args.output_dir_def_hidden_api_34.exists():
            args.output_dir_def_hidden_api_34.mkdir(parents=True, exist_ok=True)
        if not args.output_dir_def_hidden_api_34.is_dir():
            raise RuntimeError("--output-dir-def-hidden-api-34 must be a directory")

    # Case 1: apk from file
    apks = []
    if args.apk:
        apks.append(args.apk)
    if args.apk_list:
        with args.apk_list.open("r") as file:
            for line in file:
                if not line.strip():
                    continue
                apks.append(Path(line.strip()))

    for apk_path in apks:
        with apk_path.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256")
            sha256 = digest.hexdigest().upper()
        if args.output_dir and (args.output_dir / sha256).exists():
            continue

        androguard_apk = APK(str(apk_path))
        with apk_path.open("rb") as file:
            with zipfile.ZipFile(file) as apk:
                try:
                    if args.json:
                        json_data[sha256] = {"file": str(apk_path)}
                        json_out = json_data[sha256]
                    else:
                        json_out = None
                    entry = analyze(
                        apk,
                        androguard_apk,
                        sha256,
                        json_out=json_out,
                        sdk34_dir=args.output_dir_def_sdk34_classes,
                        ref_hidden_dir=args.output_dir_ref_hidden_api_34,
                        def_hidden_dir=args.output_dir_def_hidden_api_34,
                    )
                except Exception as e:
                    log = f"[{datetime.today().strftime('%Y-%m-%d %H:%M:%S')}] Failed to analyzed {sha256}: {e}, abort"
                    if logfile:
                        with logfile.open("a") as file:
                            file.write(f"{log}\n")
                    else:
                        print(log)
                    continue
        if not args.output_dir:
            print(entry.to_string())
        else:
            with (args.output_dir / sha256).open("w") as file:
                file.write(entry.to_string())

    if apks:
        if args.json:
            print(json.dumps(json_data))
        exit()

    # Case 2: apk from SHA256
    sha256s = []
    if args.sha256:
        sha256s.append(args.sha256.upper())
    if args.sha256_list:
        with args.sha256_list.open("r") as file:
            for line in file:
                if not line.strip():
                    continue
                sha256s.append(line.strip().upper())

    api_key = ""
    if args.api_key:
        api_key = args.api_key
    if args.api_key_file:
        with args.api_key_file.open("r") as file:
            api_key = file.read().strip()
    if SECRET_STORAGE_IMPORTED and not api_key:
        if args.api_key_keyring_id:
            key_id = args.api_key_keyring_id
        else:
            key_id = "androzoo"
        try:
            with secretstorage.dbus_init() as connection:
                collection = secretstorage.get_default_collection(connection)
                item = next(collection.search_items({"Title": key_id}))
                item.unlock()
                api_key = item.get_secret().decode("utf-8").strip()
        except:
            pass
    if not api_key:
        api_key = getpass(prompt="Androzoo API key: ").strip()

    for sha256 in sha256s:
        if args.output_dir and (args.output_dir / sha256).exists():
            continue
        apk_bin = download_apk(sha256, api_key, logfile=logfile)
        if apk_bin is None:
            continue
        androguard_apk = APK(apk_bin, raw=True)
        with zipfile.ZipFile(io.BytesIO(apk_bin)) as apk:
            try:
                if args.json:
                    json_out = json_data[sha256]
                else:
                    json_out = None
                entry = analyze(
                    apk,
                    androguard_apk,
                    sha256,
                    json_out=json_out,
                    sdk34_dir=args.output_dir_def_sdk34_classes,
                    ref_hidden_dir=args.output_dir_ref_hidden_api_34,
                    def_hidden_dir=args.output_dir_def_hidden_api_34,
                )
            except Exception as e:
                log = f"[{datetime.today().strftime('%Y-%m-%d %H:%M:%S')}] Failed to analyzed {sha256}: {e}, abort"
                if logfile:
                    with logfile.open("a") as file:
                        file.write(f"{log}\n")
                else:
                    print(log)
                continue

        if not args.output_dir:
            print(entry.to_string())
        else:
            with (args.output_dir / sha256).open("w") as file:
                file.write(entry.to_string())
    if args.output_dir:
        if args.sha256_list:
            print(f"finished {args.sha256_list}")
        else:
            print(f"finished {args.sha256}")
    if args.json:
        print(json.dumps(json_data))


def collect_to_db():
    parser = ArgumentParser(
        prog="Android Class Shadowing Scan Collector",
        description="Collect Scan results into a database",
    )
    parser.add_argument(
        "--dir",
        help="The directory where the scan results are",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--db",
        help="Path to the database",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--androzoo-list",
        help="The file 'latest_with-added-date.csv' or 'latest_with-added-date.csv.gz' from androzoo",
        type=Path,
        required=False,
    )
    args = parser.parse_args()
    load_from_directory(args.dir, args.db, args.androzoo_list)


def check_smali():
    parser = ArgumentParser(
        prog="Smalli Check",
        description="Check if duplicated classes have distinct smali",
    )
    parser.add_argument(
        "--db",
        help="Path to the database storing the results",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--out",
        help="Path to the file where to store the results",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--apktool-jar",
        help="Path to the apktool jar file",
        type=Path,
        required=True,
    )
    key_parser = parser.add_mutually_exclusive_group(required=False)
    key_parser.add_argument(
        "--api-key-file",
        help="The path to a file containing the Androzoo API key",
        type=Path,
    )
    key_parser.add_argument(
        "--api-key", help="The Androzoo API key (Usage NOT recommanded)", type=str
    )
    SECRET_STORAGE_IMPORTED = False
    try:
        import secretstorage

        SECRET_STORAGE_IMPORTED = True

        key_parser.add_argument(
            "--api-key-keyring-id",
            help="The ID of the Androzoo API key in the secret service storage",
            type=str,
        )
    except ModuleNotFoundError:
        pass
    args = parser.parse_args()

    apktool = args.apktool_jar.resolve()
    api_key = ""
    if args.api_key:
        api_key = args.api_key
    if args.api_key_file:
        with args.api_key_file.open("r") as file:
            api_key = file.read().strip()
    if SECRET_STORAGE_IMPORTED and not api_key:
        if args.api_key_keyring_id:
            key_id = args.api_key_keyring_id
        else:
            key_id = "androzoo"
        try:
            with secretstorage.dbus_init() as connection:
                collection = secretstorage.get_default_collection(connection)
                item = next(collection.search_items({"Title": key_id}))
                item.unlock()
                api_key = item.get_secret().decode("utf-8").strip()
        except:
            pass
    if not api_key:
        api_key = getpass(prompt="Androzoo API key: ").strip()

    with sqlite3.connect(args.db) as conn:
        apks = list(
            map(
                lambda t: t[0],
                conn.execute("SELECT sha256 FROM data WHERE nb_duplicate_classes >= 1"),
            )
        )
    data = {}
    for sha256 in apks:
        with tempfile.TemporaryDirectory() as tmpdirname:
            d = Path(tmpdirname)
            apk_bin = download_apk(sha256, api_key, logfile=None)
            if apk_bin is None:
                continue
            with (d / "app.apk").open("wb") as fp:
                fp.write(apk_bin)
            androguard_apk = APK(str(d / "app.apk"))
            with zipfile.ZipFile(io.BytesIO(apk_bin)) as apk:
                data[sha256] = {}
                entry = analyze(apk, androguard_apk, sha256, json_out=data[sha256])
            r = subprocess.run(
                [
                    "java",
                    "-Xmx8G",
                    "-jar",
                    str(apktool),
                    "d",
                    "app.apk",
                    "-o",
                    "apktool_out",
                ],
                cwd=d,
            )
            data[sha256]["apktool-finished"] = (r.returncode == 0) and (
                d / "apktool_out" / "apktool.yml"
            ).exists()
            smalli_dirs = []
            for dex in data[sha256]["class_dex"]:
                if dex == "classes.dex":
                    smalli_dirs.append(d / "apktool_out" / "smali")
                else:
                    smalli_dirs.append(
                        d / "apktool_out" / ("smali_" + dex.removesuffix(".dex"))
                    )
            dist_dup_classes = set()
            for cl in data[sha256]["duplicated_classes"]:
                cl_f = cl.removesuffix(";").removeprefix("L") + ".smali"
                smali = None
                for cdir in smalli_dirs:
                    if (cdir / cl_f).exists():
                        print((cdir / cl_f))
                        with (cdir / cl_f).open() as file:
                            smali_new = file.read()
                        if smali is None:
                            smali = smali_new
                        elif smali != smali_new:
                            dist_dup_classes.add(cl)
            data[sha256]["redef_classes"] = list(dist_dup_classes)
            if data[sha256]["redef_classes"]:
                print(f"{sha256}:")
                for c in data[sha256]["redef_classes"]:
                    print(f"    {c}")
            else:
                print(f"{sha256}: No true redefinition")

    with args.out.open("w") as f:
        json.dump(data, f)


def check_smali_platform():
    parser = ArgumentParser(
        prog="Smalli Check",
        description="Check if duplicated classes are distinct from the actual sources",
    )
    parser.add_argument(
        "--sha256",
        help="sha256 of the apk to test",
        type=str,
        required=True,
    )
    parser.add_argument(
        "--output-dir",
        help="The directory where to output results, when no set results are printed to stdout",
        type=Path,
    )
    parser.add_argument(
        "--apktool-jar",
        help="Path to the apktool jar file",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--path-platform-smali",
        help=(
            "Path to the folder containing the framework jars dissassembled by apktool.\n"
            "This folder need to be of the form:\n"
            "    android-<sdk-version>/\n"
            "      platform/\n"
            "          <jar-name>.jar.out/"
            "              smali\n"
            "              smali_classes<n>\n"
            "      sdk/\n"
            "          android.jar.out/\n"
            "              smali\n"
            "              smali_classes<n>\n"
        ),
        type=Path,
        required=True,
    )
    key_parser = parser.add_mutually_exclusive_group(required=False)
    key_parser.add_argument(
        "--api-key-file",
        help="The path to a file containing the Androzoo API key",
        type=Path,
    )
    key_parser.add_argument(
        "--api-key", help="The Androzoo API key (Usage NOT recommanded)", type=str
    )
    SECRET_STORAGE_IMPORTED = False
    try:
        import secretstorage

        SECRET_STORAGE_IMPORTED = True

        key_parser.add_argument(
            "--api-key-keyring-id",
            help="The ID of the Androzoo API key in the secret service storage",
            type=str,
        )
    except ModuleNotFoundError:
        pass
    args = parser.parse_args()

    if args.output_dir:
        if not args.output_dir.exists():
            args.output_dir.mkdir(parents=True)
        if not args.output_dir.is_dir():
            raise RuntimeError("--output-dir must be a directory")
        args.output_dir.mkdir(parents=True, exist_ok=True)

    apktool = args.apktool_jar.resolve()
    api_key = ""
    if args.api_key:
        api_key = args.api_key
    if args.api_key_file:
        with args.api_key_file.open("r") as file:
            api_key = file.read().strip()
    if SECRET_STORAGE_IMPORTED and not api_key:
        if args.api_key_keyring_id:
            key_id = args.api_key_keyring_id
        else:
            key_id = "androzoo"
        try:
            with secretstorage.dbus_init() as connection:
                collection = secretstorage.get_default_collection(connection)
                item = next(collection.search_items({"Title": key_id}))
                item.unlock()
                api_key = item.get_secret().decode("utf-8").strip()
        except:
            pass
    if not api_key:
        api_key = getpass(prompt="Androzoo API key: ").strip()
    apktool = args.apktool_jar.resolve()

    # with sqlite3.connect(args.db) as conn:
    #    apks = list(
    #        map(
    #            lambda t: t[0],
    #            conn.execute(
    #                "SELECT sha256 FROM data WHERE "
    #                "nb_def_platform_32_classes >= 1 OR "
    #                "nb_def_platform_33_classes >= 1 OR "
    #                "nb_def_platform_34_classes >= 1;"
    #            ),
    #        )
    #    )
    sha256 = args.sha256
    data = {}
    with tempfile.TemporaryDirectory() as tmpdirname:
        d = Path(tmpdirname)
        apk_bin = download_apk(sha256, api_key, logfile=None)
        if apk_bin is None:
            return
        with (d / "app.apk").open("wb") as fp:
            fp.write(apk_bin)
        androguard_apk = APK(str(d / "app.apk"))
        with zipfile.ZipFile(io.BytesIO(apk_bin)) as apk:
            data[sha256] = {}
            entry = analyze(apk, androguard_apk, sha256, json_out=data)
        r = subprocess.run(
            [
                "java",
                "-Xmx8G",
                "-jar",
                str(apktool),
                "d",
                "app.apk",
                "-o",
                "apktool_out",
            ],
            cwd=d,
        )
        data["apktool-finished"] = (r.returncode == 0) and (
            d / "apktool_out" / "apktool.yml"
        ).exists()

        smalli_dirs = []
        for dex in data["class_dex"]:
            if dex == "classes.dex":
                smalli_dirs.append(d / "apktool_out" / "smali")
            else:
                smalli_dirs.append(
                    d / "apktool_out" / ("smali_" + dex.removesuffix(".dex"))
                )

        for a_sdk_dir in args.path_platform_smali.iterdir():
            sdk_v = a_sdk_dir.name.removeprefix("android-")
            sdk_smalli_dirs = []
            plat_smalli_dirs = []
            for jar_dir in (a_sdk_dir / "sdk").iterdir():
                if not jar_dir.name.endswith(".out"):
                    continue
                for smali_dir in jar_dir.iterdir():
                    if not smali_dir.name.startswith("smali"):
                        continue
                    sdk_smalli_dirs.append(smali_dir)
            for jar_dir in (a_sdk_dir / "platform").iterdir():
                if not jar_dir.name.endswith(".out"):
                    continue
                for smali_dir in jar_dir.iterdir():
                    if not smali_dir.name.startswith("smali"):
                        continue
                    plat_smalli_dirs.append(smali_dir)

            plat_diff_smalli = set()
            sdk_diff_smalli = set()

            for cl in data[f"platform_{sdk_v}_classes"]:
                cl_f = cl.removesuffix(";").removeprefix("L") + ".smali"
                plt_files = []
                for smalli_dir in plat_smalli_dirs:
                    if (smalli_dir / cl_f).exists():
                        plt_files.append(smalli_dir / cl_f)
                if len(plt_files) == 0:
                    print(f"{cl} not found in {a_sdk_dir / 'platform'}, strange")
                    continue
                elif len(plt_files) > 1:
                    print(
                        f"Multiple {cl} found in {a_sdk_dir / 'platform'}, "
                        "strange, {plt_files[0]} selected"
                    )
                with plt_files[0].open("r") as file:
                    plt_smali = file.read()

                for smalli_dir in smalli_dirs:
                    if (smalli_dir / cl_f).exists():
                        with (smalli_dir / cl_f).open("r") as file:
                            if not cmp_smali(
                                file.read(),
                                plt_smali,
                                sha256,
                                f"{a_sdk_dir / 'platform'}",
                            ):
                                plat_diff_smalli.add(cl)
                                break

            for cl in data[f"sdk_{sdk_v}_classes"]:
                cl_f = cl.removesuffix(";").removeprefix("L") + ".smali"
                sdk_files = []
                for smalli_dir in plat_smalli_dirs:
                    if (smalli_dir / cl_f).exists():
                        sdk_files.append(smalli_dir / cl_f)
                if len(sdk_files) == 0:
                    print(f"{cl} not found in {a_sdk_dir / 'sdk'}, strange")
                    continue
                elif len(sdk_files) > 1:
                    print(
                        f"Multiple {cl} found in {a_sdk_dir / ''}, "
                        "strange, {sdk_files[0]} selected"
                    )
                with sdk_files[0].open("r") as file:
                    sdk_smali = file.read()
                for smalli_dir in smalli_dirs:
                    if (smalli_dir / cl_f).exists():
                        with (smalli_dir / cl_f).open("r") as file:
                            if not cmp_smali(
                                file.read(), sdk_smali, sha256, f"{a_sdk_dir / 'sdk'}"
                            ):
                                sdk_diff_smalli.add(cl)
                                break

            data[f"sdk_{sdk_v}_diff_smalli"] = list(sdk_diff_smalli)
            data[f"platform_{sdk_v}_diff_smalli"] = list(plat_diff_smalli)

        dist_dup_classes = set()
        for cl in data["duplicated_classes"]:
            cl_f = cl.removesuffix(";").removeprefix("L") + ".smali"
            smali = None
            for cdir in smalli_dirs:
                if (cdir / cl_f).exists():
                    with (cdir / cl_f).open() as file:
                        smali_new = file.read()
                    if smali is None:
                        smali = smali_new
                    elif not cmp_smali(smali, smali_new, sha256, sha256):
                        dist_dup_classes.add(cl)
        data["redef_classes"] = list(dist_dup_classes)

    if args.output_dir:
        with (args.output_dir / sha256).open("w") as file:
            json.dump(data, file)
    else:
        print(json.dumps(data, indent=2))


def data_mining():
    # use plt and numpy
    # those libs are iffy on the server so let's not import them when not needed
    from .data_mining import analyse_sdk_redef, stats

    parser = ArgumentParser(
        prog="Data Mining",
        description="Analyze result collected from the scan",
    )
    parser.add_argument(
        "--db",
        help="Path to the database storing the results",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--out",
        help="Directory where to store results",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--output-dir-def-sdk34-classes",
        help="The directory storing the classes already in SDK 34 redefined by apks",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--detail-class-redef",
        help="Path to json file outputed by `check-class-redef`",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--output-check-platform-redef",
        help="The directory storing the result of smali comparision between platform classes and classes defined in apk (--output-dir of `check-platf-reder`)",
        type=Path,
        required=True,
    )
    args = parser.parse_args()

    stats(args.db, args.out, args.output_check_platform_redef, args.detail_class_redef)

    if args.output_dir_def_sdk34_classes is not None:
        analyse_sdk_redef(args.output_dir_def_sdk34_classes, args.db, args.out)
