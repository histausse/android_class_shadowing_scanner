import zipfile
import io

from argparse import ArgumentParser
from pathlib import Path
from getpass import getpass

from .androzoo import download_apk
from .analysis import analyze


def main():
    import pprint

    parser = ArgumentParser(
        prog="Android Class Shadowing Scanner",
        description="Scan application for patern that could be reveling of class shadowing obfuscation",
    )
    apk_parser = parser.add_mutually_exclusive_group(required=True)
    apk_parser.add_argument(
        "--sha256", help="The sha256 hash of the APK to download", type=str
    )
    apk_parser.add_argument("--apk", help="The APK to use", type=Path)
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

    if args.apk:
        with args.apk.open("rb") as file:
            with zipfile.ZipFile(file) as apk:
                entry = analyze(apk)
            pprint.pprint(entry)
            exit()

    sha256s = []
    if args.sha256:
        sha256s.append(args.sha256)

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
        with zipfile.ZipFile(io.BytesIO(download_apk(sha256, api_key))) as apk:
            entry = analyze(apk, sha256)
            pprint.pprint(entry)
