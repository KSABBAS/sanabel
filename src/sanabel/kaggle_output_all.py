"""Download ALL output files of a Kaggle kernel (the official CLI only fetches the
first page, ~500 files, and drops the next_page_token).

Usage: python kaggle_output_all.py <owner/kernel> <dest_dir> [--list-only]
Prints one progress line per page and per 200 files (the caller's dead-man
watches this output and the destination folder size).
"""
import os
import sys
import time

import requests
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk.kernels.types.kernels_api_service import ApiListKernelSessionOutputRequest


def main():
    ref, dest = sys.argv[1], sys.argv[2]
    list_only = "--list-only" in sys.argv
    owner, slug = ref.split("/", 1)
    api = KaggleApi()
    api.authenticate()
    os.makedirs(dest, exist_ok=True)
    token, page, n_files, n_bytes, t0 = None, 0, 0, 0, time.time()
    with api.build_kaggle_client() as kaggle:
        while True:
            req = ApiListKernelSessionOutputRequest()
            req.user_name, req.kernel_slug = owner, slug
            if token:
                req.page_token = token
            resp = kaggle.kernels.kernels_api_client.list_kernel_session_output(req)
            files = resp.files or []
            page += 1
            print(f"page {page}: {len(files)} files", flush=True)
            for item in files:
                n_files += 1
                if list_only:
                    continue
                out = os.path.join(dest, item.file_name)
                if os.path.exists(out) and os.path.getsize(out) > 0:
                    continue
                os.makedirs(os.path.dirname(out) or dest, exist_ok=True)
                for attempt in range(4):
                    try:
                        r = requests.get(item.url, timeout=120)
                        r.raise_for_status()
                        tmp = out + ".part"
                        with open(tmp, "wb") as f:
                            f.write(r.content)
                        os.replace(tmp, out)
                        n_bytes += len(r.content)
                        break
                    except Exception as e:
                        print(f"retry {attempt + 1} {item.file_name}: {e!r}", flush=True)
                        time.sleep(3 * (attempt + 1))
                else:
                    raise RuntimeError(f"failed to download {item.file_name}")
                if n_files % 200 == 0:
                    print(f"{n_files} files, {n_bytes / 1e6:.0f} MB, {time.time() - t0:.0f}s", flush=True)
            if page == 1 and resp.log and not list_only:
                with open(os.path.join(dest, slug + ".log"), "w", encoding="utf-8") as f:
                    f.write(resp.log)
            token = resp.next_page_token
            if not token:
                break
    print(f"DONE {n_files} files, {n_bytes / 1e6:.0f} MB, {page} pages, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
