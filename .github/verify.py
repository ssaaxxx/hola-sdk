"""Build and exercise a committed SDK locally. No uploads or credentials."""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib
import xml.etree.ElementTree as ET
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-I", "-B"]
ENV = {k: v for k, v in os.environ.items() if not k.upper().startswith("HOLA_")}
ENV.update(DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="true",
           PIP_DISABLE_PIP_VERSION_CHECK="1", NO_PROXY="127.0.0.1,localhost")


def run(*args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, env=ENV, check=True, timeout=180)


def sources(ref, dest):
    data = subprocess.check_output(["git", "archive", "--format=zip", ref, "--",
                                    "README.md", "python", "csharp"], cwd=ROOT)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(dest)
    py = tomllib.loads((dest / "python/pyproject.toml").read_text(encoding="utf-8-sig"))
    cs = ET.parse(dest / "csharp/Hola.Sdk/Hola.Sdk.csproj")
    version = py["project"]["version"]
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", version) or version != cs.findtext("PropertyGroup/Version"):
        raise ValueError("Expected matching stable versions")
    return version


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        responses = {
            "/site/api/messaging/unread": b'{"unread":"8"}',
            "/site/api/fruit/balance": b'{"balance":42}',
        }
        if self.path not in responses or self.headers.get("Authorization") != "Bearer fixture":
            self.send_error(400)
            return
        data = responses[self.path]
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def installed_test(work, packages, version, dll):
    wheel = packages / f"hola_sdk-{version}-py3-none-any.whl"
    nuget = packages / f"Hola.Sdk.{version}.nupkg"
    with zipfile.ZipFile(nuget) as archive:
        if archive.read("lib/net8.0/Hola.Sdk.dll") != dll.read_bytes():
            raise ValueError("Unexpected NuGet assembly")
    installed = work / "installed"
    run(*PY, "-m", "pip", "install", "--no-index", "--no-deps", "--target", installed, wheel, cwd=work)
    app = work / "App"
    app.mkdir()
    (app / "App.csproj").write_text(f"""<Project Sdk="Microsoft.NET.Sdk">
      <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup>
      <ItemGroup><PackageReference Include="Hola.Sdk" Version="[{version}]" /></ItemGroup>
    </Project>""", encoding="utf-8")
    (app / "Program.cs").write_text("""
using var app = new Hola.Sdk.HolaApp(args[0], "fixture");
var client = app.Api;
if (await client.Conversations.GetUnreadCountAsync() != 8) throw new System.Exception("Unexpected count");
if (await app.Wallet.BalanceAsync() != 42) throw new System.Exception("Unexpected balance");
System.Console.WriteLine(Hola.Sdk.HolaClient.ApiVersion);
""", encoding="utf-8")
    # Force a new package cache so an earlier package with this version cannot mask a bad build.
    # A newer .NET SDK may have obtained .NET 8 targeting packs during the library build.
    assets = dll.parents[3] / "obj/project.assets.json"
    feeds = [flag for cache in json.loads(assets.read_text(encoding="utf-8-sig"))["packageFolders"]
             if Path(cache).is_dir() for flag in ("--source", cache)]
    run("dotnet", "restore", "--source", packages, *feeds, "--packages", work / "cache",
        "-p:UseAppHost=false", "-p:NuGetAudit=false", cwd=app)
    run("dotnet", "build", "--no-restore", "-p:UseAppHost=false", "-c", "Release", cwd=app)
    if (app / "bin/Release/net8.0/Hola.Sdk.dll").read_bytes() != dll.read_bytes():
        raise ValueError("Restored the wrong NuGet package")
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/site"
        try:
            run(*PY, "-c", """
import asyncio, sys, pathlib
sys.path.insert(0, sys.argv[1])
import hola_sdk
assert pathlib.Path(hola_sdk.__file__).resolve().is_relative_to(sys.argv[1])
with hola_sdk.HolaApp(sys.argv[2], "fixture") as app:
    client = app.api
    assert isinstance(client, hola_sdk.HolaClient)
    assert client.conversations.get_unread_count() == 8
    assert app.wallet.balance() == 42
async def probe():
    async with hola_sdk.AsyncHolaApp(sys.argv[2], "fixture") as app:
        client = app.api
        assert isinstance(client, hola_sdk.AsyncHolaClient)
        assert await client.conversations.get_unread_count() == 8
        assert await app.wallet.balance() == 42
asyncio.run(probe())
print(hola_sdk.API_VERSION)
""", installed, url, cwd=work)
            run("dotnet", app / "bin/Release/net8.0/App.dll", url)
        finally:
            server.shutdown()
            thread.join()


def verify(work, base, output):
    old, new = work / "base", work / "candidate"
    previous, version = sources(base, old), sources("HEAD", new)
    if tuple(map(int, previous.split("."))) > tuple(map(int, version.split("."))):
        raise ValueError("SDK version decreased")
    packages = work / "packages"
    packages.mkdir()
    log = subprocess.check_output(["git", "show", "HEAD:CHANGELOG.md"], cwd=ROOT)
    if f"## {version}" not in log.decode("utf-8"):
        raise ValueError("Missing change notes")
    (new / "CHANGELOG.md").write_bytes(log)
    with zipfile.ZipFile(packages / "hola-sdk.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(new.rglob("*")):
            if path.is_file():
                archive.write(path, "hola-sdk-release/" + path.relative_to(new).as_posix())

    with zipfile.ZipFile(packages / "hola-sdk.zip") as archive:
        archive.extractall(work)
    new = work / "hola-sdk-release"
    compat = work / "compat"
    shutil.copytree(ROOT / ".github/compat", compat, ignore=shutil.ignore_patterns("bin", "obj"))
    run(*PY, compat / "python_public.py", "--self-test")
    run(*PY, compat / "python_public.py", old / "python", new / "python")
    for project in (compat / "csharp", old / "csharp/Hola.Sdk", new / "csharp/Hola.Sdk"):
        run("dotnet", "build", "-c", "Release", "-p:NuGetAudit=false", cwd=project)
    checker = compat / "csharp/bin/Release/net8.0/Hola.Sdk.Compatibility.dll"
    dll = "csharp/Hola.Sdk/bin/Release/net8.0/Hola.Sdk.dll"
    run("dotnet", checker, "--self-test")
    run("dotnet", checker, old / dll, new / dll)
    run(*PY, "-m", "pip", "wheel", "./python", "--no-build-isolation", "--no-index", "--no-deps",
        "--wheel-dir", packages, cwd=new)
    run("dotnet", "pack", "-c", "Release", "--no-build", "-o", packages, cwd=new / "csharp/Hola.Sdk")
    installed_test(work, packages, version, new / dll)
    sums = "".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                   for path in sorted(packages.iterdir()))
    (packages / "SHA256SUMS.txt").write_text(sums, encoding="ascii", newline="\n")
    if output:
        shutil.copytree(packages, output)
    print(f"PASS {previous} -> {version}\n{sums}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Full commit ID of the previous SDK or pull request base")
    parser.add_argument("--output", type=Path, help="New directory for the verified files")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.base):
        parser.error("Expected a 40-character commit ID")
    with tempfile.TemporaryDirectory() as temp:
        verify(Path(temp), args.base, args.output)
