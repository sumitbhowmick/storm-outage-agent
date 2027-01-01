"""Download one small SMART-DS substation area with two feeders (about 1.5 MB). Data: NREL SMART-DS, CC BY 4.0, https://data.openei.org/submissions/2981"""
import concurrent.futures as cf
import pathlib
import urllib.error
import urllib.request

BASE = "https://oedi-data-lake.s3.amazonaws.com/SMART-DS/v1.0/2018/GSO/rural/scenarios/base_timeseries/opendss/"
SUBSTATION = "rhs2_1247"
FOLDERS = [f"{SUBSTATION}/", f"{SUBSTATION}/{SUBSTATION}--rdt1262/", f"{SUBSTATION}/{SUBSTATION}--rdt1264/"]
FILES = ["Buscoords.dss", "Lines.dss", "LineCodes.dss", "Transformers.dss", "Regulators.dss", "Loads.dss", "Master.dss", "Intermediates.txt"]
OUT = pathlib.Path(__file__).parent / "data" / "raw"


def fetch(path):
    target = OUT / path
    if target.exists():
        return f"have  {path}"
    try:
        with urllib.request.urlopen(BASE + path, timeout=60) as reply:
            body = reply.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return f"none  {path}"
        raise
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    return f"saved {path} ({len(body):,} bytes)"


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(8) as pool:
        for line in pool.map(fetch, [folder + name for folder in FOLDERS for name in FILES]):
            print(line)
